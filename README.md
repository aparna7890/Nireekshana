# Hackathon Intake & Triage Engine

A decision-support tool for hackathon organizers. Upload a problem
statement + a batch of proposals (PDF/PPTX), get back a triage card per
proposal: relevance score, feasibility band, originality flag, AI
summary, and a recommended disposition — every score traceable to
specific evidence in the proposal.

**Core principle: decision support, never an automatic gatekeeper.**
The system never silently rejects a proposal. It ranks and explains;
a human always presses the button, and every override is logged.

Built for: Team B, addressing "High-Volume Proposal Screening" +
"Technical Feasibility Checking" as one combined intake pipeline.

---

## Status: Week 2 complete

| Milestone | Requirement | Status |
|---|---|---|
| M0 — Setup | Repo, environment, test proposals | ✅ Done |
| M1 — Ingestion | PDF/PPTX parsing, embedding index, never crashes | ✅ Done |
| M2 — Relevance scoring | Criteria decomposition + retrieval + LLM judgment + evidence | ✅ Done |
| Week-1 checkpoint | Upload a batch, get scores with evidence, on a UI | ✅ Done |
| M3 — Feasibility & originality | Feasibility band + originality check | ✅ Done |
| M4 — Triage card & dashboard | Full card, dispositions, overrides, export | ✅ Done |
| M5 — Fairness, testing, ADRs | 42-test suite, fairness report, 4 ADRs, ARCHITECTURE.md | ✅ Done |
| M6 — Demo | Demo script ready (see `docs/demo_script.md`) | ✅ Done |

---

## Quick start

```bash
python -m venv venv
venv\Scripts\Activate.ps1        # Windows PowerShell
# source venv/bin/activate       # macOS/Linux

pip install -r requirements.txt
cp .env.example .env
# Fill in .env — see fields below
python scripts/generate_test_corpus.py
streamlit run src/app.py
```

### `.env` — required fields

```dotenv
MOCK_MODE=true                   # set false to use a real LLM

LLM_PROVIDER=openai_compatible   # or "anthropic"

ANTHROPIC_API_KEY=               # only if LLM_PROVIDER=anthropic

OPENAI_COMPATIBLE_API_KEY=       # e.g. Groq key (console.groq.com — free, no card)
OPENAI_COMPATIBLE_BASE_URL=https://api.groq.com/openai/v1

RELEVANCE_MODEL=llama-3.3-70b-versatile
FEASIBILITY_MODEL=llama-3.3-70b-versatile
CRITERIA_MODEL=llama-3.3-70b-versatile
SUMMARY_MODEL=llama-3.1-8b-instant

DB_PATH=data/db/triage.sqlite3
```

**Never commit `.env`** — `.gitignore` excludes it; double-check with
`git log --all --oneline -- .env` before pushing.

---

## Run tests

```bash
pytest
```

42 tests across 4 files, all offline (no API key needed — `MOCK_MODE`
is forced on in `tests/conftest.py`).

---

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full pipeline diagram and
module map, [docs/adr/](docs/adr/) for the reasoning behind each major
decision, and [docs/fairness_report.md](docs/fairness_report.md) for
fairness/adversarial handling and disclosed limitations.

---

## Repo structure

```
src/
  config.py               — reads .env; all settings in one place
  db.py                   — SQLite schema (9 tables) + helpers
  app.py                  — Streamlit dashboard (rendering + overrides)
  ingestion/
    parser.py             — PDF/PPTX → ParsedDocument; never raises
    chunker.py            — sections → retrieval-sized chunks
  embeddings/
    embedder.py           — local MiniLM (sentence-transformers)
    similarity.py         — cosine similarity math
  llm/
    client.py             — single LLM chokepoint: injection-safe wrapping, retry
    prompts.py            — all prompt templates; wrap_untrusted() called everywhere
    mock.py               — offline heuristics for MOCK_MODE
  pipeline/
    criteria.py           — decompose problem statement into criteria
    ingest.py             — parse + chunk + embed + store one proposal
    relevance.py          — retrieve top-K chunks → LLM judgment + evidence
    feasibility.py        — LLM bands: Realistic / Ambitious / Unrealistic
    originality.py        — pairwise cosine similarity, no LLM call
    triage.py             — assemble card + disposition rule + override logging
    orchestrator.py       — run full batch end-to-end
tests/
  conftest.py             — isolated SQLite DB per test (autouse fixture)
  test_disposition.py     — 13 tests: disposition arithmetic rules
  test_mock.py            — 17 tests: mock heuristics + injection scanner
  test_fairness.py        — 12 tests: injection defense, non-native English, time-sink fix
docs/
  adr/
    001-monolith-and-stack.md
    002-parsing-approach.md
    003-relevance-scoring.md
    004-originality-scope.md
  fairness_report.md
  demo_script.md
ARCHITECTURE.md
```

---

## Bugs found and fixed (honest record)

The full Week 1 list is in the git history. M5 additions:

- **Feasibility leniency on named time-sinks** (fixed M5): LLM correctly
  flagged "train a transformer language model from scratch" but still rated
  the proposal "Ambitious" because the plan sounded organized. Fixed with
  an explicit CRITICAL RULE in the feasibility prompt: any named time-sink
  caps the band at Unrealistic regardless of plan quality.

- **`"from scratch"` substring bug in mock** (fixed M5): `_TIME_SINK_KEYWORDS`
  had `"train from scratch"` and `"train a model from scratch"` — neither is
  a Python substring of `"train a transformer language model from scratch"`.
  Fixed to `"from scratch"`, which matches all variants.
