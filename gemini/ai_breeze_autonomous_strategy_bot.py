"""
ai_breeze_autonomous_strategy_bot.py
AI-Driven Autonomous Strategy Executor for ICICI Direct Breeze (with Verbose Telemetry).
"""

import configparser
import functools
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import requests
from google import genai
from google.genai import types

from ai_breeze_tools import BreezeAiToolset

SCRIPT_DIR = Path(__file__).resolve().parent
INI_PATH = SCRIPT_DIR / "ai_breeze_bot.ini"
STATE_PATH = SCRIPT_DIR / "ai_breeze_state.json"
LOG_PATH = SCRIPT_DIR / "ai_breeze_bot.log"

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist_str() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")


def load_ini(ini_path: Path) -> Dict[str, Any]:
    cp = configparser.ConfigParser(interpolation=None)
    if not ini_path.exists():
        raise FileNotFoundError(f"Missing INI config file: {ini_path}")
    cp.read(ini_path, encoding="utf-8")

    return {
        "mode": cp.get("general", "mode", fallback="PAPER").strip().upper(),
        "broker_profile": cp.get("general", "broker_profile", fallback="ic-llp").strip(),
        "default_interval_sec": max(5, cp.getint("general", "default_interval_sec", fallback=60)),
        "command_file": cp.get("general", "command_file", fallback="ai_breeze_command.json").strip(),
        "gemini_model": cp.get("ai", "model", fallback="gemini-3.8-flash").strip(),
        "temperature": cp.getfloat("ai", "temperature", fallback=0.1),
        "nifty_next_expiry": cp.get("expiry", "nifty_next_expiry", fallback="2027-01-05").strip(),
        "stock_next_expiry": cp.get("expiry", "stock_next_expiry", fallback="2027-01-25").strip(),
        "expiry_date_format": cp.get("expiry", "expiry_date_format", fallback="%d-%b-%Y").strip(),
        "order_type": cp.get("execution", "order_type", fallback="limit").strip().lower(),
        "limit_buffer_pct": cp.getfloat("execution", "limit_buffer_pct", fallback=0.50),
        "default_lots": max(1, cp.getint("execution", "default_lots", fallback=1)),
        "eod_squareoff_time": cp.get("safeguards", "eod_squareoff_time", fallback="15:20").strip(),
        "max_loss_inr": cp.getfloat("safeguards", "max_loss_inr", fallback=15000.0),
        "ntfy_topic": cp.get("ntfy", "topic", fallback="").strip(),
    }


def parse_interval_seconds(raw_val: Any, fallback_sec: int) -> int:
    if raw_val is None:
        return fallback_sec
    s = str(raw_val).strip().lower()
    if not s:
        return fallback_sec
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|h|hr|hrs|hour|hours)?$", s)
    if not m:
        return fallback_sec
    num = float(m.group(1))
    unit = (m.group(2) or "min").lower()
    if unit.startswith("s"):
        return max(5, int(num))
    if unit.startswith("h"):
        return max(60, int(num * 3600))
    return max(5, int(num * 60))


SYSTEM_PROMPT = """
You are an autonomous ICICI Direct Breeze options & equity execution agent.
You have tools to query live spot quotes, fetch NFO option chains, check open positions/funds,
place option/cash orders, arm Stop-Loss/Target rules, and square off positions.

Rules when executing a user's `trade` instruction:
1. First call `get_positions_and_funds` and `get_spot_quote` for the underlying symbol.
2. Determine the exact `expiry_date` from the user's instruction or from the configured expiries in the prompt
   (NIFTY -> nifty_next_expiry; non-NIFTY stocks like BSE -> stock_next_expiry), and pass it explicitly to `get_option_chain`.
3. For a Bull Call Spread: BUY 1 ATM/slightly ITM Call strike and SELL 1 OTM Call strike (1–3 strikes higher)
   for the SAME expiry and SAME number of lots (`default_lots` unless user specifies otherwise).
   Place the BUY leg first, then the SELL leg, using a consistent `strategy_tag` (e.g., `"bse_bull_call"`).
4. If the user specifies a Stop-Loss (e.g., "SL 30% of the premium") and/or a Target (e.g., "target when bse crosses 4395"):
   - Immediately call `arm_strategy_exit_rules` with the matching `strategy_tag`, `underlying_symbol`,
     `stop_loss_premium_pct`, and `target_spot_above` (or `target_spot_below`).
5. Do NOT duplicate trades if `get_positions_and_funds` shows the strategy legs are already open.
6. Finish with a concise, factual summary of all legs executed and exit rules armed.
"""


