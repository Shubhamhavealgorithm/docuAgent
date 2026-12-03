"""DocuAgent API + UI. Run: uvicorn main:app --reload  ->  http://localhost:8000"""
import datetime
import io
import re
import traceback

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pypdf import PdfReader

from agent import col, run_agent
from ingest import chunk

DAILY_LIMIT, MAX_FILES, MAX_MB = 20, 5, 10
used = {}  # (workspace, date) -> count. Move to Redis for multi-instance deploys.
app = FastAPI(title="DocuAgent")


def ws_id(x):
    if not x or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{6,38}[a-zA-Z0-9]", x):
        raise HTTPException(400, "Invalid workspace")
    return x


def docs_of(c):
    names = {}
    for m in c.get(include=["metadatas"])["metadatas"]:
        names[m["source"]] = names.get(m["source"], 0) + 1
    return [{"name": k, "chunks": v} for k, v in sorted(names.items())]


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    docs: list[str] = []


@app.get("/api/docs")
def list_docs(x_workspace: str = Header(None)):
    return docs_of(col(ws_id(x_workspace)))


@app.post("/api/docs")
async def upload(file: UploadFile = File(...), x_workspace: str = Header(None)):
    c = col(ws_id(x_workspace))
    name = (file.filename or "").split("/")[-1]
    if not name.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported")
    if len(docs_of(c)) >= MAX_FILES:
        raise HTTPException(400, f"Limit of {MAX_FILES} documents reached")
    data = await file.read()
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(400, f"File exceeds {MAX_MB} MB")
    try:
        pages = PdfReader(io.BytesIO(data)).pages
        n = 0
        for p_no, page in enumerate(pages, 1):
            for i, piece in enumerate(chunk(page.extract_text() or "")):
                c.upsert(ids=[f"{name}-{p_no}-{i}"], documents=[piece],
                         metadatas=[{"source": name, "page": p_no}])
                n += 1
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(400, f"Could not index this PDF: {type(e).__name__}: {str(e)[:200]}")
    # if n == 0:
    #     raise HTTPException(400, "No extractable text (scanned PDF?)")
    return {"name": name, "chunks": n}


@app.delete("/api/docs/{name}")
def delete_doc(name: str, x_workspace: str = Header(None)):
    col(ws_id(x_workspace)).delete(where={"source": name})
    return {"deleted": name}


@app.get("/api/usage")
def usage(x_workspace: str = Header(None)):
    ws = ws_id(x_workspace)
    return {"remaining": DAILY_LIMIT - used.get((ws, datetime.date.today()), 0), "limit": DAILY_LIMIT}


@app.post("/api/ask")
def ask(body: Ask, x_workspace: str = Header(None)):
    ws = ws_id(x_workspace)
    if not docs_of(col(ws)):
        raise HTTPException(400, "Upload a document first")
    key = (ws, datetime.date.today())
    if used.get(key, 0) >= DAILY_LIMIT:
        raise HTTPException(429, "Daily question limit reached. Try again tomorrow.")
    try:
        r = run_agent(body.question, ws, body.docs or None) # type: ignore
    except Exception:
        raise HTTPException(502, "The AI service failed. Please try again.")
    used[key] = used.get(key, 0) + 1
    r["remaining"] = DAILY_LIMIT - used[key]
    return r


app.mount("/", StaticFiles(directory="static", html=True), name="static")