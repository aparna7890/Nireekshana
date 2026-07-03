# ADR-002: Forgiving parser with regex-based heading detection

## Status
Accepted

## Context
Proposal files come from unknown submitters in unknown quality. A malformed
PDF or an all-image PPTX must not crash the batch — organizers uploading
hundreds of files cannot babysit each one.

## Decision
- `parse_proposal()` never raises. Every error path produces a
  `ParsedDocument` with an empty sections list and a logged warning.
- A regex (`HEADING_PATTERN`) scans each line for common section-header
  keywords and splits text into `ParsedSection` objects. If nothing
  matches, the whole document becomes one `[body]` section.

## Rationale
- **Wrapping library exceptions and returning a documented empty result**
  is the simplest way to satisfy "never crash the batch" without rewriting
  PyMuPDF or python-pptx.
- **The heading list is deliberately conservative.** False positives
  (a line that starts with "overview" but isn't a heading) produce a
  slightly over-split document — less harmful than a false negative that
  folds a real section into the wrong chunk.
- **LLM-based structure detection was evaluated and rejected.** It requires
  a full document pass before chunking, doubles token cost, and fails in
  exactly the cases where structure is most ambiguous.

## Consequences
- Proposals with unusual section-title conventions may land as one big
  `[body]` chunk. Disclosed — it's still retrievable, not lost.
- `has_technical_section` on `ParsedDocument` is a cheap downstream
  signal for proposals with zero technical structure.
