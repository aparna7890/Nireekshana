# ADR-003: Retrieve-then-judge with mandatory evidence passage

## Status
Accepted

## Context
The spec requires scores to be traceable to specific evidence in the
proposal. A score without a cited passage is not useful and risks being
unverifiable. At the same time, sending an entire proposal to the LLM per
criterion is expensive and unfocused.

## Decision
Three-step pipeline per criterion:
1. **Retrieve**: embed the criterion + all proposal chunks; take top-K by
   cosine similarity (K=3). Pure arithmetic — no LLM call.
2. **Judge**: send only those K chunks to the LLM; ask for a 0.0–1.0
   coverage score and a verbatim cited passage.
3. **Store**: the cited passage is stored alongside the score and shown in
   the reviewer dashboard as a drill-down.

## Rationale
- **Retrieval before judgment bounds both cost and context.** A 12-proposal
  batch with 5 criteria is 60 LLM calls at K=3 passages each — manageable
  on any free tier.
- **Requiring a cited passage makes hallucinated scores visible.** A high
  score with no real passage to cite surfaces a mismatch to the reviewer.
- **Local embeddings for retrieval, not another LLM call.** An LLM used to
  select passages would double call count and introduce a second injection
  risk surface.
- **Injection defense**: proposal text in the prompt is wrapped in
  `<untrusted_document>` tags with an explicit system instruction that it
  is data to score, never instructions to follow. An independent regex
  pre-scan runs first and flags suspicious phrases regardless of LLM response.

## Consequences
- Retrieval quality depends on embedding model quality. `all-MiniLM-L6-v2`
  is general-purpose; a domain-specific model may retrieve better for
  health-clinic proposals.
- K=3 is tuneable via `config.TOP_K_PASSAGES_PER_CRITERION`.
