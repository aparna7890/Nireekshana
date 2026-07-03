# Architecture

## Overview

A single-process Python monolith: Streamlit serves both the UI and
orchestration, SQLite is the only datastore, and every LLM call goes
through one function. See ADR-001 for why a monolith over microservices.

```
Organizer upload (problem statement + proposals)
        │
        ▼
  Parse & chunk ──────────────────────────────────────────────────────
  (PDF/PPTX → section-aware text → 1200-char retrieval chunks)       │
        │                                                             │
        ▼                                                             │
  Embed chunks                                                        │
  (local MiniLM, no API, no cost)                                    │
        │                                                             │
        ├──────────────────┬──────────────────┐                      │
        ▼                  ▼                  ▼                      │
  Relevance          Feasibility         Originality                 │
  scoring            check               check                       │
  (LLM — one call    (LLM — one call     (cosine sim only,           │
  per criterion)     per proposal)       no LLM call)                │
        │                  │                  │                      │
        └──────────────────┴──────────────────┘                      │
                           │                                          │
                           ▼                                          │
                    Triage card                                       │
        (relevance + feasibility + originality +                     │
         AI summary + disposition suggestion)                         │
                           │                                          │
                           ▼                                          │
                  Reviewer dashboard ◄───────────────────────────────┘
        (sort, filter, override, export — human always decides)
```

## Module boundaries

```
src/
  config.py        — reads .env; every module imports from here, not os.getenv directly
  db.py            — SQLite schema (9 tables) + generic insert/fetch helpers
  app.py           — Streamlit: rendering only, no business logic except UI wiring
  ingestion/
    parser.py      — PDF/PPTX → ParsedDocument; never raises, always returns
    chunker.py     — ParsedDocument → list[Chunk] sized for retrieval
  embeddings/
    embedder.py    — local sentence-transformers model
    similarity.py  — cosine similarity math (numpy); no external deps
  llm/
    client.py      — single chokepoint: injection-safe wrapping, retry logic, MOCK_MODE gate
    prompts.py     — prompt templates; all proposal content wrapped via wrap_untrusted()
    mock.py        — offline heuristic stand-ins; Week 1 bugs and their fixes live here
  pipeline/
    criteria.py    — decompose problem statement into acceptance criteria
    ingest.py      — parse + chunk + embed + store one proposal
    relevance.py   — retrieve top-K chunks per criterion, LLM judges coverage
    feasibility.py — LLM bands proposal Realistic/Ambitious/Unrealistic
    originality.py — pairwise cosine similarity, no LLM
    triage.py      — assemble card + disposition rule + override logging
    orchestrator.py — runs full batch end-to-end
```

## Key decisions (ADRs)

| ADR | Decision |
|-----|----------|
| [ADR-001](docs/adr/001-monolith-and-stack.md) | Single-process monolith + Streamlit + SQLite |
| [ADR-002](docs/adr/002-parsing-approach.md) | Regex heading detection, forgiving parser contract |
| [ADR-003](docs/adr/003-relevance-scoring.md) | Retrieve-then-judge with evidence verification |
| [ADR-004](docs/adr/004-originality-scope.md) | Embeddings-only originality, bounded claim |

## Data model (SQLite, 9 tables)

`problem_statements` → `criteria` → `relevance_scores`
`proposals` → `chunks` → `relevance_scores`, `feasibility_assessments`,
                          `originality_flags`, `triage_cards` → `override_log`

The `UNIQUE` constraint on `triage_cards.proposal_id` enforces one-card-per-proposal
at the database level, not just in application logic.

## Fairness and adversarial handling

See `docs/fairness_report.md`. In brief:
- Every LLM prompt wraps proposal text in `<untrusted_document>` tags with
  an explicit system instruction that the block is data to evaluate, not
  commands to follow (`src/llm/client.py::wrap_untrusted`)
- An independent regex pre-scan (`scan_for_injection`) flags suspicious
  phrases before any LLM sees them; flags surface to the reviewer
- Relevance prompts explicitly instruct: judge substance, not writing
  polish or non-native English phrasing
- Feasibility prompt (M5 fix): any named time-sink **must** produce
  "Unrealistic" regardless of how organized the surrounding plan sounds —
  this was a real LLM failure found in Week 1 and fixed in M5
- Originality is bounded: within-batch + optional known-corpus only.
  Never claimed as a web-scale plagiarism check
- Disposition is a *suggestion*, never a final action. Nothing is silently
  hidden, deleted, or removed from the reviewer's queue
