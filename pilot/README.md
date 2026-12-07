# Pilot (seed 0, 1D-CNN)

Implements section 10 of `ANALYSIS_PLAN.md` (v1.0) as changed by `AMENDMENTS.md` (Amendments 1-3).
It is the pilot only; the full experiment is not run from here.

| File | What it is |
|---|---|
| `pilot_lib.py` | Frozen constants, integrity checks, the Amendment 1 projection, training of the five variants, attacks A1-faithful / A1-compliant / A2 / A3, metrics, gate formulas G0-G6 |
| `pilot_run.py` | The stages, each resumable from files on Google Drive |
| `pilot_seed0.ipynb` | Colab notebook that runs the stages in order (built by `make_notebook.py`) |
| `tests/smoke_synthetic.py` | Software test on **synthetic** data only: every code path, assertion and resume. Its numbers mean nothing |
| `../third_party/zaro/` | Zaro (2026) `experiment.py` and results file, MIT licence, pinned by SHA-256 |

## Run in Colab

1. Put the verified zip at `MyDrive/at-unseen-nids/data/CICIDS2017_improved.zip`.
2. Open `pilot_seed0.ipynb` in Colab (File > Open notebook > GitHub, or upload it).
3. Runtime > Change runtime type > T4 GPU.
4. Runtime > Run all. Allow Drive access when asked.
5. If Colab disconnects, Run all again: finished stages load from `MyDrive/at-unseen-nids/pilot/seed0/`.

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
