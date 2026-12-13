# Binding validation on seed 10 (Amendment 4, A4.6)

Code `pilot-v1.3` (commit d2a6260), Kaggle Tesla T4, 2026-12-13, about 20 minutes.
Source: `validation_seed10_outputs.zip` (SHA-256 8bb63fd19299b831cc2e394282fe4c703950f0309f5bf79ba75e640d6ba4cffe);
files copied unchanged; model checkpoints and per-flow attack arrays are not committed.
An earlier Kaggle version of the same notebook was cancelled while still queued, before it started, and produced
no output; this is the only run that executed.

| Gate | Status | Key numbers |
|---|---|---|
| G0 | PASS | all assertions held; 0 projection fallbacks; AT bug check passed |
| G1, G5 | not evaluated | seed-0 values (PASS) stand |
| G2 | **PASS** | (i) A2 ≤ A1c + 0.5 pp at every ε ≤ 0.5 (ε 0.5: A2 37.13 %, A1c 40.34 %); (ii) A2×2 vs A2 at ε 0.5: 1.55 pp (< 2); (iii) A2 at ε 2.0: 0.47 % (< 10) |
| G3 | PASS | H = 66.35 pp; AT-0.5 above clean by 66.05 pp and above noise-0.5 by 42.55 pp (g* = 20) |
| G4 | PASS | (a) gap 0.00 pp at ε 0.2 and 0.05 pp at ε 0.5 (room ≥ 99.75); (b) A2 at ε 2.0 on AT-0.5 = 9.02 % (< 10) → primary robustness metric **R₁₂ on E** |
| G6 | GATE-FAIL | 17.10 T4-hours estimated; A3.4 cuts: drop AT-1.0, 30-feature sensitivity, temporal check; MLP to 3 seeds → 13.45 h (fits) |

Blocking gates checked on seed 10 (G0, G2) are PASS and the seed-0 G1 is PASS, so the main study may start (A4.6).
Its scope follows mechanically from these gates (`study/main_config.json`): 390 jobs.
Note for readers: G4(b) passed narrowly (9.02 % against a 10 % limit), and G2(ii) at 1.55 pp is close to its 2 pp limit.
