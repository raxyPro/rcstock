"""stgui - run rcstock commands from one window.

Start:   pythonw stgui.py      (no console window)    or    python stgui.py

The command list is read from rcstock.commands.txt (same folder). Each run opens
its own output tab with an input box (for prompts such as a login token), Stop,
Run again and Close. PHP pages are served with PHP's built-in server and opened
in the browser.

rcstock.commands.txt format (one command per line, '#' = comment):

    [Group name]
    Name | folder | command | options

  folder   relative to rcstock (blank or . = rcstock itself)
  command  any command line. A leading 'python ' runs with the same Python as stgui.
           'php-web page.php [port]' serves the folder with PHP and opens the page.
  options  separated by ';'
           ask=Prompt text   ask for extra arguments before running (if the box is empty)
           killport=5070     stop whatever listens on this port first
           open=URL          open this address in the browser after starting
"""

import codecs
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
CMD_FILE = os.path.join(HERE, "rcstock.commands.txt")
IS_WIN = os.name == "nt"
NO_WINDOW = 0x08000000 if IS_WIN else 0  # CREATE_NO_WINDOW
MAX_LINES = 20000
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")


# ---------------------------------------------------------------- commands file
class Cmd:
    def __init__(self, group, name, folder, command, options, line_no):
        self.group, self.name, self.folder = group, name, folder
        self.command, self.options, self.line_no = command, options, line_no

    @property
    def cwd(self):
        return os.path.normpath(os.path.join(HERE, self.folder or "."))


def parse_commands(text):
    """Return (list of Cmd, list of error strings)."""
    cmds, errors, group = [], [], "Commands"
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            group = line[1:-1].strip() or "Commands"
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 2:
            name, folder, command, opt = parts[0], ".", parts[1], ""
        elif len(parts) >= 3:
            name, folder, command = parts[0], parts[1], parts[2]
            opt = "|".join(parts[3:])
        else:
            errors.append(f"line {no}: expected  Name | folder | command")
            continue
        if not name or not command:
            errors.append(f"line {no}: name or command missing")
            continue
        options = {}
        for item in opt.split(";"):
            item = item.strip()
            if not item:
                continue
            k, _, v = item.partition("=")
            options[k.strip().lower()] = v.strip()
        cmds.append(Cmd(group, name, folder, command, options, no))
    return cmds, errors


# ---------------------------------------------------------------- helpers
def python_exe():
    exe = sys.executable or "python"
    if os.path.basename(exe).lower() == "pythonw.exe":
        alt = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(alt):
            exe = alt
    return exe


def find_php():
    php = shutil.which("php")
    if php:
        return php
    for p in (r"C:\xampp\php\php.exe", r"C:\php\php.exe"):
        if os.path.exists(p):
            return p
    return None


def port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", int(port))) == 0


def kill_port(port):
    """Stop the process listening on port. Returns list of killed pids."""
    killed = []
    if not IS_WIN:
        return killed
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             creationflags=NO_WINDOW).stdout
    except OSError:
        return killed
    for ln in out.splitlines():
        cols = ln.split()
        if len(cols) >= 5 and "LISTENING" in ln and cols[1].endswith(f":{port}"):
            pid = cols[-1]
            if pid.isdigit() and pid != "0" and pid not in killed:
                subprocess.run(["taskkill", "/F", "/T", "/PID", pid], capture_output=True,
                               creationflags=NO_WINDOW)
                killed.append(pid)
    return killed


def quote(s):
    return f'"{s}"' if " " in s and not s.startswith('"') else s


def build_command(command, args):
    """Turn the file's command + extra args into (shell command line, url to open or None)."""
    cmd = command.strip()
    url = None
    if cmd.lower().startswith("php-web"):
        bits = cmd.split()
        page = bits[1] if len(bits) > 1 else ""
        port = bits[2] if len(bits) > 2 else "8090"
        php = find_php()
        if not php:
            raise RuntimeError("PHP not found - add PHP to PATH or install XAMPP (C:\\xampp\\php\\php.exe)")
        url = f"http://localhost:{port}/{page.replace(os.sep, '/')}"
        return f"{quote(php)} -S localhost:{port} -t .", url, port
    if cmd.lower().startswith("python "):
        cmd = quote(python_exe()) + cmd[6:]
    if args:
        cmd += " " + args
    return cmd, url, None


