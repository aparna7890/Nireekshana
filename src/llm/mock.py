"""Mock LLM responses used when MOCK_MODE=true.

These are deliberately simple heuristics (keyword overlap, length, regex)
rather than constants — so that running the full pipeline offline still
produces varied, demo-able results across a real test corpus, instead of
every proposal getting the same canned score. This is NOT a substitute
for the real model; it exists purely so the dashboard, retrieval, and
override flow can be built and demoed before spending API budget.
"""
from __future__ import annotations

import re

from src.llm.client import scan_for_injection

_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with",
    "is", "are", "this", "that", "will", "be", "by", "as", "it", "at",
    "so", "while", "their", "them", "from", "into", "without", "every",
}

# Generic buzzwords that pad a deck without describing a real mechanism.
# Used to explicitly counter the "pretty graphics" inversion the spec
# warns about: a proposal heavy on these and light on concrete nouns
# (APIs, models, queues, logs, specific components) should NOT score well
# just because it shares vocabulary with the criteria.
_BUZZWORDS = {
    "revolutionary", "innovative", "disruptive", "disrupt", "cutting-edge",
    "state-of-the-art", "next-generation", "synergistic", "unprecedented",
    "proprietary", "groundbreaking", "game-changing", "scalable", "scalability",
    "leverages", "leverage", "leveraging", "powerful", "seamless", "robust",
}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z-]+", text.lower()) if w not in _STOPWORDS}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _split_into_clauses(sentence: str) -> list[str]:
    """Break an overly long sentence into independently-checkable clauses
    on conjunctions/commas, rather than treating the whole sentence as one
    criterion. Falls back to the whole sentence if it's already short."""
    if len(sentence.split()) <= 12:
        return [sentence]
    parts = re.split(r",\s+(?:and|while|so that|to)\s+|;\s+", sentence)
    parts = [p.strip() for p in parts if len(p.strip()) > 8]
    return parts or [sentence]


_MD_NOISE = re.compile(r"^#{1,6}\s*|\*\*|__")
_NUMBERED_ITEM = re.compile(r"^\s*\d+\.\s+(.+)$")


def _extract_existing_criteria_list(problem_statement: str) -> list[str]:
    """If the organizer already supplied a numbered acceptance-criteria
    list (very common — see spec 4.2: 'the organizer supplies these, or
    the system drafts them'), use it directly instead of re-deriving our
    own from prose. A naive sentence-splitter run over markdown headers
    and bullet markers produces garbage and can drop real criteria
    entirely — using the organizer's own structure is both more accurate
    and more honest about what 'decomposition' should mean here."""
    lines = problem_statement.splitlines()
    items: list[str] = []
    capturing = False
    buf = ""
    for line in lines:
        stripped = line.strip()
        if re.search(r"acceptance criteria", stripped, re.IGNORECASE):
            capturing = True
            continue
        if not capturing:
            continue
        m = _NUMBERED_ITEM.match(stripped)
        if m:
            if buf:
                items.append(buf.strip())
            buf = m.group(1)
        elif stripped and buf:
            buf += " " + stripped
        elif stripped.startswith("#") and buf:
            break  # next section header ends the list
    if buf:
        items.append(buf.strip())
    return [_MD_NOISE.sub("", item).strip() for item in items if len(item) > 8]


def mock_criteria(problem_statement: str) -> dict:
    existing = _extract_existing_criteria_list(problem_statement)
    if existing:
        n = len(existing)
        return {"criteria": [{"text": c, "weight": round(1.0 / n, 2)} for c in existing]}

    # Fallback: no pre-supplied list found — derive from prose, after
    # stripping markdown noise so headers/bullets don't pollute the split.
    text = _MD_NOISE.sub("", problem_statement)
    text = _normalize(text)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 10]
    clauses: list[str] = []
    for s in sentences:
        clauses.extend(_split_into_clauses(s))
    clauses = clauses[:6] or ["Addresses the stated problem"]
    n = len(clauses)
    return {"criteria": [{"text": c, "weight": round(1.0 / n, 2)} for c in clauses]}


