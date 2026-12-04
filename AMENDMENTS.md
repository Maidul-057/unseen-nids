# Amendments to the frozen analysis plan

Rules (see `ANALYSIS_PLAN.md`, Section 14):

- Each entry gives the date, what changed, why, whether any result had already been seen, and which conclusions it affects.
- A frozen threshold is never changed because a result was disappointing.
- If a methodological flaw is found, it is documented here first. Both the original and the corrected analyses are then reported.
- The frozen v1.0 text (`ANALYSIS_PLAN.md`, tag `plan-v1.0-frozen`) is never edited. Amendments override it only where they say so explicitly.

---

## Amendment 1 — pre-pilot (2026-12-05)

**Status:** proposed and awaiting the authors' approval. It will be tagged `plan-v1.0-amend-1` once approved.

**Results seen before writing it: none from this study.** No model of this study has been trained. Before writing this amendment we saw only:
- (a) Zaro's published per-seed results;
- (b) data-only diagnostics on the cleaned dataset, namely counts, the feature order, and the effect of the projection on **random-sign** perturbations of 14,642 test attack flows from a seed-0-style split. No model was involved.

Every change below is motivated by design reasoning or by these data diagnostics, never by a detection result.

**Origin:** a review by the authors (points 1–6) plus our own check of each point.

### A1.1 — Gate G3 and how RQ1 is interpreted

**Problem.** v1.0, Section 10.3, says that if G3 still fails after the alternative budget, "the main question cannot be answered". That is wrong. RQ1 asks whether the **AT training procedure** changes held-out-family detection. This is an intervention effect, and it can be measured whether or not the procedure produced robustness.

**Amendment.** Two questions are now kept apart:
- **Manipulation question (RQ2):** did the AT procedure, as specified, raise robustness against valid white-box attacks?
- **Effect question (RQ1):** did the same procedure change held-out detection, compared with clean training and with the matched noise control?

**G3 is no longer blocking.** Its result decides how RQ1 is worded, not whether RQ1 is answered:

| G3 status | What can still be concluded | What cannot be concluded |
| --- | --- | --- |
| PASS | RQ1 as the effect of an AT procedure that achieved robustness; RQ3 (robustness vs unseen-family gap) can be interpreted | — |
| GATE-FAIL | RQ1 as the effect of "a PGD-based perturbation-training procedure that did not achieve the specified robustness gain". C2 (AT vs noise) still tells whether the adversarial *direction* mattered | Any claim that gaining robustness causes a change in held-out detection; RQ3 is reported as descriptive only |
| UNINFORMATIVE (new, A1.7) | RQ1 as in GATE-FAIL | Same as GATE-FAIL; also, nothing about AT's robustness benefit can be claimed, because there was too little vulnerability to remove |

- **The primary AT variant stays AT-0.5 in every case.** v1.0 allowed raising the budget to 1.0 if G3 failed. That is kept, but **AT-1.0 (with a matched noise-1.0 control) is added as a secondary variant only, and is run only when G3 is GATE-FAIL** (not when it is UNINFORMATIVE). It never replaces the primary, because choosing the primary after seeing the manipulation result would be outcome-dependent selection.
- **The v1.0 contingency in G5 is unchanged.** If AT-0.5 loses more than 15 pp of known-family detection, AT-0.2 becomes primary. This depends only on clean cost, not on held-out results.
- **Bug check before any G3 verdict:** the training log must show that the adversarial loss is lower than the clean loss on adversarial batches by the end of training. If it is not, the status is ERROR, not GATE-FAIL.

### A1.2 — Projection and the ε-budget

**Problem (confirmed by measurement).** v1.0 projects in raw space by clipping to the training range, rounding integer features and sorting each (min, mean, max) triplet. We tested this projection, which is Zaro's, on random-sign z-perturbations of the 42 controllable features (14,642 test attack flows, seed-0-style split, no model involved). The share of flows left **outside the stated L∞ ε-ball** in z-space was:

| ε | Clip only | Clip + round | Clip + round + sort | 99th percentile of max \|Δz\| (all three steps) |
| --- | --- | --- | --- | --- |
| 0.05 | 0.01% | 99.60% | 99.62% | 0.119 |
| 0.2 | 0.00% | 99.98% | 99.97% | 0.408 |
| 0.5 | 0.00% | 100.00% | 99.99% | 0.948 |

- **Cause.** Integer rounding: for small counts (1, 2, 3 packets), a perturbation smaller than ε in log space can round to the next integer, which lies more than ε away. Sorting a triplet moves values between features and adds further violations. Non-controllable features were never changed.
- **Consequence 1.** Perturbations made with this projection do not respect the stated budget. This applies to v1.0's attacks, its AT and noise training, and probably to Zaro's published perturbation results, which use the same projection. For his PGD attacks this is **expected but not yet verified**; the pilot will measure it.
- **Consequence 2.** v1.0's gate thresholds that were calibrated on Zaro's ε = 0.5 numbers (G2's "R(0.5) < 30%", and the headroom argument behind G3's 20 pp) rest on over-budget perturbations.

**Are all the constraints compatible?** Yes. The original flow x₀ satisfies every constraint: it is inside the ball, inside the (extended) range, integer where required, and ordered. So the feasible set is never empty, and the remaining task is to map any proposed point into it. We tested the procedure below on the same diagnostic sample. At ε ∈ {0.05, 0.2, 0.5}:
- 0.000% of flows fell outside the ball (largest excess 2.2×10⁻¹⁵, which is float round-off);
- 0.000% had a non-controllable feature changed;
- 100% had their triplets ordered and their integers integral;
- 0 flows needed the fallback;
- the mean largest |Δz| equalled ε.

An earlier variant that fixed order violations by stepping the perturbation back toward x₀ reverted 74–81% of flows, so it was rejected.

**Amended projection (replaces v1.0, Section 7.2, everywhere: A2, A3, AT and noise training).** All steps run in float64.
1. **Budget clamp:** δ = clip(z − z₀, −ε, ε) on controllable features; δ = 0 on all others.
2. **Per-feature feasible raw interval** for controllable feature j:
   - L_j = max(raw(z₀ⱼ − ε), min(lo_j, x₀ⱼ)) and U_j = min(raw(z₀ⱼ + ε), max(hi_j, x₀ⱼ)).
   - The training range is **extended to include x₀**, so a test value outside the training range is never moved by the projection itself.
   - For integer features, L_j = ⌈L_j⌉ and U_j = ⌊U_j⌋. These are never empty, because x₀ⱼ is an integer inside the interval.
   - Non-controllable features are fixed to x₀.
3. **Candidate:** x = clip(raw(z₀ + δ), L, U). Integer features are rounded and then clipped again into [L_j, U_j].
4. **Order-preserving clamp, for each triplet (a, b, c) = (min, mean, max).**
   - b is clipped into [max(L_a, L_b), min(U_b, U_c)].
   - Then a is clipped into [L_a, min(U_a, b)].
   - Then c is clipped into [max(L_c, b), U_c].
   - For integer members, bounds involving b use ⌊b⌋ (for a) and ⌈b⌉ (for c).
   - Each interval is non-empty because x₀ is ordered. This replaces sorting.
5. **Safety fallback (expected never to be used):** if a triplet is still out of order, its three features are reset to x₀. The number of resets is logged.
6. **Assertions, run after every projection call and on every final adversarial or noise example:**
   - ‖z_adv − z₀‖∞ ≤ ε + 1e-9 on controllable features;
   - z_adv = z₀ (|Δ| ≤ 1e-9) on non-controllable features;
   - integer features are integral;
   - every triplet is ordered.
   A failure is an **ERROR**.