class AutonomousAiBreezeBot:
    def __init__(self, ini_path: Path = INI_PATH):
        self.cfg = load_ini(ini_path)
        self.cmd_path = (SCRIPT_DIR / self.cfg["command_file"]).resolve()
        self._file_lock = threading.RLock()
        self._stop_event = threading.Event()
        self._last_executed_trade: str = ""
        self._warned_error_trade: str = ""

        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise EnvironmentError("GEMINI_API_KEY environment variable is not set.")

        self.genai_client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=45_000),
        )

        self.toolset = BreezeAiToolset(
            cfg=self.cfg,
            log_fn=self.append_update,
            notify_fn=self.send_ntfy,
            state_file=STATE_PATH,
        )
        self._ensure_command_file()

    def _ensure_command_file(self) -> None:
        if not self.cmd_path.exists():
            default_cmd = {
                "trade": "",
                "interval": "1 min",
                "exit now": "no",
                "update": "",
            }
            self.write_command_json(default_cmd)

    def read_command_json(self) -> Dict[str, Any]:
        with self._file_lock:
            for _ in range(5):
                try:
                    return json.loads(self.cmd_path.read_text(encoding="utf-8"))
                except PermissionError:
                    time.sleep(0.05)
                except Exception as e:
                    self.write_verbose_log(f"[WARN] Could not parse {self.cmd_path.name}: {e}")
                    return {}
            return {}

    def write_command_json(self, data: Dict[str, Any]) -> None:
        payload = json.dumps(data, indent=2, ensure_ascii=False)
        with self._file_lock:
            tmp = self.cmd_path.with_suffix(".tmp")
            for attempt in range(8):
                try:
                    tmp.write_text(payload, encoding="utf-8")
                    tmp.replace(self.cmd_path)
                    return
                except PermissionError:
                    time.sleep(0.08 * (attempt + 1))

            for attempt in range(5):
                try:
                    with open(self.cmd_path, "w", encoding="utf-8") as f:
                        f.write(payload)
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                    return
                except PermissionError:
                    time.sleep(0.1)

    def write_verbose_log(self, line: str) -> None:
        """Prints to console and appends to ai_breeze_bot.log without cluttering JSON update."""
        print(line, flush=True)
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def append_update(self, message: str, status: Optional[str] = None) -> None:
        line = f"[{now_ist_str()}] {message}"
        self.write_verbose_log(line)
        with self._file_lock:
            data = self.read_command_json()
            prev = str(data.get("update", "")).strip()
            combined = f"{prev}\n{line}".strip() if prev else line
            lines = combined.splitlines()
            if len(lines) > 40:
                combined = "\n".join(lines[-40:])
            data["update"] = combined
            if status is not None:
                data["status"] = status
            self.write_command_json(data)

    def update_heartbeat(self, note: str) -> None:
        """Updates lightweight live status fields in command JSON every cycle."""
        with self._file_lock:
            data = self.read_command_json()
            if not data:
                return
            with self.toolset._lock:
                legs_cnt = len(self.toolset.state.get("active_legs", []))
                rules = self.toolset.state.get("exit_rules", {})
            data["heartbeat"] = f"[{now_ist_str()}] {note} | Active Legs: {legs_cnt} | Armed Rules: {list(rules.keys())}"
            self.write_command_json(data)

    def send_ntfy(self, title: str, message: str, priority: str = "default") -> None:
        topic = self.cfg.get("ntfy_topic", "")
        if not topic:
            return
        safe_title = title.replace("₹", "Rs ").encode("ascii", "ignore").decode().strip() or "AI Breeze Bot"
        try:
            requests.post(
                f"https://ntfy.sh/{topic}",
                data=message.encode("utf-8"),
                headers={"Title": safe_title, "Priority": priority},
                timeout=6,
            )
        except Exception:
            pass

    def _build_verbose_tools(self) -> List[Callable[..., Any]]:
        """Wraps every Breeze tool so each call & result is logged live to console and JSON `update`."""
        wrapped_list: List[Callable[..., Any]] = []
        step_counter = {"n": 0}

        for fn in self.toolset.get_gemini_tools():
            @functools.wraps(fn)
            def _wrapper(*args, _fn=fn, **kwargs):
                step_counter["n"] += 1
                step_no = step_counter["n"]
                arg_str = json.dumps(kwargs, default=str) if kwargs else str(args)
                self.append_update(f"[TOOL #{step_no}] Calling {_fn.__name__}({arg_str})...")
                res = _fn(*args, **kwargs)
                full_res_str = json.dumps(res, default=str)
                self.write_verbose_log(f"[{now_ist_str()}] [TOOL #{step_no} FULL RESULT] {full_res_str}")
                short_res = full_res_str if len(full_res_str) <= 320 else full_res_str[:317] + "..."
                self.append_update(f"[TOOL #{step_no} DONE] {_fn.__name__} -> {short_res}")
                return res

            wrapped_list.append(_wrapper)
        return wrapped_list

    def _acknowledge_trade(self, trade_text: str) -> str:
        self.write_verbose_log(f"[{now_ist_str()}] [VERBOSE] Sending trade text to Gemini for plain-English acknowledgment...")
        try:
            resp = self.genai_client.models.generate_content(
                model=self.cfg["gemini_model"],
                contents=(
                    "Restate this trading instruction in one clear sentence starting strictly with "
                    "'I have read and understood the trade: '.\n\nInstruction: " + trade_text
                ),
                config=types.GenerateContentConfig(temperature=0.0),
            )
            ack = (resp.text or "").strip()
            if not ack.lower().startswith("i have read and understood the trade"):
                ack = f"I have read and understood the trade: {trade_text}"
            return ack
        except Exception as e:
            self.write_verbose_log(f"[{now_ist_str()}] [WARN] Ack generation fallback ({e})")
            return f"I have read and understood the trade: {trade_text}"

    def _execute_trade_with_ai(self, trade_text: str) -> None:
        ack = self._acknowledge_trade(trade_text)
        self.append_update(ack, status="PROCESSING")

        verbose_tools = self._build_verbose_tools()
        chat = self.genai_client.chats.create(
            model=self.cfg["gemini_model"],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=self.cfg["temperature"],
                thinking_config=types.ThinkingConfig(thinking_budget=1024),
                tools=verbose_tools,
            ),
        )

        prompt = (
            f"Execution Mode: {self.cfg['mode']} | Default Lots: {self.cfg['default_lots']}\n"
            f"Configured Next Expiries -> NIFTY: {self.cfg['nifty_next_expiry']}, "
            f"Stocks (BSE/etc.): {self.cfg['stock_next_expiry']}\n"
            f"User Trade Instruction: {trade_text}\n"
            "Execute the required broker lookups, place the trade legs, arm any SL/Target rules, and report the outcome."
        )

        self.append_update("[VERBOSE] Dispatching strategy prompt to Gemini Agent...")
        try:
            response = chat.send_message(prompt)
            summary = (response.text or "Trade workflow completed.").strip()
            self.append_update(summary, status="ACTIVE")
        except Exception as e:
            err_msg = f"AI Execution Error: {type(e).__name__}: {e}"
            self.append_update(err_msg, status="ERROR")
            self.send_ntfy("AI Breeze Bot Error", err_msg, "urgent")

    def _handle_emergency_exit(self) -> None:
        self.append_update("Emergency 'exit now: yes' detected! Squaring off all active strategy legs...", status="EXITING")
        res = self.toolset.square_off_all_strategy_legs(reason="MANUAL_EXIT_NOW_FLAG")
        with self._file_lock:
            data = self.read_command_json()
            data["exit now"] = "no"
            data["status"] = "EXITED"
            self.write_command_json(data)
        self.append_update(f"Square-off complete: {json.dumps(res, default=str)}")

    def run(self) -> None:
        self.toolset.start_risk_watcher()
        self.append_update(
            f"AI Breeze Bot started in {self.cfg['mode']} mode "
            f"(Profile: {self.cfg['broker_profile']}, Model: {self.cfg['gemini_model']}, "
            f"allow_trading={self.toolset.breeze.allow_trading}). Watching {self.cmd_path.name}..."
        )

        try:
            while not self._stop_event.is_set():
                cmd = self.read_command_json()
                exit_flag = str(cmd.get("exit now", "no")).strip().lower()
                if exit_flag in ("yes", "true", "1", "now"):
                    self._handle_emergency_exit()

                trade_text = str(cmd.get("trade", "")).strip()
                cur_status = str(cmd.get("status", "")).strip().upper()

                if not trade_text:
                    self.update_heartbeat("Idle (no trade instruction in 'trade' field)")
                elif cur_status == "ERROR":
                    if self._warned_error_trade != trade_text:
                        self._warned_error_trade = trade_text
                        self.append_update(
                            "[PAUSED ON ERROR] 'status' is 'ERROR' in command JSON. "
                            "Clear 'status' (or edit 'trade') to re-run."
                        )
                    self.update_heartbeat("Paused (status=ERROR; clear 'status' in JSON to retry)")
                elif trade_text != self._last_executed_trade:
                    self._warned_error_trade = ""
                    self._last_executed_trade = trade_text
                    self._execute_trade_with_ai(trade_text)
                else:
                    self.update_heartbeat(f"Monitoring active trade ({cur_status or 'ACTIVE'})")

                target_sleep = parse_interval_seconds(cmd.get("interval"), self.cfg["default_interval_sec"])
                self.write_verbose_log(f"[{now_ist_str()}] [VERBOSE] Next command poll in {target_sleep}s (watching 'exit now' & 'interval' every 1s)...")
                elapsed = 0
                while elapsed < target_sleep and not self._stop_event.is_set():
                    time.sleep(1)
                    elapsed += 1
                    live_cmd = self.read_command_json()
                    if str(live_cmd.get("exit now", "no")).strip().lower() in ("yes", "true", "1", "now"):
                        break
                    live_trade = str(live_cmd.get("trade", "")).strip()
                    live_status = str(live_cmd.get("status", "")).strip().upper()
                    if live_trade and live_trade != self._last_executed_trade and live_status != "ERROR":
                        break
                    new_sleep = parse_interval_seconds(live_cmd.get("interval"), self.cfg["default_interval_sec"])
                    if new_sleep != target_sleep:
                        self.append_update(f"[VERBOSE] Interval changed mid-cycle to {new_sleep}s.")
                        target_sleep = new_sleep

        except KeyboardInterrupt:
            self.append_update("Bot stopped manually by user.")
        finally:
            self._stop_event.set()
            self.toolset.stop_risk_watcher()


if __name__ == "__main__":
    bot = AutonomousAiBreezeBot()
    bot.run()