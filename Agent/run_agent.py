#this file runs the agent

import os
from sys import argv


seq = argv[1]

print("Running agent with arguments: ", seq)

if seq=='1':
    os.system("python data/agent_eod_data.py")

