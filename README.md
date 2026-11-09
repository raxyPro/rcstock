# rcpro.in

this corrosponds to the rcpro.in files on namecheap

## stgui - run all commands from one window (added 2026-11-09)

Start: `pythonw stgui.py` (in this folder). Commands are listed in `rcstock.commands.txt`
(`[Group]` lines, then `Name | folder | command | options`; press **Reload list** after editing).

- Double-click a command (or Run). Text in **Extra arguments** is added to the end of the command.
- Each run gets its own tab: live output, **Input** box (for prompts such as login tokens), Stop, Run again, Clear, Close.
- `php-web page.php 8090` serves that folder with PHP and opens the page; **Open PHP page...** does the same for any .php file.
- Options: `ask=prompt` (ask for arguments), `killport=5070` (stop an old server first), `open=URL`.
- The 14 launcher .bat files in this root folder were removed on 2026-11-09 (the .bat files inside subfolders stay).
