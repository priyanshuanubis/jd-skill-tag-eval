# Job Description Skill-Tagging Evaluation

Audit of model-generated skill tags across 50 job descriptions against a 54-skill canonical taxonomy.

## Repository Structure
- `Data/job-descriptions-tagged.csv` — 50 job descriptions with raw `model_tags`.
- `Data/skill-list.csv` — 54 canonical skills allowed for tagging.
- `src/evaluate_tags.py` — Deterministic evaluation pipeline and Fix #1 simulation.
- `tests/test_evaluate_tags.py` — Unit tests verifying parsing edge cases and count reconciliation.
- `outputs/labeled-job-descriptions.csv` — Per-JD labels (`right_tags`, `wrong_tags`, `missing_skills`, reasons, and counts).
- `outputs/labeled-job-descriptions.xlsx` — Multi-sheet spreadsheet version (Summary, Labeled JDs, Error Breakdown).
- `outputs/summary-metrics.csv` & `outputs/error-breakdown.csv` — Aggregate metrics and error subtypes.
- `REPORT.md` / `REPORT.pdf` — Concise one-page evaluation write-up.

## Reproduce Results
```bash
python src/evaluate_tags.py
python -m unittest discover -s tests -v
```
