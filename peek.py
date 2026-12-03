import sys
from agent import col

q = " ".join(sys.argv[1:])
res = col().query(query_texts=[q], n_results=4)
for d, m in zip(res["documents"][0], res["metadatas"][0]):
    print(f'--- {m["source"]} p.{m["page"]}\n{d[:300]}\n')