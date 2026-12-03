import sys
from agent import run_agent

r = run_agent(" ".join(sys.argv[1:]))
print(r["answer"])
print(r["sources"])