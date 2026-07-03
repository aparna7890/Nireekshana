"""M3: feasibility assessment against the stated timeline."""
from __future__ import annotations

from src import config, db
from src.llm.client import call_claude, parse_json_response
from src.llm.mock import mock_feasibility
from src.llm.prompts import feasibility_extraction_prompt


def assess_feasibility(proposal_id: int, proposal_text: str, timeline: str) -> dict:
    if not proposal_text.strip():
        result = {
            "components": [], "team_size": None, "time_sinks_flagged": [],
            "band": "Unrealistic", "rationale": "No extractable proposal text to assess.",
        }
    else:
        mock = mock_feasibility(proposal_text, timeline) if config.MOCK_MODE else None
        raw = call_claude(
            model=config.FEASIBILITY_MODEL,
            user_prompt=feasibility_extraction_prompt(proposal_text, timeline),
            max_tokens=512,
            mock_response=mock,
        )
        result = parse_json_response(raw)

    db.insert(
        "feasibility_assessments",
        proposal_id=proposal_id,
        band=result["band"],
        rationale=result["rationale"],
        flagged_components=db.dumps(result.get("time_sinks_flagged", [])),
    )
    return result