# ---------------------------------------------------------------- one run = one tab
class Run:
    def __init__(self, app, title, cwd, command, args="", cmd=None):
        self.app, self.title, self.cwd = app, title, cwd
        self.command, self.args, self.cmd = command, args, cmd
        self.proc, self.q = None, queue.Queue()
        self.started = 0.0
        self.pending_cr = False
        self.decoder = None

        nb = app.notebook
        self.frame = ttk.Frame(nb)
        nb.add(self.frame, text=title)
        nb.select(self.frame)

        top = ttk.Frame(self.frame)
        top.pack(fill="x", padx=4, pady=(4, 0))
        self.status = ttk.Label(top, text="", font=("Segoe UI", 9, "bold"))
        self.status.pack(side="left")
        ttk.Button(top, text="Close tab", command=self.close).pack(side="right")
        ttk.Button(top, text="Clear", command=self.clear).pack(side="right")
        ttk.Button(top, text="Run again", command=self.rerun).pack(side="right")
        self.stop_btn = ttk.Button(top, text="Stop", command=self.stop)
        self.stop_btn.pack(side="right")

        body = ttk.Frame(self.frame)
        body.pack(fill="both", expand=True, padx=4, pady=4)
        self.text = tk.Text(body, wrap="char", font=("Consolas", 10), bg="#0f1419", fg="#d8dee4",
                            insertbackground="#d8dee4", state="disabled", undo=False)
        sb = ttk.Scrollbar(body, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.tag_configure("info", foreground="#7aa2f7")
        self.text.tag_configure("input", foreground="#e0af68")
        self.text.tag_configure("ok", foreground="#9ece6a")
        self.text.tag_configure("err", foreground="#f7768e")

        bottom = ttk.Frame(self.frame)
        bottom.pack(fill="x", padx=4, pady=(0, 4))
        ttk.Label(bottom, text="Input:").pack(side="left")
        self.input = ttk.Entry(bottom, font=("Consolas", 10))
        self.input.pack(side="left", fill="x", expand=True, padx=4)
        self.input.bind("<Return>", lambda e: self.send())
        ttk.Button(bottom, text="Send", command=self.send).pack(side="left")

        self.start()

    # -- process
    def start(self):
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.pending_cr = False
        if self.cmd is None:
            try:
                line, url, port = build_command(self.command, self.args)
            except RuntimeError as e:
                self.write(f"{e}\n", "err")
                self.set_status("not started", "err")
                return
        else:
            line, url, port = self.cmd, None, None
        self.line = line
        self.write(f"> {self.cwd}\n> {line}\n\n", "info")
        if not os.path.isdir(self.cwd):
            self.write(f"Folder not found: {self.cwd}\n", "err")
            self.set_status("not started", "err")
            return
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        flags = NO_WINDOW | (subprocess.CREATE_NEW_PROCESS_GROUP if IS_WIN else 0)
        try:
            self.proc = subprocess.Popen(line, shell=True, cwd=self.cwd, env=env,
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, creationflags=flags,
                                         start_new_session=not IS_WIN)
        except OSError as e:
            self.write(f"Could not start: {e}\n", "err")
            self.set_status("not started", "err")
            return
        self.started = time.time()
        self.set_status("running", None)
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()
        if url:
            self.app.root.after(1200, lambda: webbrowser.open(url))
            self.write(f"Opening {url}  (Stop = stop the PHP server)\n\n", "info")

    def _reader(self, proc):
        out = proc.stdout
        while True:
            try:
                data = out.read1(4096) if hasattr(out, "read1") else out.read(1)
            except (OSError, ValueError):
                break
            if not data:
                break
            self.q.put(data)
        rc = proc.wait()
        self.q.put(("exit", rc, proc))

    def poll(self):
        """Called by the app timer: move queued output into the text box."""
        chunks = []
        try:
            while True:
                item = self.q.get_nowait()
                if isinstance(item, tuple):
                    if chunks:
                        self.write_output(b"".join(chunks))
                        chunks = []
                    self._finished(item[1], item[2])
                else:
                    chunks.append(item)
                    if len(chunks) > 200:
                        break
        except queue.Empty:
            pass
        if chunks:
            self.write_output(b"".join(chunks))

    def _finished(self, rc, proc):
        if proc is not self.proc:
            return
        tail = self.decoder.decode(b"", final=True)
        if tail:
            self.write(tail)
        secs = time.time() - self.started
        if rc == 0:
            self.write(f"\n[finished - exit 0 - {secs:.1f} s]\n", "ok")
            self.set_status(f"finished OK ({secs:.1f} s)", "ok")
        else:
            self.write(f"\n[stopped / failed - exit {rc} - {secs:.1f} s]\n", "err")
            self.set_status(f"exit {rc} ({secs:.1f} s)", "err")

    @property
    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if not self.running:
            return
        self.write("\n[stopping...]\n", "info")
        if IS_WIN:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                           capture_output=True, creationflags=NO_WINDOW)
        else:
            import signal
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except OSError:
                self.proc.terminate()

    def rerun(self):
        if self.running:
            if not messagebox.askyesno("Run again", "This command is still running. Stop it and run again?"):
                return
            self.stop()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        self.proc = None
        self.write("\n" + "-" * 60 + "\n", "info")
        self.start()

    def send(self):
        s = self.input.get()
        self.input.delete(0, "end")
        if not self.running:
            self.write("[not running - input not sent]\n", "err")
            return
        self.write(s + "\n", "input")
        try:
            self.proc.stdin.write((s + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except OSError:
            self.write("[could not send input]\n", "err")

    def close(self):
        if self.running:
            if not messagebox.askyesno("Close tab", f"'{self.title}' is still running. Stop it and close?"):
                return
            self.stop()
        self.app.runs.remove(self)
        self.app.notebook.forget(self.frame)
        self.frame.destroy()

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    # -- text
    def set_status(self, msg, tag):
        colours = {"ok": "#2e7d32", "err": "#c62828", None: "#1565c0"}
        self.status.configure(text=msg, foreground=colours.get(tag, "#1565c0"))
        mark = {"ok": "\u2713 ", "err": "\u2717 ", None: "\u25b6 "}.get(tag, "")
        try:
            self.app.notebook.tab(self.frame, text=mark + self.title)
        except tk.TclError:
            pass
        self.stop_btn.configure(state="normal" if tag is None else "disabled")

    def write_output(self, data):
        s = ANSI.sub("", self.decoder.decode(data))
        if self.pending_cr:
            s = "\r" + s
            self.pending_cr = False
        if s.endswith("\r"):
            s, self.pending_cr = s[:-1], True
        s = s.replace("\r\n", "\n")
        at_end = self.text.yview()[1] >= 0.999
        self.text.configure(state="normal")
        for i, part in enumerate(s.split("\r")):
            if i:  # carriage return: overwrite the current line (progress bars)
                self.text.delete("end-1c linestart", "end-1c")
            self.text.insert("end", part)
        self._trim()
        self.text.configure(state="disabled")
        if at_end:
            self.text.see("end")

    def write(self, s, tag=None):
        self.text.configure(state="normal")
        self.text.insert("end", s, tag or ())
        self._trim()
        self.text.configure(state="disabled")
        self.text.see("end")

    def _trim(self):
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > MAX_LINES:
            self.text.delete("1.0", f"{lines - MAX_LINES}.0")


# ---------------------------------------------------------------- main window
class App:
    def __init__(self, root):
        self.root = root
        self.runs = []
        self.cmds = {}
        root.title("stgui - rcstock commands")
        root.geometry("1250x750")
        try:
            ttk.Style().theme_use("vista" if IS_WIN else "clam")
        except tk.TclError:
            pass

        bar = ttk.Frame(root)
        bar.pack(fill="x", padx=6, pady=6)
        ttk.Button(bar, text="Run", command=self.run_selected).pack(side="left")
        ttk.Label(bar, text="  Extra arguments:").pack(side="left")
        self.args = ttk.Entry(bar, width=50, font=("Consolas", 10))
        self.args.pack(side="left", padx=4)
        self.args.bind("<Return>", lambda e: self.run_selected())
        ttk.Button(bar, text="Open PHP page...", command=self.open_php).pack(side="left", padx=(12, 0))
        ttk.Button(bar, text="Type a command...", command=self.free_command).pack(side="left", padx=4)
        ttk.Button(bar, text="Edit list", command=self.edit_list).pack(side="right")
        ttk.Button(bar, text="Reload list", command=self.load).pack(side="right", padx=4)

        pane = ttk.PanedWindow(root, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        left = ttk.Frame(pane)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        tsb = ttk.Scrollbar(left, command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.run_selected())
        self.tree.bind("<Return>", lambda e: self.run_selected())
        self.tree.bind("<<TreeviewSelect>>", self.show_selected)
        pane.add(left, weight=1)

        self.notebook = ttk.Notebook(pane)
        pane.add(self.notebook, weight=4)

        self.info = ttk.Label(root, text="", anchor="w", font=("Consolas", 9))
        self.info.pack(fill="x", padx=6, pady=(0, 4))

        self.load()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(50, self.tick)

    def load(self):
        self.tree.delete(*self.tree.get_children())
        self.cmds.clear()
        if not os.path.exists(CMD_FILE):
            self.info.configure(text=f"Not found: {CMD_FILE}")
            return
        with open(CMD_FILE, encoding="utf-8-sig") as f:
            cmds, errors = parse_commands(f.read())
        groups = {}
        for c in cmds:
            if c.group not in groups:
                groups[c.group] = self.tree.insert("", "end", text=c.group, open=True)
            iid = self.tree.insert(groups[c.group], "end", text=c.name)
            self.cmds[iid] = c
        msg = f"{len(cmds)} commands from rcstock.commands.txt"
        if errors:
            msg += "   |   " + "; ".join(errors)
        self.info.configure(text=msg)

    def show_selected(self, _e=None):
        c = self.cmds.get(self.tree.focus())
        if c:
            extra = f"   [{'; '.join(k + ('=' + v if v else '') for k, v in c.options.items())}]" if c.options else ""
            self.info.configure(text=f"{c.folder or '.'}>  {c.command}{extra}")

    def run_selected(self):
        c = self.cmds.get(self.tree.focus())
        if not c:
            return
        args = self.args.get().strip()
        if "ask" in c.options and not args:
            args = simpledialog.askstring(c.name, c.options["ask"] or "Arguments:", parent=self.root)
            if args is None:
                return
            args = args.strip()
        self.run_cmd(c, args)

    def run_cmd(self, c, args):
        port = c.options.get("killport")
        if port:
            killed = kill_port(port)
            if killed:
                time.sleep(0.5)
        if c.command.lower().startswith("php-web"):
            bits = c.command.split()
            p = bits[2] if len(bits) > 2 else "8090"
            if port_in_use(p):
                page = bits[1] if len(bits) > 1 else ""
                url = f"http://localhost:{p}/{page}"
                webbrowser.open(url)
                self.info.configure(text=f"Port {p} already serving - opened {url}")
                return
        title = c.name + (f" {args}" if args else "")
        run = Run(self, title, c.cwd, c.command, args)
        self.runs.append(run)
        url = c.options.get("open")
        if url:
            self.root.after(1500, lambda: webbrowser.open(url))

    def open_php(self):
        path = filedialog.askopenfilename(initialdir=HERE, title="PHP page to open",
                                          filetypes=[("PHP", "*.php"), ("All", "*.*")])
        if not path:
            return
        folder, page = os.path.split(os.path.normpath(path))
        port = 8090
        while port_in_use(port) and port < 8150:
            port += 1
        run = Run(self, f"php {page}", folder, f"php-web {page} {port}")
        self.runs.append(run)

    def free_command(self):
        line = simpledialog.askstring("Type a command", "Command (runs in the rcstock folder):",
                                      parent=self.root)
        if line and line.strip():
            self.runs.append(Run(self, line.strip()[:30], HERE, line.strip()))

    def edit_list(self):
        if IS_WIN:
            os.startfile(CMD_FILE)
        else:
            webbrowser.open(CMD_FILE)

    def tick(self):
        for r in list(self.runs):
            r.poll()
        self.root.after(50, self.tick)

    def on_close(self):
        busy = [r for r in self.runs if r.running]
        if busy and not messagebox.askyesno("Exit", f"{len(busy)} command(s) still running. Stop them and exit?"):
            return
        for r in busy:
            r.stop()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
