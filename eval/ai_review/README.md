# Preliminary AI review

Codex assigned these labels from the project corpus. They are provisional.
The reviewers' Excel files remain independent. Complete the course's manual
annotation before comparing labels with this folder.

* `time50.json` keys are NEWIDs for the original sample, seed 2026. Each
  occurrence has a surface form and ISO value or inclusive interval. NONE
  means no identifiable calendar expression. Body and title are counted
  once when Reuters supplies a fallback headline. Durations without clear
  bounds are excluded. Relative weekdays use the event context. Quarter
  estimates, April-March fiscal years for India, and imprecise endpoints
  such as mid-year are assumptions to review.
* `qrels.json` uses query number then NEWID. Codex examined headlines,
  dates and datelines for all 495 pairs and selected body passages for
  ambiguous results. Full relevance (2) requires all specified components.
  A substantive partial match earns 1. Unrelated uses of a keyword earn 0.
  On text-free queries one matching constraint earns 1 and both earn 2.
  Several ranked examples were known beforehand, so this was not blinded.
* `results.json` reports scores for the original runs. Each query lists
  P@10, AP over the returned 20 and nDCG@10, in that order. The mean of
  the AP column is MAP. Grades 1 and 2 are relevant for binary metrics.
  Use the per-query results alongside the means. A perfect nDCG can
  occur with only partially relevant results.

From the repository root, run these commands after preparing the data.

```powershell
& .\.venv\Scripts\python.exe src/ai_review.py
& .\.venv\Scripts\python.exe src/deliver.py --ai-review
```

These commands recalculate the AI results and the review PDF. The review
slides are a snapshot. The standard evaluation commands in the main README
read student worksheets and generate separate outputs.
