"""End-to-end ingestion of a single uploaded proposal file into the DB."""
from __future__ import annotations

from src import db
from src.embeddings.embedder import embed_texts
from src.ingestion.chunker import chunk_document
from src.ingestion.parser import parse_proposal


def ingest_proposal(filepath: str) -> int:
    doc = parse_proposal(filepath)
    proposal_id = db.insert(
        "proposals",
        filename=doc.filename,
        raw_text=doc.full_text,
        parse_warnings=db.dumps(doc.warnings),
        created_at=db.now(),
    )

    chunks = chunk_document(doc)
    if chunks:
        vectors = embed_texts([c.text for c in chunks])
        with db.connect() as conn:
            for chunk, vec in zip(chunks, vectors):
                conn.execute(
                    "INSERT INTO chunks (proposal_id, section, text, embedding) VALUES (?, ?, ?, ?)",
                    (proposal_id, chunk.section, chunk.text, vec.astype("float32").tobytes()),
                )
    return proposal_id


def ingest_batch(filepaths: list[str]) -> list[int]:
    return [ingest_proposal(fp) for fp in filepaths]
