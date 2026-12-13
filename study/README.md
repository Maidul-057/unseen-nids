# Main study

Implements the main study of `ANALYSIS_PLAN.md` v1.0 + Amendments 1–4. Nothing here may run before the binding
seed-10 validation (Amendment 4, A4.6) has G0 and G2 PASS; the code refuses otherwise.

| File | What it is |
|---|---|
| `main_lib.py` | Job list (scope follows mechanically from the seed-10 gates), one job = train one model on one fold, freeze its threshold, score what it may score, run every attack on all-known models; resumable, job by job |
| `analysis.py` | The frozen statistics: U, C1–C3, paired t-tests, Holm, 95% intervals, TOST ±5 pp, the v1.0 §9 decision table, robustness (corrected and original A2), gap, secondary analyses |
| `main_config.json` | The frozen scope, written from the seed-10 result before the main run (absent until then) |
| `make_main_notebook.py` → `main_study_kaggle.ipynb` | Kaggle notebook; each session runs ≤ 10.5 h, the next session takes the previous output as input |
| `tests/test_statistics.py` | Checks the statistics against scipy and hand-computed examples |
| `tests/smoke_main.py` | Runs the runner and the analysis end to end on synthetic data (numbers meaningless) |

Order: seed-10 validation → `main_config.json` written and checked against it → tag `main-v1.0` → main sessions →
`analysis.py` once.
