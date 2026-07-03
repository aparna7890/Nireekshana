"""Reviewer dashboard. Run with: streamlit run src/app.py

This is intentionally a single Streamlit app per ADR-004 — no separate
API server needed at this scale (single organizer, local tool, no
multi-tenancy; see spec Section 3 non-goals).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# streamlit adds this file's own directory (src/) to sys.path, not the
# project root, so "from src import ..." fails unless we add the parent
# directory ourselves first.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src import config, db
from src.pipeline.orchestrator import run_full_pipeline
from src.pipeline.triage import override_disposition

st.set_page_config(page_title="Hackathon Intake & Triage", layout="wide")
db.init_db()

DISPOSITIONS = ["advance_to_human_review", "borderline", "likely_reject"]
DISPOSITION_LABELS = {
    "advance_to_human_review": "✅ Advance to human review",
    "borderline": "🟡 Borderline",
    "likely_reject": "🔴 Likely reject",
}

st.title("Hackathon Intake & Triage Engine")
st.caption(
    "Decision support, not a gatekeeper. Every disposition below is a suggestion — "
    "you make the call, and every override is logged."
)

if config.MOCK_MODE:
    st.info(
        "Running in **MOCK_MODE** — scores come from local heuristics, not the live "
        "Claude API. Set `MOCK_MODE=false` and an `ANTHROPIC_API_KEY` in `.env` for real scoring.",
        icon="🧪",
    )

_count = db.fetch_one("SELECT COUNT(*) AS n FROM proposals")
proposal_count = _count["n"] if _count else 0

with st.sidebar:
    st.subheader("Database")
    st.write(f"**{proposal_count}** proposals stored across all runs so far.")
    st.caption(
        "Every 'Run triage' adds new proposals on top of whatever is already "
        "here — it does not replace the previous batch. Clear first if you "
        "want a clean run."
    )
    confirm_clear = st.checkbox("I understand this deletes all stored data")
    if st.button("🗑️ Clear all data", disabled=not confirm_clear, type="secondary"):
        db.reset_db()
        st.success("Database cleared.")
        st.rerun()

tab_run, tab_dashboard = st.tabs(["Run a new batch", "Reviewer dashboard"])

with tab_run:
    st.subheader("1. Problem statement & criteria")
    problem_statement = st.text_area(
        "Problem statement and evaluation criteria",
        height=150,
        placeholder="Paste the hackathon track's problem statement here...",
    )
    timeline = st.selectbox("Build timeline", ["48 hours", "1 week", "2 weeks", "1 month"])

    st.subheader("2. Proposal batch")
    uploaded = st.file_uploader(
        "Upload proposals (PDF or PPTX)", type=["pdf", "pptx"], accept_multiple_files=True
    )

    st.subheader("3. Known-corpus for originality (optional)")
    corpus_files = st.file_uploader(
        "Past-hackathon project descriptions (.txt), optional", type=["txt"], accept_multiple_files=True
    )

    if st.button("Run triage", type="primary", disabled=not (problem_statement and uploaded)):
        with tempfile.TemporaryDirectory() as tmpdir:
            filepaths = []
            for f in uploaded:
                p = Path(tmpdir) / f.name
                p.write_bytes(f.read())
                filepaths.append(str(p))

            corpus_texts = [f.read().decode("utf-8", errors="ignore") for f in corpus_files] if corpus_files else None

            with st.spinner(f"Triaging {len(filepaths)} proposals..."):
                cards = run_full_pipeline(filepaths, problem_statement, timeline, corpus_texts)

            st.success(f"Triaged {len(cards)} proposals. Switch to the Reviewer dashboard tab to review.")

with tab_dashboard:
    rows = db.fetch_all(
        """
        SELECT tc.*, p.filename
        FROM triage_cards tc JOIN proposals p ON p.id = tc.proposal_id
        ORDER BY tc.overall_relevance DESC
        """
    )
    if not rows:
        st.write("No triaged proposals yet — run a batch in the first tab.")
    else:
        df = pd.DataFrame(rows)

        col1, col2 = st.columns(2)
        with col1:
            disposition_filter = st.multiselect(
                "Filter by disposition", DISPOSITIONS, default=DISPOSITIONS
            )
        with col2:
            sort_by = st.selectbox("Sort by", ["overall_relevance", "feasibility_band", "filename"])

        filtered = df[df["disposition"].isin(disposition_filter)].sort_values(
            sort_by, ascending=(sort_by != "overall_relevance")
        )

        st.write(f"**{len(filtered)} of {len(df)} proposals shown**")

        for _, row in filtered.iterrows():
            badge = DISPOSITION_LABELS.get(row["disposition"], row["disposition"])
            flags = []
            if row["injection_detected"]:
                flags.append("⚠️ injection attempt detected in source")
            if row["originality_flagged"]:
                flags.append("🔁 similarity flag")

            with st.expander(
                f"{badge}  —  {row['filename']}  —  relevance {row['overall_relevance']:.2f}  —  "
                f"feasibility: {row['feasibility_band']}" + ("  " + " ".join(flags) if flags else "")
            ):
                st.write("**Summary:**", row["summary"])

                st.write("**Relevance — per criterion evidence**")
                crit_rows = db.fetch_all(
                    """
                    SELECT rs.score, rs.rationale, rs.evidence_passage, c.text AS criterion_text
                    FROM relevance_scores rs JOIN criteria c ON c.id = rs.criterion_id
                    WHERE rs.proposal_id = ?
                    """,
                    (row["proposal_id"],),
                )
                for cr in crit_rows:
                    st.markdown(f"- **{cr['criterion_text']}** — score `{cr['score']:.2f}`")
                    st.caption(cr["rationale"])
                    if cr["evidence_passage"]:
                        with st.popover("Show evidence passage"):
                            st.text(cr["evidence_passage"][:1000])

                feas = db.fetch_one(
                    "SELECT * FROM feasibility_assessments WHERE proposal_id = ?", (row["proposal_id"],)
                )
                if feas:
                    st.write("**Feasibility:**", feas["band"])
                    st.caption(feas["rationale"])

                if row["originality_flagged"]:
                    st.warning(
                        "Originality signal: flagged for similarity to another proposal in this "
                        "batch or the known corpus. This is a within-batch / known-corpus check "
                        "only — not a web-scale plagiarism guarantee.",
                        icon="🔁",
                    )

                if row["injection_detected"]:
                    st.error(
                        f"Potential prompt-injection text detected in this document's content: "
                        f"{db.loads(row['injection_note'])}. The model was instructed to ignore "
                        f"it and score on substance only — verify the score above accordingly.",
                        icon="⚠️",
                    )

                st.write("**Override disposition**")
                new_disp = st.selectbox(
                    "Reviewer decision",
                    DISPOSITIONS,
                    index=DISPOSITIONS.index(row["disposition"]),
                    key=f"override_{row['proposal_id']}",
                )
                note = st.text_input("Reviewer note (optional)", key=f"note_{row['proposal_id']}")
                if st.button("Save override", key=f"save_{row['proposal_id']}"):
                    override_disposition(row["proposal_id"], new_disp, note)
                    st.success("Override saved and logged.")
                    st.rerun()

        st.divider()
        st.download_button(
            "Export reviewed set (CSV)",
            data=filtered.to_csv(index=False),
            file_name="triage_export.csv",
            mime="text/csv",
        )

        with st.expander("Override audit log"):
            log_rows = db.fetch_all(
                """
                SELECT ol.*, p.filename FROM override_log ol
                JOIN proposals p ON p.id = ol.proposal_id ORDER BY ol.timestamp DESC
                """
            )
            if log_rows:
                st.dataframe(pd.DataFrame(log_rows))
            else:
                st.write("No overrides logged yet.")
