"""Turn a ParsedDocument into retrieval-ready chunks.

Chunks stay small enough for focused evidence citation (a reviewer should
see a specific paragraph, not a whole section, behind a score) but large
enough to preserve context.
"""
from __future__ import annotations

from dataclasses import dataclass

from src import config
from src.ingestion.parser import ParsedDocument


@dataclass
class Chunk:
    section: str
    text: str


def _split_paragraphs(text: str) -> list[str]:
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    return paras if paras else [text.strip()]


def chunk_document(doc: ParsedDocument, max_chars: int = config.CHUNK_MAX_CHARS) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section in doc.sections:
        paragraphs = _split_paragraphs(section.text)
        buf = ""
        for para in paragraphs:
            candidate = f"{buf}\n\n{para}" if buf else para
            if len(candidate) > max_chars and buf:
                chunks.append(Chunk(section=section.title, text=buf.strip()))
                buf = para
            else:
                buf = candidate
        if buf.strip():
            chunks.append(Chunk(section=section.title, text=buf.strip()))
    return chunks
