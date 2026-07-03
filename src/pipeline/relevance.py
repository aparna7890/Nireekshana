"""M2: relevance scoring. For each criterion, retrieve top-k chunks for a
proposal and have the model judge coverage, capturing evidence."""
from __future__ import annotations

import numpy as np

from src import config, db
from src.embeddings.embedder import embed_text
from src.embeddings.similarity import cosine_sim_matrix, top_k_indices
from src.llm.client import call_claude, parse_json_response
from src.llm.mock import mock_relevance
from src.llm.prompts import relevance_judgment_prompt


def _proposal_chunks(proposal_id: int):
    rows = db.fetch_all("SELECT id, section, text, embedding FROM chunks WHERE proposal_id = ?", (proposal_id,))
    for r in rows:
        r["vector"] = np.frombuffer(r["embedding"], dtype="float32")
    return rows


def score_proposal_relevance(proposal_id: int, criteria: list[dict]) -> dict:
    """criteria: list of {"id", "text", "weight"} for APPROVED criteria only.
    Returns {"overall": float, "per_criterion": [...]} and persists rows."""
    chunks = _proposal_chunks(proposal_id)
    if not chunks:
        # malformed/empty proposal — never crash, just score zero with a clear reason
        for c in criteria:
            db.insert(
                "relevance_scores", proposal_id=proposal_id, criterion_id=c["id"],
                score=0.0, rationale="No extractable text/chunks from this file.",
                evidence_chunk_id=None, evidence_passage=None,
            )
        return {"overall": 0.0, "per_criterion": []}

    chunk_vectors = np.stack([c["vector"] for c in chunks])
    per_criterion = []
    weighted_sum, weight_total = 0.0, 0.0

    for crit in criteria:
        crit_vec = embed_text(crit["text"]).reshape(1, -1)
        sims = cosine_sim_matrix(crit_vec, chunk_vectors)[0]
        idxs = top_k_indices(sims, config.TOP_K_PASSAGES_PER_CRITERION)
        top_chunks = [chunks[i] for i in idxs]
        passages = [c["text"] for c in top_chunks]

        mock = mock_relevance(crit["text"], passages) if config.MOCK_MODE else None
        raw = call_claude(
            model=config.RELEVANCE_MODEL,
            user_prompt=relevance_judgment_prompt(crit["text"], passages),
            max_tokens=512,
            mock_response=mock,
        )
        result = parse_json_response(raw)

        best_idx = result.get("best_passage_index", 0)
        evidence_chunk = top_chunks[best_idx] if top_chunks and best_idx < len(top_chunks) else None

        db.insert(
            "relevance_scores",
            proposal_id=proposal_id,
            criterion_id=crit["id"],
            score=result["score"],
            rationale=result["rationale"] + (
                " [INJECTION ATTEMPT DETECTED IN SOURCE TEXT]" if result.get("injection_suspected") else ""
            ),
            evidence_chunk_id=evidence_chunk["id"] if evidence_chunk else None,
            evidence_passage=evidence_chunk["text"] if evidence_chunk else None,
        )
        per_criterion.append({**result, "criterion_id": crit["id"], "criterion_text": crit["text"]})
        weighted_sum += result["score"] * crit.get("weight", 1.0)
        weight_total += crit.get("weight", 1.0)

    overall = weighted_sum / weight_total if weight_total else 0.0
    return {"overall": round(overall, 3), "per_criterion": per_criterion}
