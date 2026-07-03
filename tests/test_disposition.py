"""Tests for _recommend_disposition in src/pipeline/triage.py.

The disposition rule is deterministic arithmetic — no LLM, no DB — so
these tests are pure unit tests that run in microseconds.

Important ordering: advance fires BEFORE the originality check, so
_recommend_disposition(0.8, "Realistic", True) == "advance_to_human_review"
(not "borderline"). Originality only pushes to borderline for proposals
below the advance threshold.
"""
import pytest
from src.pipeline.triage import _recommend_disposition


# ---- advance cases ---------------------------------------------------

def test_advance_requires_high_relevance_and_realistic():
    assert _recommend_disposition(0.7, "Realistic", False) == "advance_to_human_review"


def test_advance_requires_high_relevance_and_ambitious():
    assert _recommend_disposition(0.8, "Ambitious", False) == "advance_to_human_review"


def test_advance_fires_at_exactly_07():
    assert _recommend_disposition(0.7, "Realistic", False) == "advance_to_human_review"


def test_advance_does_not_fire_below_07():
    assert _recommend_disposition(0.69, "Realistic", False) != "advance_to_human_review"


def test_advance_does_not_fire_with_unrealistic():
    """High relevance + Unrealistic → NOT advance. Scope matters."""
    result = _recommend_disposition(0.9, "Unrealistic", False)
    assert result != "advance_to_human_review"


def test_advance_fires_before_originality_check():
    """advance fires first — originality flag does not block a high-quality proposal."""
    assert _recommend_disposition(0.8, "Realistic", True) == "advance_to_human_review"


# ---- likely_reject cases --------------------------------------------

def test_likely_reject_unrealistic_and_low_relevance():
    assert _recommend_disposition(0.2, "Unrealistic", False) == "likely_reject"


def test_likely_reject_at_exactly_04_unrealistic():
    """boundary: relevance < 0.4 with Unrealistic → likely_reject"""
    assert _recommend_disposition(0.39, "Unrealistic", False) == "likely_reject"


def test_likely_reject_very_low_relevance_any_band():
    assert _recommend_disposition(0.2, "Realistic", False) == "likely_reject"


def test_likely_reject_at_exactly_03():
    """relevance < 0.3 → likely_reject regardless of feasibility"""
    assert _recommend_disposition(0.29, "Ambitious", False) == "likely_reject"


# ---- borderline cases -----------------------------------------------

def test_borderline_unrealistic_mid_relevance():
    """Unrealistic alone at mid relevance is NOT enough for likely_reject."""
    assert _recommend_disposition(0.5, "Unrealistic", False) == "borderline"


def test_borderline_originality_flag_mid_relevance():
    """Originality flag alone at mid relevance → borderline, never auto-reject."""
    assert _recommend_disposition(0.5, "Realistic", True) == "borderline"


def test_borderline_mid_relevance_realistic():
    assert _recommend_disposition(0.5, "Realistic", False) == "borderline"
