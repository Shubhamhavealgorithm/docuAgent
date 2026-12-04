"""Evaluate retrieval hit rate (free) and, with --e2e, answer accuracy, latency and cost.
Usage: python eval.py            # retrieval only
       python eval.py --e2e      # also runs the agent on every question
"""
import json
import sys
import time
from tracemalloc import start

from agent import collection, run_agent

K = 4

def main():
    e2e = "--e2e" in sys.argv
    cases = json.load(open("eval_set.json"))
    start = int(sys.argv[sys.argv.index("--start") + 1]) if "--start" in sys.argv else 0
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    cases = cases[start:start + limit] if limit else cases[start:]
    hits = correct = page_hits = page_n = 0
    lat = cost = 0.0

    for c in cases:
        res = collection.query(query_texts=[c["question"]], n_results=K)
        retrieved = {m["source"] for m in res["metadatas"][0]}
        hit = c["expected_source"] in retrieved
        hits += hit
        pages = {(m["source"], m["page"]) for m in res["metadatas"][0]}
        exp = c.get("expected_page")
        if exp is not None:
            exp = [exp] if isinstance(exp, int) else exp
            page_hits += any((c["expected_source"], p) in pages for p in exp)
            page_n += 1
        line = f'{"HIT " if hit else "MISS"} {c["question"][:60]}'
        if e2e:
            r = run_agent(c["question"])
            kws = c["expected_keyword"]
            kws = [kws] if isinstance(kws, str) else kws
            ok = any(k.lower() in r["answer"].lower() for k in kws)
            correct += ok
            lat += r["latency_s"]
            cost += r["cost_usd"]
            line += f' | answer {"OK " if ok else "BAD"} | {r["latency_s"]}s | ${r["cost_usd"]}'
        print(line)

    n = len(cases)
    print(f"\nRetrieval hit@{K}: {hits}/{n} = {hits / n:.0%}")
    if page_n:
        print(f"Page-level hit@{K}: {page_hits}/{page_n} = {page_hits / page_n:.0%}")
    if e2e:
        print(f"Answer accuracy: {correct}/{n} = {correct / n:.0%}")
        print(f"Avg latency: {lat / n:.2f}s | Avg cost/query: ${cost / n:.5f}")


if __name__ == "__main__":
    main()
