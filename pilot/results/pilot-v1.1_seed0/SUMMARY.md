# Pilot result, seed 0, 1D-CNN (code pilot-v1.1, commit 2a2a1bb)

Run on Kaggle (Tesla T4, torch 2.11.0+cu130, Python 3.13.16), 2026-12-08, 1375 s in total.
Source: `pilot_seed0_outputs.zip` (SHA-256 2dc685ab1beb87d7e40f551da742026cb81b5eac786e3eb3623af89e25abbb0d).
Files here are copied from that zip unchanged; model checkpoints and per-flow attack arrays are not committed.
Kaggle unpacked the dataset zip on upload, so the zip's container checksum was not checked; all five CSV
checksums matched (see `log.txt`).

## Gate statuses (as computed by the frozen code; nothing re-interpreted)

| Gate | Status | Key numbers |
|---|---|---|
| G0 | PASS | all integrity, leakage and projection assertions held; 0 projection fallbacks; AT bug check passed for AT-0.2 and AT-0.5 |
| G1 | PASS | in-distribution 0.99952 (Zaro 0.9996); held-out DoS 0.0254, DDoS 1.000, PortScan 0.0602, BruteForce 0.0471 (largest difference 4.71 pp, limit 5) |
| G2 | **GATE-FAIL** (blocking) | (i) fails at ε 0.5: A2 31.72 vs A1c 30.42 (+1.31 pp > 0.5); (ii) 0.13 pp < 2: pass; (iii) 0.50 % < 10: pass |
| G3 | PASS | H = 73.95 pp; AT-0.5 gain over clean 73.5 pp, over noise-0.5 36.8 pp (g* = 20) |
| G4 | GATE-FAIL | (a) PASS at ε 0.2 and 0.5 (gap 0.0); (b) A2 at ε 2.0 on AT-0.5 = 17.14 % (limit < 10) → primary robustness metric R₁₂₃ on S (pre-specified) |
| G5 | PASS | AT-0.5 known-family drop 0.08 pp; test FPR 0.975–1.08 % for all variants |
| G6 | PASS | 13.98 estimated T4-hours for the full plan (budget 15), assuming MLP cost ≤ 1D-CNN |

Blocking gates are not all PASS, so the main run does not start. Next step under v1.0 s10.3: diagnose and
strengthen the attack through an amendment (protocol: `pilot/DIAGNOSTIC_G2.md`). These pilot results stay on record.
