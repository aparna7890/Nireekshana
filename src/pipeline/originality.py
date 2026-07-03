"""M3: bounded originality signal — within-batch near-duplicate detection
plus optional comparison against a small organizer-supplied corpus.

Deliberately NOT an LLM call: this is a similarity computation over
embeddings already produced during ingestion. No web-scale crawling, and
the UI must label this clearly as a bounded signal (see spec 4.4 — this
function only produces the numbers; app.py is responsible for the honest
framing in the UI).
"""
from __future__ import annotations

import numpy as np

from src import config, db
from src.embeddings.embedder import embed_texts
from src.embeddings.similarity import cosine_sim_matrix


def _proposal_mean_vector(proposal_id: int) -> np.ndarray | None:
    rows = db.fetch_all("SELECT embedding FROM chunks WHERE proposal_id = ?", (proposal_id,))
    if not rows:
        return None
    vecs = np.stack([np.frombuffer(r["embedding"], dtype="float32") for r in rows])
    return vecs.mean(axis=0)


def check_batch_originality(proposal_ids: list[int], corpus_texts: list[str] | None = None) -> dict:
    """Compares every proposal in the current batch against every other,
    and optionally against a small known-corpus of past projects."""
    vectors = {pid: _proposal_mean_vector(pid) for pid in proposal_ids}
    valid_ids = [pid for pid, v in vectors.items() if v is not None]
    if len(valid_ids) < 2 and not corpus_texts:
        return {}

    flags_by_proposal: dict[int, list[dict]] = {pid: [] for pid in proposal_ids}

    if len(valid_ids) >= 2:
        mat = np.stack([vectors[pid] for pid in valid_ids])
        sims = cosine_sim_matrix(mat, mat)
        for i, pid_a in enumerate(valid_ids):
            for j, pid_b in enumerate(valid_ids):
                if i >= j:
                    continue
                sim = float(sims[i, j])
                if sim >= config.ORIGINALITY_NEAR_DUPLICATE_THRESHOLD:
                    for pid, other in ((pid_a, pid_b), (pid_b, pid_a)):
                        flags_by_proposal[pid].append({"type": "batch", "compared_to": other, "similarity": sim})
                        db.insert(
                            "originality_flags", proposal_id=pid, compared_to_proposal_id=other,
                            compared_to_corpus_item=None, similarity=sim,
                        )

    if corpus_texts:
        corpus_vectors = embed_texts(corpus_texts)
        prop_mat = np.stack([vectors[pid] for pid in valid_ids]) if valid_ids else np.zeros((0, 384))
        if prop_mat.size:
            sims = cosine_sim_matrix(prop_mat, corpus_vectors)
            for i, pid in enumerate(valid_ids):
                for j, corpus_text in enumerate(corpus_texts):
                    sim = float(sims[i, j])
                    if sim >= config.ORIGINALITY_NEAR_DUPLICATE_THRESHOLD:
                        label = corpus_text[:60]
                        flags_by_proposal[pid].append({"type": "corpus", "compared_to": label, "similarity": sim})
                        db.insert(
                            "originality_flags", proposal_id=pid, compared_to_proposal_id=None,
                            compared_to_corpus_item=label, similarity=sim,
                        )

    return flags_by_proposal
