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

Evaluated on an 18-question hand-written test set (`eval_set.json`) over 5 PDFs (153 pages, 490 chunks), using the Gemini free tier.

| Metric | Value |
|---|---|
| File-level hit@4 | 94% (17/18) |
| Keyword-match accuracy | 94% (17/18) |
| Avg latency | 5.1s (free tier, includes rate-limit retries) |
| Avg tokens per query | ~2,100 |
| Cost | $0 (free tier) |

### Evaluation notes
- Labels were reviewed against the source PDFs; N were corrected after manual review, and one multi-document question was replaced because the scoring supports a single expected file.
- One scanned PDF had no text layer and was silently dropped by the first ingest. Adding OCR (ocrmypdf) and an ingestion warning fixed it.
- Known answer miss: "The number one complaint among Tempur-Pedic owners was". The answer is in the index, but its chunk mixes several slide topics and ranks too low. File-level scoring cannot see this, since the right file is retrieved.
- Known retrieval miss: "What Nation Farming mission aims at?". The raw question retrieves the wrong file, but the agent rewrites its search query and still answers correctly. The retrieval metric is therefore a proxy for what the agent sees.
- Keyword matching is a rough metric. Short keywords can match by accident, and correct answers worded differently can fail.
- OCR handles equations and tables poorly, so questions about those were avoided.
## UI
![DocuAgent](image.png)