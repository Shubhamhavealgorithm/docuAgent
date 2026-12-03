"""Ingest PDFs from ./docs into a persistent Chroma collection."""
import time
from pathlib import Path

import chromadb
from pypdf import PdfReader

CHUNK, OVERLAP = 800, 100


def chunk(text):
    step = CHUNK - OVERLAP
    return [text[i:i + CHUNK] for i in range(0, len(text), step) if text[i:i + CHUNK].strip()]


def main():
    start = time.time()
    collection = chromadb.PersistentClient(path="chroma_db").get_or_create_collection("docs")
    total = 0
    for pdf in sorted(Path("docs").glob("*.pdf")):
        reader = PdfReader(str(pdf))
        before = total
        for page_no, page in enumerate(reader.pages, start=1):
            for i, piece in enumerate(chunk(page.extract_text() or "")):
                collection.upsert(
                    ids=[f"{pdf.name}-{page_no}-{i}"],
                    documents=[piece],
                    metadatas=[{"source": pdf.name, "page": page_no}]
                )
                total += 1
        print(f"ingested {pdf.name} ({len(reader.pages)} pages, {total - before} chunks)")
        if total == before:
            print(f"  WARNING: no text extracted from {pdf.name} (scanned PDF? needs OCR)")
    print(f"{total} chunks in {time.time() - start:.1f}s")


if __name__ == "__main__":
    main()
