# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import os, sys, subprocess


def main():
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "day_agent.py"), "19:09:2025:05:05"])
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "day_agent.py"), "19:09:2025:09:15"])
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "day_agent.py"), "19:09:2025:10:00"])
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "day_agent.py"), "19:09:2025:11:00"])


if __name__ == "__main__":
    main()
