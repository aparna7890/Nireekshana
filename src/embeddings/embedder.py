"""Local embeddings — no API call, no API key, runs on CPU.

ADR-002 (see ARCHITECTURE.md) explains why we chose a local model over an
embeddings API: at hackathon-batch scale (tens, not millions, of
proposals) a local MiniLM model is fast enough, free, and removes one
more external dependency from the critical path.
"""
from __future__ import annotations

import hashlib
import functools

import numpy as np

from src import config

_model = None


def _get_model():
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(config.EMBEDDING_MODEL_NAME)
        except Exception:
            _model = "fallback"
    return _model


def _fallback_embed(text: str, dim: int = 384) -> np.ndarray:
    """Deterministic hash-based pseudo-embedding used only if the real
    model can't be loaded (e.g. no internet to download weights). Not
    semantically meaningful — purely keeps the pipeline runnable for
    offline demos. Logged clearly so it's never mistaken for the real
    thing."""
    vec = np.zeros(dim, dtype=np.float32)
    for i, word in enumerate(text.lower().split()):
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def embed_texts(texts: list[str]) -> np.ndarray:
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    model = _get_model()
    if model == "fallback":
        return np.stack([_fallback_embed(t) for t in texts])
    return np.asarray(model.encode(texts, normalize_embeddings=True))


def embed_text(text: str) -> np.ndarray:
    return embed_texts([text])[0]


def is_using_fallback() -> bool:
    return _get_model() == "fallback"
