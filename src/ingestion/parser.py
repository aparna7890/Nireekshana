"""Parse PDF and PPTX proposals into section-aware text.

Design note (see ARCHITECTURE.md / ADR-001): we keep parsing forgiving by
design. A malformed file must produce a proposal record with a warning,
never an unhandled exception that kills the batch — organizers are
uploading hundreds of files and one bad PDF should not stop the run.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF
from pptx import Presentation


@dataclass
class ParsedSection:
    title: str
    text: str


@dataclass
class ParsedDocument:
    filename: str
    sections: list[ParsedSection] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n\n".join(f"[{s.title}]\n{s.text}" for s in self.sections)

    @property
    def has_technical_section(self) -> bool:
        keywords = ("technical", "architecture", "approach", "implementation", "stack")
        return any(any(k in s.title.lower() for k in keywords) for s in self.sections)


HEADING_PATTERN = re.compile(
    r"^\s*(#{1,3}\s*)?(problem|solution|approach|technical|architecture|"
    r"implementation|timeline|team|feasibility|impact|summary|overview|"
    r"introduction|methodology|tech stack|stack|roadmap|conclusion)\b.*$",
    re.IGNORECASE,
)


def _split_into_sections(raw_text: str) -> list[ParsedSection]:
    """Heuristic section split: a line that looks like a heading starts a
    new section. If nothing matches, the whole document is one section
    titled 'body' — itself a signal worth keeping (see spec 4.1: a
    proposal with no recognizable structure is informative)."""
    lines = raw_text.splitlines()
    sections: list[ParsedSection] = []
    current_title = "body"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped and HEADING_PATTERN.match(stripped) and len(stripped) < 80:
            if current_lines:
                sections.append(ParsedSection(current_title, "\n".join(current_lines).strip()))
            current_title = stripped.strip("# ").strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        sections.append(ParsedSection(current_title, "\n".join(current_lines).strip()))

    return [s for s in sections if s.text]


def parse_pdf(path: str | Path) -> ParsedDocument:
    filename = Path(path).name
    warnings: list[str] = []
    raw_text = ""
    try:
        doc = fitz.open(path)
        pages = []
        for page in doc:
            pages.append(page.get_text())
        raw_text = "\n".join(pages)
        doc.close()
    except Exception as exc:  # noqa: BLE001 - intentionally broad, must never crash the batch
        warnings.append(f"PDF parse failure: {exc}")

    if not raw_text.strip():
        warnings.append("No extractable text found (possibly a scanned/image-only PDF).")

    sections = _split_into_sections(raw_text) if raw_text.strip() else []
    return ParsedDocument(filename=filename, sections=sections, warnings=warnings)


def parse_pptx(path: str | Path) -> ParsedDocument:
    filename = Path(path).name
    warnings: list[str] = []
    sections: list[ParsedSection] = []
    try:
        prs = Presentation(str(path))
        for i, slide in enumerate(prs.slides, start=1):
            title = None
            texts = []
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                t = shape.text_frame.text.strip()
                if not t:
                    continue
                if title is None and shape == slide.shapes.title:
                    title = t
                else:
                    texts.append(t)
            notes = ""
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
            body = "\n".join(texts)
            if notes:
                body += f"\n[speaker notes] {notes}"
            sections.append(ParsedSection(title or f"slide {i}", body))
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"PPTX parse failure: {exc}")

    if not sections:
        warnings.append("No extractable slide text found.")

    return ParsedDocument(filename=filename, sections=[s for s in sections if s.text], warnings=warnings)


def parse_proposal(path: str | Path) -> ParsedDocument:
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path)
    if suffix in (".pptx", ".ppt"):
        return parse_pptx(path)
    if suffix == ".txt":
        # convenience path for synthetic test-corpus generation, not part
        # of the spec's required formats but harmless to support
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        return ParsedDocument(filename=Path(path).name, sections=_split_into_sections(text))
    return ParsedDocument(
        filename=Path(path).name,
        sections=[],
        warnings=[f"Unsupported file type: {suffix}"],
    )
