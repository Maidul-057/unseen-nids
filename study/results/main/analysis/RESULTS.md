# Main-study results (frozen analysis)

Plan: v1.0 + Amendments 1-4 (approved 2026-12-13; tag plan-v1.0-amend-4-approved). Primary budget ε_p = 0.5. Primary robustness metric: R12_E (seed-10 G4 PASS).

## Primary analysis (confirmatory): 1D-CNN, seeds 0-9, U in pp

Seeds used: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9] (complete: True). Arm means: clean 29.64, noise 30.03, AT 36.01

| Contrast | Mean (pp) | 95% CI | p | p (Holm) | 90% CI | Equivalent ±5 pp |
|---|---|---|---|---|---|---|
| C1 (AT - clean) | 6.37 | [2.80, 9.94] | 0.0030 | 0.0089 | [3.47, 9.26] | False |
| C2 (AT - noise) | 5.98 | [0.99, 10.98] | 0.0240 | 0.0479 | [1.94, 10.03] | False |
| C3 (noise - clean) | 0.38 | [-4.13, 4.90] | 0.8522 | 0.8522 | [-3.28, 4.04] | True |

**Decision (v1.0 §9 table): AT changes held-out detection beyond augmentation**

## Secondary analyses (intervals only, no confirmatory claim)

**cnn_other_eps** (seeds [0, 1, 2, 3, 4]):
- C1 (AT - clean): 1.65 pp, 95% CI [-5.22, 8.52]
- C2 (AT - noise): 3.12 pp, 95% CI [-4.05, 10.28]
- C3 (noise - clean): -1.47 pp, 95% CI [-2.76, -0.18]

**mlp_eps_p** (seeds [0, 1, 2]):
- C1 (AT - clean): -9.05 pp, 95% CI [-34.78, 16.68]
- C2 (AT - noise): -8.56 pp, 95% CI [-32.03, 14.92]
- C3 (noise - clean): -0.50 pp, 95% CI [-7.72, 6.72]

**mlp_other_eps** (seeds [0, 1, 2]):
- C1 (AT - clean): -5.84 pp, 95% CI [-23.14, 11.47]
- C2 (AT - noise): -6.13 pp, 95% CI [-20.20, 7.94]
- C3 (noise - clean): 0.29 pp, 95% CI [-4.54, 5.12]

Gap(ε) = R(ε) − U, 1D-CNN (mean, 95% CI):

- clean|eps0.2: 68.09 [65.01, 71.17] (n=10)
- clean|eps0.5: -2.58 [-9.60, 4.45] (n=10)
- noise-0.5|eps0.2: 69.24 [65.39, 73.10] (n=10)
- noise-0.5|eps0.5: 35.63 [29.06, 42.20] (n=10)
- AT-0.5|eps0.2: 63.73 [61.45, 66.01] (n=10)
- AT-0.5|eps0.5: 63.58 [61.30, 65.87] (n=10)