**What this projection does not guarantee.** Derived-feature identities (for example, bytes per second equalling total bytes divided by duration) are not enforced, as in v1.0. Their violation rates are reported. The rule that "Packet Length" triplets are controllable (Zaro's rule) is a known semantic simplification, because those features also involve backward packets.

**Effect on the attacks.**
- **A1-orig:** Zaro's exact attack, with his projection. Reported **only for comparability**, labelled as exceeding the budget, together with its measured rate of ball violation. It is **excluded** from every robustness metric and gate.
- **A1v (new):** Zaro's attack schedule (10 steps, step ε/4, no random start) with the amended projection applied once at the end. It replaces A1 in the worst-case metrics and in G2.
- **A2 and A3:** use the amended projection; A2 applies it after every step.

**Effect on comparability with Zaro.** Our robustness numbers at a given ε are not directly comparable with his, because his perturbations exceed his stated ε for nearly all flows (shown for random-sign noise). The thesis reports this as a finding, separately from RQ1.

### A1.3 — The A3 subset and the definition of worst-case robustness

**Problem.** v1.0, Section 7.3, combined A1/A2 run on all evaluation flows with A3 run on up to 500 flows per family, as if every flow had faced all three attacks.

**Amendment. Evaluation sets** (all-known fold, per seed, identical across variants within a seed):
- **E** = all test attack flows of the six families: up to 5,000 per family; about 14,642 at seed 0.
- **S** ⊂ E = the common subset: min(500, n_f) flows per family f. It is drawn **before any attack is run**, with `numpy.random.default_rng(seed + 777)`, and its row indices are saved. Botnet and WebAttack contribute all of their roughly 221 and 32 flows.

**Metrics.** "Detected" means score ≥ t, where t is the validation-set threshold of A1.4.

| Name | Set | A flow counts as detected under attack at ε if… |
| --- | --- | --- |
| R₁₂(ε) | E | it is still detected after A1v **and** after A2 |
| R₁₂ˢ(ε) | S | the same, on S only |
| R₁₂₃ˢ(ε) | S | it is still detected after A1v, A2 **and** A3 |

- **The black-box contribution** is R₁₂ˢ − R₁₂₃ˢ. It measures how much A3 finds that the gradient attacks missed, on exactly the same flows.
- **Aggregation:** per family, and as the equal-weight mean over the four primary families (matching U), with the flow-weighted overall value as secondary.
- **Primary robustness metric (fixed now):** R₁₂ on E if G4 passes; R₁₂₃ˢ on S if G4 fails or is uninformative.
- **Advantages.** No flow is counted as having faced an attack it never faced. A3's added value is measured like for like. The large set E keeps gradient-based estimates precise.
- **Limitations.**
  - R₁₂₃ˢ rests on at most 500 flows per family, so its standard error is at most 2.2 pp per family; Botnet and WebAttack are noisier still.
  - R₁₂ and R₁₂₃ˢ use different sets, so they are never subtracted from each other directly; only R₁₂ˢ and R₁₂₃ˢ are compared.
  - S is a random sample, not the hardest flows.

### A1.4 — Operating-point terminology and threshold safety

**Amendment (terminology).**
- The operating point is called the **"1% validation-FPR threshold"**: t = `numpy.quantile(scores of the 20,000 benign-validation flows, 0.99)`.
- Detection rates are reported as "detection at the 1% validation-FPR threshold".
- The **test FPR** is measured on the 40,000 benign test flows. It is a separate result and may differ from 1%.
- Wording such as "detection at 1% FPR" is not used for our own results.

**Safeguards:**
- t is computed from validation scores only, saved with a hash before any test flow is scored, and never recomputed.
- The function that computes the threshold receives no test array, and the code checks this.
- G5's test-FPR window (0.5–2.0%) is a **diagnostic**. A failure is reported, and the threshold is never recalibrated on test data.

### A1.5 — Frozen feature order

**Amendment.**
- The exact ordered list of the 82 features is frozen in `feature_order.json`, in this repository. It contains names only, no data.
- SHA-256 of the names joined by "\n": **d86829b3b85c3e8f41f64a08533e238642259244af58b9efae36fcb67e660270**.
- The 42 attacker-controllable features, in the same order: **3432f78d85ba55fce8023bb71a64a3e540afb9ac595e1655ee9e39c43ecbb178**.
- The notebook recomputes both hashes after preprocessing, and again on the column order of every array passed to a model. Any mismatch is an **ERROR**.

**Why the order matters for the 1D-CNN.**
- The CNN slides kernels of width 3 over the feature vector, so each first-layer unit combines three *neighbouring* features. Reordering the columns changes which features are combined: a different model, not just a relabelling.
- Its results would then differ from Zaro's for reasons unrelated to our question, and G1 would no longer be a valid reproduction check.
- The MLP is less sensitive to order, but with a fixed seed its initial weights still meet the features in a fixed order, so the check applies to it too.
- The order is the column order of the improved CSV files after dropping identifiers and constant columns. It is not semantically meaningful, and this is stated as a limitation of the 1D-CNN design (inherited from Zaro).

### A1.6 — Statistical limitations

**Assessment, computed before any result.** Paired t-test, normal differences assumed; SD_d is the standard deviation of the per-seed differences.

| Seeds | SD_d (pp) | Smallest effect detectable with 80% power, α = 0.05 | Same, at Holm's strictest α = 0.0167 | Expected 95% CI half-width | Chance that TOST declares ±5 pp equivalence when the true effect is 0 |
| --- | --- | --- | --- | --- | --- |
| 5 | 2 | 3.4 | 4.6 | 2.5 | 0.995 |
| 5 | 4 | 6.8 | 9.2 | 5.0 | 0.53 |
| 5 | 6 | 10.1 | 13.8 | 7.4 | 0.16 |
| 10 | 4 | 4.0 | 4.9 | 2.9 | 0.95 |
| 10 | 6 | 6.0 | 7.4 | 4.3 | 0.57 |

**Conclusions:**
1. Five seeds suffice only if SD_d ≤ about 3 pp. For comparison, the seed-to-seed SD of Zaro's 1D-CNN *level* (not difference) was 1.7 pp. SD_d is unknown until the main run, so we make **no power claim in advance**.
2. **The seed-extension rule of v1.0 is kept unchanged.** If the 95% CI half-width of C1 or C2 is above 5 pp, run 10 seeds. This triggers at roughly SD_d > 4 pp, which is where five seeds become inadequate.
3. With n = 5, the exact sign-flip permutation test cannot give p < 0.0625. **Added sensitivity analysis:** exact sign-flip p-values are reported next to the t-tests. If a t-test is significant at n = 5, the conclusion is labelled "parametric; depends on approximately normal differences".
4. **Equivalence** ("no meaningful effect") needs both C1 and C2 to pass TOST. This is an intersection–union test, so no multiplicity correction is needed. Holm applies to the three difference tests only. Confidence intervals are reported unadjusted, and this is stated.
5. **Scope of inference:** each seed re-draws the training sample and the initialisation, so the conclusions cover training randomness on **this dataset and pipeline**. They do not cover other datasets, feature extractors or architectures. RQ5 results are descriptive.

### A1.7 — Changes to the pilot gates

| Gate | v1.0 | Amended | Blocking? |
| --- | --- | --- | --- |
| G0 | Integrity and leakage | **Plus:** feature-order hashes (A1.5); projection assertions (A1.2) on every projected batch; threshold computed before any test scoring (A1.4); S indices saved before any attack (A1.3) | Yes |
| G1 | Reproduction | Unchanged. Clean training has no projection, so A1.2 does not affect it | Yes, until diagnosed |
| G2 | Attack strength; included R(0.5) < 30% | (i) A2 alone ≤ A1v + 0.5 pp at every ε ≤ 0.5; (ii) doubling A2's steps and restarts changes A2 detection at ε 0.5 by < 2 pp; (iii) **replaces the 30% criterion:** at ε = 2.0, A2 lowers the clean model's detection below 10% (the attack can succeed when the budget allows it). A1-orig is reported but plays no part | Yes |
| G3 | Manipulation: +20 pp at ε 0.5 | Let H = 1 − R_clean(0.5), the clean model's room for improvement (primary robustness metric, A1.3). If H < 10 pp: **UNINFORMATIVE**. Otherwise PASS if AT-0.5 beats both clean and noise-0.5 at ε 0.5 by at least g* = min(20 pp, 0.5·H) | **No** (A1.1) |
| G4 | Gradient masking | Evaluated on S: R₁₂ˢ − R₁₂₃ˢ ≤ 5 pp at ε 0.2 and 0.5, and A2 detection at ε 2.0 below 10% on AT-0.5. If H < 10 pp, the first part is UNINFORMATIVE, and the second part is still checked | No; it decides the primary robustness metric |
| G5 | Clean cost and FPR window | Unchanged thresholds. The FPR window is labelled a diagnostic on **test** FPR, and nothing is ever recalibrated | No (v1.0 contingency kept) |
| G6 | Compute | Unchanged; the scope-cut order now includes AT-1.0 (removed first) | No |

### A1.8 — Status definitions

- **PASS:** the code ran to completion, every assertion held, and the criterion was met.
- **GATE-FAIL:** the code ran to completion and every assertion held, but the pre-specified criterion was missed. The result is valid and is reported. The pre-specified action follows. Thresholds are never changed.
- **UNINFORMATIVE (G3 and G4 only):** the criterion cannot discriminate, because there is too little vulnerability to remove (H < 10 pp). Reported as such; it is not counted as a pass.
- **ERROR:** an exception; a checksum, count or hash mismatch; a failed assertion (leakage, ε-ball, non-controllable change, integrality, order, feature order, threshold safety); NaN or inf in scores; missing outputs; or the AT bug check failing.
  - The run's metrics are invalid and are moved to `errors/`, never to `results/`. The cause is fixed and the run repeated from the start.
  - An ERROR is never reported as a finding about AT.
- **Blocking gates** (G0–G2) must PASS before the main run. **Non-blocking gates** (G3–G6) set the interpretation or the scope as pre-specified.

### A1.9 — Revised implementation checklist for the pilot notebook

1. Verify the SHA-256 checksums of the zip and the five CSVs; refuse to continue on mismatch.
2. Preprocess exactly as v1.0, Section 3.2. Assert the row counts and family counts, the 82 features, the 42 controllable ones, and both feature-order hashes.
3. Record raw labels as metadata, never as features, for the PortScan-by-source and Attempted-FPR reports.
4. Build the seed-0 split and samples. Assert pool disjointness and benign train / validation / test disjointness by row index.
5. For each fold, assert that the held-out family is absent from the training array, the scaler data, the range and integer statistics, the AT and noise pools, and the surrogate.
6. Implement the amended projection (A1.2) in float64, with its assertions; unit-test it on the diagnostic sample before any training.
7. Train clean, noise-0.2, AT-0.2, noise-0.5 and AT-0.5 (all-known fold) with matched seeds and batch order. Log the clean and adversarial loss per epoch (AT bug check).
8. Compute the threshold from validation scores only, then save and hash it before scoring any test flow.
9. Clean model only: held-out folds (6), for G1. **Never score AT or noise models on held-out families in the pilot.**
10. Draw and save S before any attack. Run A1-orig (comparability only), A1v, A2 (and A2 at double strength) and A3 at ε ∈ {0.05, 0.1, 0.2, 0.5, 1.0, 2.0}. Run the projection assertions on every output.
11. Compute R₁₂ on E and R₁₂ˢ and R₁₂₃ˢ on S, the derived-feature violation rates, and test FPR overall and on true-benign vs Attempted flows.
12. Evaluate G0–G6 automatically, assigning PASS / GATE-FAIL / UNINFORMATIVE / ERROR with the reason.
13. Save the configuration, seeds, library and GPU versions, logs, metrics, checkpoints and timings to Drive. Make runs resumable.
14. Produce the pilot tables and plots from saved files only.
15. Extrapolate the measured time to the full plan, including AT-1.0 and noise-1.0, for G6.

### Effect of Amendment 1 on conclusions

- **Wording:** RQ1 remains answerable in every case; how strongly it can be worded now depends on the G3 status.
- **Robustness numbers:** they are valid within the stated budget, but not comparable at face value with Zaro's.
- **Unchanged:** the primary metric U, the primary contrasts C1–C3, the decision rules, the ±5 pp margin and the seed rule.
