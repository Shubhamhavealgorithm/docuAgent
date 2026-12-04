import sys
from agent import col

word = sys.argv[1]
r = col().get(where_document={"$contains": word}, include=["documents", "metadatas"])
print(f"{len(r['ids'])} chunks contain '{word}'")
for d, m in zip(r["documents"], r["metadatas"]):
    i = d.find(word)
    print(f'--- {m["source"]} p.{m["page"]}')
    print("...", d[max(0, i - 120): i + 160].replace("\n", " "), "...\n")