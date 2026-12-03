# RAG Agent

Tool-calling RAG agent over PDF documents, served with FastAPI. Logs latency, tokens and cost for every query.

**Stack:** Python, FastAPI, Claude API (tool calling), ChromaDB, SQLite

## How it works
1. `ingest.py` splits PDFs into overlapping chunks and stores them in ChromaDB.
2. `agent.py` runs a tool-calling loop: the model calls `search_documents` (retrieval) and `create_ticket` (action) until it can answer with citations.
3. Every query is logged to SQLite (latency, input/output tokens, cost, tool calls).
4. `eval.py` measures retrieval hit rate, answer accuracy, latency and cost on a labeled question set.

## Run
```bash
pip install -r requirements.txt
cp .env.example .env        # add your key and model prices
# put PDFs in ./docs
python ingest.py
uvicorn main:app --reload
curl -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question":"..."}'
curl localhost:8000/stats
python eval.py --e2e
```

## Results
## Results

Evaluated on an 18-question hand-written test set (`eval_set.json`) using Gemini free tier.

| Metric | Value |
|---|---|
| Documents / chunks | 5 PDFs (153 pages) / 398 chunks |
| Retrieval hit@4 | 72% (13/18) |
| Answer accuracy | 61% (11/18) |
| Avg latency | ~7.05s |
| Avg cost per query | $0.00 (free tier) |

## UI
![DocuAgent](image.png)