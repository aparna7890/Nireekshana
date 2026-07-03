"""One-off script to verify a real LLM call works end-to-end.
Run with: python scripts/test_real_llm.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import db, config

print("MOCK_MODE:", config.MOCK_MODE)
print("LLM_PROVIDER:", config.LLM_PROVIDER)

db.reset_db()

from src.pipeline.ingest import ingest_proposal
from src.pipeline.criteria import decompose_criteria, approve_criteria
from src.pipeline.relevance import score_proposal_relevance

problem = open("data/test_corpus/problem_statement.txt").read()
ps_id = db.insert("problem_statements", text=problem, timeline="48 hours", created_at=db.now())
cids = decompose_criteria(ps_id, problem, "48 hours")
approve_criteria(cids)
criteria = db.fetch_all(
    "SELECT id, text, weight FROM criteria WHERE problem_statement_id = ?", (ps_id,)
)

print()
print("=== REAL LLM criteria ===")
for c in criteria:
    print(" -", c["text"])

pid = ingest_proposal("data/test_corpus/strong_01_clear_architecture.pdf")
result = score_proposal_relevance(pid, criteria)

print()
print("=== REAL LLM relevance scoring ===")
print("Overall:", result["overall"])
for pc in result["per_criterion"]:
    print(f" - {pc['criterion_text'][:60]}")
    print(f"   score: {pc['score']} | rationale: {pc['rationale'][:150]}")