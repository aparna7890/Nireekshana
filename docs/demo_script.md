# Demo Script (M6)

Target runtime: 5–8 minutes.

**Before recording:**
```bash
streamlit run src/app.py
```
Have a problem statement ready (paste from `data/test_corpus/problem_statement.txt`)
and proposals from `data/test_corpus/` available to upload.

---

## 1. The pitch (30 s)
*"Hackathon organizers get dozens of proposals in a few hours. We built a
decision-support tool — not a decision-maker. It scores, explains, and flags;
a human always makes the final call. The system never silently rejects anything."*

---

## 2. Upload and run (1 min)
- Paste the problem statement into the text area.
- Upload 8–10 proposals from `data/test_corpus/`.
- Optionally upload `data/test_corpus/known_corpus.txt` for the originality check.
- Click **Run triage**. While the spinner runs:
  *"Each proposal is parsed, embedded locally (no API cost), then scored
  against each criterion by the LLM, feasibility-banded, and checked
  for similarity against the rest of the batch."*

---

## 3. Walk a strong card (1.5 min)
Open a proposal that scored well. Point out:
- **Relevance score + evidence passage.** *"This number comes from the LLM
  judging how well specific passages cover each criterion. The passage it
  cited is shown verbatim — click 'Show evidence passage'."*
- **Feasibility band.** *"Realistic / Ambitious / Unrealistic — a categorical
  band, not a fake-precise percentage."*
- **Disposition suggestion.** *"This is deterministic arithmetic over the two
  scores you already see — not a fourth AI call. If relevance ≥ 0.7 and
  feasibility is Realistic or Ambitious, the system suggests advance."*

---

## 4. Walk a weak/infeasible card (1 min)
Open one that scored low. Show:
- Low relevance with rationale explaining why.
- Unrealistic feasibility band with the flagged component (e.g. "from scratch").
- *"When the heuristic and LLM disagree we don't pick a winner — we show
  both signals and let the reviewer decide."*

---

## 5. The override (1 min)
Change a disposition on any card. Show it takes effect immediately.
Open the **Override audit log** expander — show the just-logged row.
*"Frictionless for the reviewer, but never silent."*

---

## 6. Fairness highlights (1.5 min)

**Injection resistance.** *"Every piece of proposal text is wrapped in an
`<untrusted_document>` block with an explicit instruction that it's data to
score, not commands to follow. An independent scan also runs before the LLM
sees the text — any suspicious phrases surface as a flag on the card."*

**Non-native English.** *"The prompt explicitly tells the model: judge
substance, not phrasing. A detailed technical plan in imperfect English should
outscore a polished deck that says nothing specific."*

**No false precision.** *"Feasibility is a band. Originality is a similarity
number with an explicit caveat that it's not a plagiarism check. We don't
invent decimal-place confidence we don't have."*

---

## 7. Malformed file (30 s)
*"If a file couldn't be parsed, the card appears with a warning — the batch
didn't crash, and the reviewer knows to follow up with the submitter."*

---

## 8. Close (30 s)
*"Every score is backed by a quoted passage or a deterministic rule the reviewer
can verify in seconds. The system's job is to make the obvious cases fast and
the borderline cases visible — not to make the decision for anyone."*

---

## Recording checklist
- [ ] `streamlit run src/app.py` running before you hit record
- [ ] MOCK_MODE=true in .env (or real API key if demoing live scoring)
- [ ] Problem statement + proposals ready to upload
- [ ] Export/share the recording where the team can access it
