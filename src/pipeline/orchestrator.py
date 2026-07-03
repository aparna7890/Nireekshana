"""Orchestrates the full pipeline for a batch: ingest -> criteria ->
relevance -> feasibility -> originality -> triage card."""
from __future__ import annotations

from src import db
from src.pipeline.criteria import approve_criteria, decompose_criteria
from src.pipeline.feasibility import assess_feasibility
from src.pipeline.ingest import ingest_batch
from src.pipeline.originality import check_batch_originality
from src.pipeline.relevance import score_proposal_relevance
from src.pipeline.triage import assemble_triage_card


def run_full_pipeline(
    filepaths: list[str],
    problem_statement: str,
    timeline: str,
    corpus_texts: list[str] | None = None,
) -> list[dict]:
    ps_id = db.insert(
        "problem_statements", text=problem_statement, timeline=timeline, created_at=db.now()
    )
    criterion_ids = decompose_criteria(ps_id, problem_statement, timeline)
    approve_criteria(criterion_ids)  # auto-approve for the automated batch run; UI exposes edit-before-approve too
    criteria = db.fetch_all("SELECT id, text, weight FROM criteria WHERE problem_statement_id = ?", (ps_id,))

    proposal_ids = ingest_batch(filepaths)

    check_batch_originality(proposal_ids, corpus_texts)

    cards = []
    for pid in proposal_ids:
        proposal = db.fetch_one("SELECT raw_text FROM proposals WHERE id = ?", (pid,))
        text = proposal["raw_text"]

        relevance = score_proposal_relevance(pid, criteria)
        feasibility = assess_feasibility(pid, text, timeline)
        flags = db.fetch_all("SELECT * FROM originality_flags WHERE proposal_id = ?", (pid,))

        card = assemble_triage_card(
            proposal_id=pid,
            proposal_text=text,
            relevance_overall=relevance["overall"],
            feasibility_band=feasibility["band"],
            originality_flagged=bool(flags),
        )
        cards.append(card)

    return cards
