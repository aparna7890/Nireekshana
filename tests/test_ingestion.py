"""Tests for the parser and chunker (M1).

Core contract: parse_proposal() NEVER raises. It always returns a
ParsedDocument with zero or more sections and zero or more warnings.
The pipeline handles empty sections gracefully (scores zero, surfaces
the warning to the reviewer).
"""
import io
import os
import struct
import tempfile
from pathlib import Path

import pytest

from src.ingestion.parser import ParsedDocument, ParsedSection, parse_proposal
from src.ingestion.chunker import chunk_document, Chunk
from src import config


def _write_temp(suffix: str, content: bytes) -> str:
    f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    f.write(content)
    f.close()
    return f.name


# ---- parse_proposal never raises ------------------------------------

def test_parse_empty_pdf_does_not_raise():
    path = _write_temp(".pdf", b"%PDF-1.4\n%%EOF")
    try:
        result = parse_proposal(path)
        assert isinstance(result, ParsedDocument)
    finally:
        os.unlink(path)


def test_parse_garbage_bytes_does_not_raise():
    path = _write_temp(".pdf", b"\x00\x01\x02\x03garbage")
    try:
        result = parse_proposal(path)
        assert isinstance(result, ParsedDocument)
        assert len(result.warnings) > 0
    finally:
        os.unlink(path)


def test_parse_empty_pptx_does_not_raise():
    # Write a minimal valid zip (empty PPTX is a zip file)
    import zipfile
    path = _write_temp(".pptx", b"")
    try:
        result = parse_proposal(path)
        assert isinstance(result, ParsedDocument)
    finally:
        os.unlink(path)


def test_parse_unsupported_type_returns_warning():
    path = _write_temp(".docx", b"irrelevant")
    try:
        result = parse_proposal(path)
        assert isinstance(result, ParsedDocument)
        assert len(result.warnings) > 0
        assert result.sections == []
    finally:
        os.unlink(path)


# ---- ParsedDocument structure ---------------------------------------

def test_parsed_document_has_required_attrs():
    doc = ParsedDocument(filename="test.pdf")
    assert hasattr(doc, "filename")
    assert hasattr(doc, "sections")
    assert hasattr(doc, "warnings")
    assert hasattr(doc, "full_text")
    assert hasattr(doc, "has_technical_section")


def test_parsed_section_has_required_attrs():
    section = ParsedSection(title="Technical Approach", text="We use a REST API.")
    assert hasattr(section, "title")
    assert hasattr(section, "text")


# ---- chunker ---------------------------------------------------------

def test_chunker_respects_max_chars():
    # The chunker splits on paragraph boundaries (\n\n), so the input must
    # have multiple paragraphs for splitting to happen. A single paragraph
    # with no \n\n separators cannot be split further — that's by design.
    paragraphs = "\n\n".join("word " * 30 for _ in range(20))  # 20 paragraphs × ~150 chars each
    doc = ParsedDocument(
        filename="test.txt",
        sections=[ParsedSection(title="body", text=paragraphs)],
    )
    chunks = chunk_document(doc, max_chars=200)
    assert len(chunks) > 1  # should have been split into multiple chunks
    for chunk in chunks:
        # Each chunk is at most one paragraph over the limit (paragraph boundary tolerance)
        assert len(chunk.text) <= 400


def test_chunker_empty_doc_returns_empty_list():
    doc = ParsedDocument(filename="empty.pdf", sections=[])
    assert chunk_document(doc) == []
