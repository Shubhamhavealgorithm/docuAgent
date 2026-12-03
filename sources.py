from collections import Counter
from agent import col

r = col().get(include=["metadatas"])
for name, n in sorted(Counter(m["source"] for m in r["metadatas"]).items()):
    print(n, name)