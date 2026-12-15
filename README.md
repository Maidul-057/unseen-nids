# Adversarial training and unseen attack-family detection in NIDS

Undergraduate thesis project, Department of CSE, SUST.

**Question:** At a fixed 1% false-positive rate, does adversarial training change how well a flow-based intrusion detector catches attack families it never saw in training?

## Contents

| File | Purpose |
| --- | --- |
| `ANALYSIS_PLAN.md` | The frozen analysis plan (v1.0, 2026-12-05). Written before any model of this study was trained. |
| `AMENDMENTS.md` | Every change made after the freeze: dated, with a reason. |
| `AUTHORSHIP.md` | Intended authors, what each has actually contributed, review status and AI-assistance disclosure. |
| `LITERATURE_CHECK.md` | Pre-publication literature matrix and novelty assessment (supports Amendment 2). |
| `FEATURE_CONTROL_AUDIT.md` | Audit of how far an attacker can really move each feature in the Zaro-defined 42-feature modifiable subset (supports Amendment 2). |
| `pilot/` | Pilot code, pilot results (seed 0) and the G2 diagnostic; see `pilot/README.md`. |
| `third_party/zaro/` | Zaro (2026) code and published results, MIT licence, pinned by SHA-256. |
| `feature_order.json` | The frozen, ordered list of the 82 model features and the Zaro-defined 42-feature modifiable subset (a name-based selection, not a claim of attacker control; see FEATURE_CONTROL_AUDIT.md). Names only, no data. |

The frozen version is identified by the Git tag `plan-v1.0-frozen`. Amendments 1–3 were approved on 2026-12-07; the approved plan in force is tagged `plan-v1.0-approved` (see the approval record in `AMENDMENTS.md`).

**Status (2026-12-15):** the pilot ended with **G2 GATE-FAIL** (recorded permanently); **Amendment 4** was approved on 2026-12-13; the binding seed-10 validation passed its blocking gates; the **main study is complete** (390 jobs, code `main-v1.0`). Pre-registered decision: *AT changes held-out detection beyond augmentation* (1D-CNN, ε = 0.5), with the gain confined to DoS and absent in the MLP — see `study/results/main/SUMMARY.md`.

## Data

This repository does **not** contain any dataset. The study uses the improved CIC-IDS2017 release (Engelen et al., 2021; Liu et al., 2022), which must be obtained from its distributors. The exact file checksums are in `ANALYSIS_PLAN.md`, Section 3.1.

## Built on

The pipeline builds on the MIT-licensed code of Zaro (2026), *Adversarial Robustness Is Not Zero-Day Generalization* (arXiv:2611.00713).

## Licence

The text in this repository is licensed under the Creative Commons Attribution 4.0 International licence (CC BY 4.0); see `LICENSE`. The dataset is not included and remains under its providers' terms.
