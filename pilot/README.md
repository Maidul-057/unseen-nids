# Pilot (seed 0, 1D-CNN)

Implements section 10 of `ANALYSIS_PLAN.md` (v1.0) as changed by `AMENDMENTS.md` (Amendments 1-3, approved).
**Amendment 4 (redefines A2 after the pilot G2 GATE-FAIL) is PROPOSED, NOT APPROVED**; the code for it is present
but must not be run for any gate or study result before approval.
It is the pilot only; the full experiment is not run from here.

| File | What it is |
|---|---|
| `pilot_lib.py` | Frozen constants, integrity checks, the Amendment 1 projection, training of the five variants, attacks A1-faithful / A1-compliant / A2 / A3, metrics, gate formulas G0-G6 |
| `pilot_run.py` | The stages, each resumable from files on Google Drive |
| `pilot_seed0.ipynb` | Colab notebook that runs the stages in order (built by `make_notebook.py`) |
| `pilot_seed0_kaggle.ipynb` | The same stages on Kaggle (T4); the dataset is read from a private Kaggle dataset |
| `results/pilot-v1.1_seed0/` | The pilot run's outputs (gates, logs, tables, figures; no checkpoints) and `SUMMARY.md` |
| `DIAGNOSTIC_G2.md`, `diagnostic_g2.py`, `diagnostic_g2_kaggle.ipynb` | Protocol (fixed before running) and code for diagnosing the G2 GATE-FAIL; descriptive only |
| `results/diagnostic_g2/` | Output of the G2 diagnostic, unchanged |
| `validation_seed10_kaggle.ipynb` | **Binding** Amendment-4 check of G2, G3, G4 and G6 on the independent validation seed 10 (run once, only after approval) |
| `pilot_recheck_A4_kaggle.ipynb` | **Non-binding** seed-0 implementation check of the Amendment-4 code (decides nothing) |
| `results/g6_recalculation_A4.json` | G6 recalculated from measured costs of both A2 definitions (Amendment 4, A4.8) |
| `tests/smoke_synthetic.py` | Software test on **synthetic** data only: every code path, assertion and resume. Its numbers mean nothing |
| `../third_party/zaro/` | Zaro (2026) `experiment.py` and results file, MIT licence, pinned by SHA-256 |

## Run in Colab

1. Put the verified zip at `MyDrive/at-unseen-nids/data/CICIDS2017_improved.zip`.
2. Open `pilot_seed0.ipynb` in Colab (File > Open notebook > GitHub, or upload it).
3. Runtime > Change runtime type > T4 GPU.
4. Runtime > Run all. Allow Drive access when asked.
5. If Colab disconnects, Run all again: finished stages load from `MyDrive/at-unseen-nids/pilot/seed0/`.

## Run on Kaggle

1. Upload the zip as a private Kaggle dataset (Kaggle may unpack it; both cases work).
2. Import `pilot_seed0_kaggle.ipynb`; Add Input → the dataset; Accelerator **GPU T4 x2**; Internet **On**.
3. Save Version → Save & Run All. Download `pilot_seed0_outputs.zip` from the Output tab.

If Kaggle unpacked the zip, the zip's own checksum cannot be checked; the five CSV files, which are the data
actually loaded, are still verified against the frozen SHA-256 values, and `log.txt` states which route was used.

## Statuses

* **PASS / GATE-FAIL / UNINFORMATIVE**: gate outcomes, defined in the plan and the amendments.
* **ERROR**: a checksum, count, hash, leakage, projection or AT bug-check assertion failed, or the code crashed.
  The record goes to `errors/`; the run is invalid and nothing is interpreted.

## Implementation notes (not changes to the plan)

* Data, split and model code are Zaro's own functions, imported from the pinned file; the seed-0 sampling sequence of his `main()` is replicated and the split indices are saved.
* Integrality and triplet order are enforced only where the original flow `x0` already satisfies them, so `x0` is always feasible (as planned before the pilot).
* Scores are logits; the 1% validation-FPR threshold is `numpy.quantile(benign validation logits, 0.99)`, saved and hashed before any test score. A Zaro-style sigmoid detection rate for the clean model is stored as a diagnostic for G1 only.
* AT bug check (Amendment 1): the mean adversarial loss of the last epoch must be below that of the first epoch; otherwise ERROR.
* Separate seeded generators: batch order (seed), perturbed-row selection (seed+5000, identical for noise and AT), noise signs / AT random start (seed+6000), attack restarts (seed+900), A3 order (seed+901), subset S (seed+777).
* G6 extrapolation assumes MLP cost ≤ 1D-CNN cost and counts the random forest as CPU time.
