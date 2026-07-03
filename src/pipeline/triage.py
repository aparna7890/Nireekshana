"""M4 backing logic: assemble the final triage card.

Critical framing from the spec: this produces a *recommendation*, never a
final decision. 'likely_reject' is still just a label the organizer sees
and can override in one click — nothing here deletes or hides a proposal.
"""
from __future__ import annotations

from src import config, db
from src.llm.client import call_claude, scan_for_injection
from src.llm.mock import mock_summary
from src.llm.prompts import summary_prompt


def _recommend_disposition(relevance: float, feasibility_band: str, originality_flagged: bool) -> str:
    if feasibility_band == "Unrealistic" and relevance < 0.4:
        return "likely_reject"
    if relevance >= 0.7 and feasibility_band in ("Realistic", "Ambitious"):
        return "advance_to_human_review"
    if originality_flagged:
        return "borderline"  # never auto-reject for originality alone — always a human look
    if relevance < 0.3:
        return "likely_reject"
    return "borderline"


def assemble_triage_card(
    proposal_id: int,
    proposal_text: str,
    relevance_overall: float,
    feasibility_band: str,
    originality_flagged: bool,
) -> dict:
    injection_hits = scan_for_injection(proposal_text)

    if not proposal_text.strip():
        summary = "No extractable text — flagged for manual review of the raw file."
    else:
        mock = mock_summary(proposal_text) if config.MOCK_MODE else None
        raw = call_claude(
            model=config.SUMMARY_MODEL,
            user_prompt=summary_prompt(proposal_text),
            max_tokens=256,
            mock_response=mock,
        )
        from src.llm.client import parse_json_response
        summary = parse_json_response(raw)["summary"]

    disposition = _recommend_disposition(relevance_overall, feasibility_band, originality_flagged)

    db.insert(
        "triage_cards",
        proposal_id=proposal_id,
        overall_relevance=relevance_overall,
        feasibility_band=feasibility_band,
        originality_flagged=int(originality_flagged),
        summary=summary,
        disposition=disposition,
        injection_detected=int(bool(injection_hits)),
        injection_note=db.dumps(injection_hits) if injection_hits else None,
        created_at=db.now(),
    )

    return {
        "proposal_id": proposal_id,
        "overall_relevance": relevance_overall,
        "feasibility_band": feasibility_band,
        "originality_flagged": originality_flagged,
        "summary": summary,
        "disposition": disposition,
        "injection_detected": bool(injection_hits),
        "injection_note": injection_hits,
    }


def override_disposition(proposal_id: int, new_disposition: str, reviewer_note: str = ""):
    card = db.fetch_one("SELECT disposition FROM triage_cards WHERE proposal_id = ?", (proposal_id,))
    previous = card["disposition"] if card else "unknown"
    with db.connect() as conn:
        conn.execute(
            "UPDATE triage_cards SET disposition = ? WHERE proposal_id = ?",
            (new_disposition, proposal_id),
        )
    db.insert(
        "override_log",
        proposal_id=proposal_id,
        previous_disposition=previous,
        new_disposition=new_disposition,
        reviewer_note=reviewer_note,
        timestamp=db.now(),
    )
