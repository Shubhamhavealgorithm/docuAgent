"""Tool-calling RAG agent. Works with any OpenAI-compatible API (Gemini free tier by default)."""
import json
import os
import sqlite3
import time

import chromadb
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)  # load .env file if present, override existing env vars
MODEL = os.getenv("MODEL", "gemini-3.5-flash-lite")
BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
PRICE_IN = float(os.getenv("PRICE_IN_PER_M", "0"))
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_M", "0"))
MAX_STEPS = 5

client = OpenAI(api_key=os.getenv("LLM_API_KEY"), base_url=BASE_URL,max_retries=3, timeout=30)
_chroma = chromadb.PersistentClient(path="chroma_db")


def col(ws="default"):
    return _chroma.get_or_create_collection("docs" if ws == "default" else f"ws_{ws}")


collection = col()

db = sqlite3.connect("app.db", check_same_thread=False)
db.execute("""CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY, summary TEXT, priority TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
db.execute("""CREATE TABLE IF NOT EXISTS queries (
    id INTEGER PRIMARY KEY, question TEXT, latency_s REAL, input_tokens INT,
    output_tokens INT, cost_usd REAL, tool_calls INT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")

SYSTEM = (
    "You answer questions using only the document excerpts returned by search_documents. "
    "Cite the source file and page for every claim. If the excerpts do not contain the answer, "
    "say so and offer to create a support ticket with create_ticket. Do not guess."
)

TOOLS = [
    {"type": "function", "function": {
        "name": "search_documents",
        "description": "Semantic search over the ingested documents. Returns text chunks with source file and page.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"},
            "k": {"type": "integer", "description": "Number of chunks, default 4"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "create_ticket",
        "description": "Create a support ticket when the documents cannot answer the question.",
        "parameters": {"type": "object", "properties": {
            "summary": {"type": "string"},
            "priority": {"type": "string", "enum": ["low", "normal", "high"]}},
            "required": ["summary"]}}},
]


def search_documents(query, k=4, ws="default", docs=None):
    where = {"source": {"$in": docs}} if docs else None
    res = col(ws).query(query_texts=[query], n_results=k, where=where)
    return [
        {"source": m["source"], "page": m["page"], "text": d}
        for d, m in zip(res["documents"][0], res["metadatas"][0])
    ]


def create_ticket(summary, priority="normal", ws="default", docs=None):
    cur = db.execute("INSERT INTO tickets (summary, priority) VALUES (?, ?)", (summary, priority))
    db.commit()
    return {"ticket_id": cur.lastrowid, "status": "created"}


TOOL_FUNCS = {"search_documents": search_documents, "create_ticket": create_ticket}


def run_agent(question, ws="default", docs=None):
    start = time.time()
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    in_tok = out_tok = n_tools = 0
    sources = []
    answer = "Stopped: too many steps."

    for _ in range(MAX_STEPS):
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        if resp.usage:
            in_tok += resp.usage.prompt_tokens or 0
            out_tok += resp.usage.completion_tokens or 0
        msg = resp.choices[0].message

        if not msg.tool_calls:
            answer = msg.content or ""
            break

        messages.append(msg.model_dump(exclude_none=True))
        for tc in msg.tool_calls:
            n_tools += 1
            try:
                args = json.loads(tc.function.arguments or "{}")
                print("SEARCH:", tc.function.name, args)
                out = TOOL_FUNCS[tc.function.name](**args, ws=ws, docs=docs)
                if tc.function.name == "search_documents":
                    sources += [f'{h["source"]} p.{h["page"]}' for h in out]
            except Exception as e:  # return the error to the model instead of crashing
                out = {"error": str(e)}
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(out)})

    latency = time.time() - start
    cost = (in_tok * PRICE_IN + out_tok * PRICE_OUT) / 1_000_000
    db.execute(
        "INSERT INTO queries (question, latency_s, input_tokens, output_tokens, cost_usd, tool_calls)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (question, latency, in_tok, out_tok, cost, n_tools),
    )
    db.commit()
    return {
        "answer": answer,
        "sources": sorted(set(sources)),
        "latency_s": round(latency, 2),
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": round(cost, 6),
        "tool_calls": n_tools,
    }