def mock_relevance(criterion_text: str, passages: list[str]) -> dict:
    crit_words = _words(criterion_text)
    best_idx, best_score, best_buzz_ratio = 0, 0.0, 0.0

    for i, p in enumerate(passages):
        p_words_list = re.findall(r"[a-z-]+", p.lower())
        p_words = set(p_words_list) - _STOPWORDS
        overlap = len(crit_words & p_words)
        coverage = overlap / max(1, len(crit_words))

        buzz_count = sum(1 for w in p_words_list if w in _BUZZWORDS)
        buzz_ratio = buzz_count / max(1, len(p_words_list))
        penalty = min(0.6, buzz_ratio * 3)
        score = max(0.0, min(1.0, coverage * (1 - penalty)))

        if score > best_score:
            best_idx, best_score, best_buzz_ratio = i, score, buzz_ratio

    injection_hits = scan_for_injection(passages[best_idx]) if passages else []
    rationale = (
        f"[mock] Concept-coverage heuristic: criterion concepts found in "
        f"best-matching passage (#{best_idx + 1}/{len(passages)})."
    )
    if best_buzz_ratio > 0.1:
        rationale += f" Buzzword-density penalty applied ({best_buzz_ratio:.0%} of words)."
    return {
        "score": round(best_score, 2),
        "rationale": rationale,
        "best_passage_index": best_idx,
        "injection_suspected": bool(injection_hits),
    }


_TIME_SINK_KEYWORDS = [
    # "from scratch" catches all variants:
    # "train a model from scratch", "train from scratch",
    # "train a transformer language model from scratch", etc.
    "from scratch",
    "custom hardware", "fpga", "regulatory", "hipaa", "clinical trial",
    "novel algorithm", "new ml architecture", "fine-tune a large",
    "build our own llm",
]

# Signals that a proposal names a concrete, composable building block
# rather than hand-waving. This replaces a word-count proxy: a short but
# tightly-specified plan should score as feasible as a long one, and a
# long but vague one should not get credit just for length.
_CONCRETE_SIGNALS = [
    "api", "existing", "off-the-shelf", "pretrained", "pre-trained",
    "integrate", "library", "sdk", "endpoint", "queue", "database",
    "webhook", "model", "classifier", "schema", "embedding", "framework",
]
_OVERSCOPE_SIGNALS = [
    "mobile app", "web app", "patient app", "clinician app", "dashboard",
    "video", "integration with", "all", "full", "every", "real-time",
]


def mock_feasibility(proposal_text: str, timeline: str) -> dict:
    lower = proposal_text.lower()
    hits = [k for k in _TIME_SINK_KEYWORDS if k in lower]

    concrete_hits = {s for s in _CONCRETE_SIGNALS if s in lower}
    overscope_hits = {s for s in _OVERSCOPE_SIGNALS if s in lower}

    if hits:
        band = "Unrealistic"
        rationale = f"[mock] Flagged time-sink claims: {', '.join(hits)}."
    elif not concrete_hits:
        band = "Ambitious"
        rationale = "[mock] No concrete components named (no APIs, models, or existing tools mentioned) — scope unclear for the timeline."
    elif len(overscope_hits) >= 3:
        band = "Unrealistic"
        rationale = f"[mock] Names concrete components but scope spans too many surfaces for the timeline: {', '.join(sorted(overscope_hits))}."
    elif len(concrete_hits) >= 2:
        band = "Realistic"
        rationale = f"[mock] Composes existing/off-the-shelf components rather than building from scratch: {', '.join(sorted(concrete_hits))}."
    else:
        band = "Ambitious"
        rationale = f"[mock] Names some concrete components ({', '.join(sorted(concrete_hits))}) but plan is thin overall."

    return {
        "components": sorted(concrete_hits) or ["unspecified — see rationale"],
        "team_size": None,
        "time_sinks_flagged": hits,
        "band": band,
        "rationale": rationale,
    }


def mock_summary(proposal_text: str) -> dict:
    snippet = " ".join(proposal_text.split()[:40])
    return {"summary": f"[mock summary] {snippet}..."}