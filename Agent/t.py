import sys
import time
import subprocess

filename = sys.argv[0]
args = ""
args_list = args.strip().split() if args.strip() else []
try:
    start = time.time()
    result = subprocess.run(
        [sys.executable, filename] + args_list,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=60
    )
    end = time.time()
    output = result.stdout
except Exception as e:
    output = str(e)
    end = time.time()
