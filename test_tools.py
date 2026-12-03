import traceback
from agent import run_agent

try:
    print(run_agent("What is this document about?"))
except Exception:
    traceback.print_exc()