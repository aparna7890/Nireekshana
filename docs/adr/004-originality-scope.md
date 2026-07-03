# ADR-004: Embedding-based originality with explicitly bounded scope

## Status
Accepted

## Context
The spec requires an originality signal but warns against overclaiming.
A near-duplicate flag must be honest about what it checked.

## Decision
- Originality is cosine similarity between proposals' mean embedding
  vectors — pure arithmetic, no LLM call, no web search.
- Two scopes: within-batch (every proposal vs. every other) and an
  optional known-corpus (organizer-supplied text file of past projects).
- A flag fires when similarity ≥ `ORIGINALITY_NEAR_DUPLICATE_THRESHOLD`
  (0.86 by default). The UI always labels this as "within-batch /
  known-corpus check only — not a web-scale plagiarism guarantee."

## Rationale
- **No LLM call for originality — deliberate.** An LLM judging "is this
  similar?" needs both documents in context (expensive, context-limited)
  and produces a subjective judgment. Cosine similarity produces a
  deterministic number the reviewer can reason about.
- **Bounded scope is more honest than false coverage.** "Checked against
  this batch and this corpus" is more truthful than "passed originality
  check" where the check only scraped GitHub for one hour.
- **0.86 threshold chosen conservatively.** Proposals on the same topic
  share vocabulary (0.7–0.85 similarity even if independently written).
  0.86+ indicates a very close match worth a human look.

## Consequences
- Cannot detect similarity to material outside the configured corpus or
  the current batch. This is the most important disclosed limitation.
- Mean embedding vectors lose section-level specificity. Two proposals
  that share only an abstract (not implementation) may flag as similar —
  reviewers should read both proposals, not just the score.
