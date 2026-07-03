"""M2: decompose the organizer's problem statement into acceptance criteria."""
from __future__ import annotations

from src import config, db
from src.llm.client import call_claude, parse_json_response
from src.llm.mock import mock_criteria
from src.llm.prompts import criteria_decomposition_prompt


def decompose_criteria(problem_statement_id: int, problem_statement: str, timeline: str) -> list[int]:
    mock = mock_criteria(problem_statement) if config.MOCK_MODE else None
    raw = call_claude(
        model=config.CRITERIA_MODEL,
        user_prompt=criteria_decomposition_prompt(problem_statement, timeline),
        max_tokens=1024,
        mock_response=mock,
    )
    parsed = parse_json_response(raw)

    criterion_ids = []
    for c in parsed["criteria"]:
        cid = db.insert(
            "criteria",
            problem_statement_id=problem_statement_id,
            text=c["text"],
            weight=c.get("weight", 1.0),
            approved=0,  # organizer must approve/edit before scoring per spec 4.2
        )
        criterion_ids.append(cid)
    return criterion_ids


def approve_criteria(criterion_ids: list[int]):
    with db.connect() as conn:
        conn.executemany(
            "UPDATE criteria SET approved = 1 WHERE id = ?",
            [(cid,) for cid in criterion_ids],
        )
