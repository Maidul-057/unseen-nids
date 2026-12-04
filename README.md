# Adversarial training and unseen attack-family detection in NIDS

Undergraduate thesis project, Department of CSE, SUST.

**Question:** At a fixed 1% false-positive rate, does adversarial training change how well a flow-based intrusion detector catches attack families it never saw in training?

## Contents

| File | Purpose |
| --- | --- |
| `ANALYSIS_PLAN.md` | The frozen analysis plan (v1.0, 2026-12-05). Written before any model of this study was trained. |
| `AMENDMENTS.md` | Every change made after the freeze: dated, with a reason. |
| `LITERATURE_CHECK.md` | Pre-publication literature matrix and novelty assessment (supports Amendment 2). |
| `FEATURE_CONTROL_AUDIT.md` | Audit of how far an attacker can really move each of the 42 perturbable features (supports Amendment 2). |
| `feature_order.json` | The frozen, ordered list of the 82 model features and the 42 perturbable ones (Zaro's selection; see FEATURE_CONTROL_AUDIT.md for how far each is really attacker-controlled). Names only, no data. |

The frozen version is identified by the Git tag `plan-v1.0-frozen`.

## Data

This repository does **not** contain any dataset. The study uses the improved CIC-IDS2017 release (Engelen et al., 2021; Liu et al., 2022), which must be obtained from its distributors. The exact file checksums are in `ANALYSIS_PLAN.md`, Section 3.1.

## Built on

The pipeline builds on the MIT-licensed code of Zaro (2026), *Adversarial Robustness Is Not Zero-Day Generalization* (arXiv:2611.00713).
