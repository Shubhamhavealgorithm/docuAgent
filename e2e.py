import json
import os
import sys
import time

from agent import run_agent

OUT = "e2e_results.jsonl"
PAUSE = 12  # seconds between questions, to stay under the per-minute limit


def ask(q):
    for i in range(6):
        try:
            return run_agent(q)
        except Exception as e:
            if "429" not in str(e) or i == 5:
                raise
            wait = 30 * (i + 1)
            print(f"  429: {str(e)[:200]}\n  waiting {wait}s...")
            time.sleep(wait)


def correct(c, r):
    kws = c["expected_keyword"]
    kws = [kws] if isinstance(kws, str) else kws
    return any(k.lower() in r["answer"].lower() for k in kws)


if "--fresh" in sys.argv and os.path.exists(OUT):
    os.remove(OUT)

done = {}
if os.path.exists(OUT):
    for line in open(OUT):
        r = json.loads(line)
        done[r["question"]] = r

cases = json.load(open("eval_set.json"))
for c in cases:
    q = c["question"]
    if q in done:
        continue
    try:
        r = ask(q)
    except Exception as e:
        print("STOPPED:", type(e).__name__, str(e)[:200])
        print("Run the same command later to resume.")
        break
    r["question"] = q
    open(OUT, "a").write(json.dumps(r) + "\n")
    done[q] = r
    print(("OK  " if correct(c, r) else "BAD ") + q[:60], f'| {r["latency_s"]}s')
    time.sleep(PAUSE)

rows = [(c, done[c["question"]]) for c in cases if c["question"] in done]
n = len(rows)
if n:
    ok = sum(correct(c, r) for c, r in rows)
    print(f"\nAnswered {n}/{len(cases)}")
    print(f"Keyword accuracy: {ok}/{n} = {ok / n:.0%}")
    print(f"Avg latency: {sum(r['latency_s'] for _, r in rows) / n:.2f}s | "
          f"Avg tokens: {sum(r['input_tokens'] + r['output_tokens'] for _, r in rows) / n:.0f}")