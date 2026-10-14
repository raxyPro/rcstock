#this file runs the agent

import os
import sys
from sys import argv


seq = argv[1]

print("Running agent with arguments: ", seq)

if seq=='1':
    os.system(f'"{sys.executable}" "{os.path.join(os.path.dirname(os.path.abspath(__file__)), "ingest", "eod_nse.py")}"')

