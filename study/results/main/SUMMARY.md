# Main-study results (plan v1.0 + Amendments 1–4; code main-v1.0)

Two Kaggle sessions (Tesla T4), 2026-12-13/14 and 2026-12-15; 390 of 390 jobs, no ERROR, 0 projection fallbacks.
Sources: session 1 `main_outputs.zip` (SHA-256 5724fbda98cc54ecb3f04b0ce8eb1bf9316c06c0254b708650b3992815c085bc, 320 jobs);
session 2 `main_outputs.zip` (SHA-256 1736575cabdfe3a39fcb2aff887a8974eeac3691f94032457171c5a7f1cf216d, all 390 jobs).
The 320 session-1 job files and 50 attack files are byte-identical in the final output. Model checkpoints are not committed.

`analysis/` is the frozen analysis as run on Kaggle at the end of session 2. The same script was also run once on the
session-1 output (all 150 primary jobs complete) and once more on the final output elsewhere; all three agree to within
floating-point rounding (largest difference 4e-10 pp), from different numpy/scipy versions.

**Primary (confirmatory), 1D-CNN, ε = 0.5, seeds 0–9:** U = 29.64 % (clean), 30.03 % (noise), 36.01 % (AT).
C1 = +6.37 pp [2.80, 9.94], Holm p = 0.0089; C2 = +5.98 pp [0.99, 10.98], Holm p = 0.0479; C3 = +0.38 pp, equivalent within ±5 pp.
**Decision (v1.0 §9): AT changes held-out detection beyond augmentation.**

Secondary and descriptive: the gain is in DoS (C1 +31.2 pp; other families ≈ 0); ε = 0.2 unclear; MLP (3 seeds)
C1 = −9.05 pp [−34.8, 16.7]; random-forest reference U = 76.0 %. See `analysis/RESULTS.md` and `analysis/analysis.json`.
`figure1_heldout_detection.png`: Figure 1 of the manuscript (drawn from `analysis/U_table.csv`).
