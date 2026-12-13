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

---

## Amendment 2 — pre-publication audit (2026-12-05)

**Status:** proposed and awaiting the authors' approval. It will be tagged `plan-v1.0-amend-2`.

**Results seen before writing it: none from this study.** No model of this study has been trained. New evidence used:
- (a) full texts of six additional papers (`LITERATURE_CHECK.md`);
- (b) the CICFlowMeter source code (`FEATURE_CONTROL_AUDIT.md`);
- (c) a replica of Zaro's exact `craft()` attack run against two **randomly initialised, untrained** stand-in models (a 2-layer MLP and a linear model) on 14,642 test attack flows;
- (d) simulations of statistical power.

Amendment 1 is not edited. Where this amendment replaces part of it, it says so.

### A2.1 — Literature and novelty (affects v1.0, Sections 1.1 and 2)

- **Change of wording.** The closest new precedent is Peppes et al. (2026, *Appl. Sci.* 16:10178). It tests GAN augmentation against one held-out family (PortScan) at fixed FPRs over 5 seeds, on a different release of the dataset, and finds no detectable effect. It must be cited. Contribution 1 is reworded to: "a controlled measurement of the effect of **adversarial (worst-case-direction) training specifically**, separated from undirected augmentation by a matched noise control, on held-out-family detection across four families in the improved CIC-IDS2017 release". We do not claim to be the first to study augmentation and unseen-family detection.
- **Open, but not blocking the pilot:** GT-CSAT (*Appl. Sci.* 16(8):3944) was only partly visible. Its experiments section must be read before the thesis's related-work chapter is final. If it contains a held-out-family experiment with AT, it will be added here, with its effect on our claims.
- Full matrix and assessment: `LITERATURE_CHECK.md`.

### A2.2 — Threat-model wording (affects v1.0, Section 7.1; the feature set is unchanged)

- **Finding** (`FEATURE_CONTROL_AUDIT.md`): of Zaro's 42 perturbable features, 1 is directly controlled, 13 are attacker-emitted but costly, 16 also depend on the victim's traffic (bidirectional or mixed), 12 are unresolved, and none is victim-only.
- **Decision: keep the 42 features.** They are pre-specified, comparable with Zaro, and RQ1 concerns the effect of AT under a fixed perturbation model, not how realistic that model is.
- **Required wording:** "a feature-space stress test over Zaro's 42 initiator-contributed features". Never "attacker-controllable features" without qualification, and never "realistic" or "operational" evasion.
- **Added descriptive diagnostic** (no retraining): for successful A2 evasions, the share of the total |Δz| that falls on each audit class.
- **Added secondary sensitivity analysis** (evaluation only, no retraining): A2 is re-run with the 12 unresolved features frozen (30 perturbable features) on the clean and AT-0.5 models, all-known fold, all seeds. It is reported as secondary and is not used in any gate or decision rule.

### A2.3 — Attack naming and the exact form of G2 (replaces G2 in A1.7)

**Verified evidence.** Zaro's exact attack (10 steps of size ε/4, no random start, clamp in z, then his raw-space projection) was replicated in numpy and run against two untrained stand-in models. In all cases 99.4–100% of outputs left the stated ball. Median realised ‖Δz‖∞ on controllable features:

| Nominal ε | Random MLP: median (p99) | Random linear: median (p99) |
| --- | --- | --- |
| 0.05 | 0.064 (0.101) | 0.064 (0.204) |
| 0.1 | 0.174 (0.204) | 0.178 (0.204) |
| 0.2 | 0.216 (0.391) | 0.243 (0.474) |
| 0.5 | 0.924 (0.924) | 0.924 (0.966) |

- **Why it happens regardless of the model:** before projection, 75–100% of controllable coordinates sit at exactly ±ε. Rounding the integer features then overshoots, most often on Fwd IAT Min, Flow IAT Min, Total Length of Fwd Packet and Packet Length Max.
- **Not yet verified:** the same on Zaro's *trained* models. The pilot measures it on our reproduced clean 1D-CNN.

**Three attacks, named explicitly:**
- **A1-faithful** (called "A1-orig" in A1.2): Zaro's procedure and projection unchanged. For every flow the pilot records the realised ‖Δz‖∞, and reports its median, 99th percentile and the share of flows outside the nominal ε.
  - Used **only** to compare with Zaro's published numbers.
  - Excluded from every metric, gate and worst case.
  - Always described as "nominal ε; realised budget larger".
- **A1-compliant** (called "A1v" in A1.2): Zaro's schedule, with the Amendment-1 projection applied at the end. Every output is inside the ball.
- **A2-strong:** random start, 50 steps, 5 restarts, Amendment-1 projection at every step.

**G2 compares only attacks with the same feasible set.** Let DR_X(ε) be the detection rate of the **clean** 1D-CNN after attack X, at its validation threshold t, averaged with equal weight over DoS, DDoS, PortScan and BruteForce on set E, in percentage points. Then:
- **G2(i):** DR_A2(ε) ≤ DR_A1c(ε) + 0.5, for every ε ∈ {0.05, 0.1, 0.2, 0.5}. Here A1c is A1-compliant.
- **G2(ii):** |DR_A2×2(0.5) − DR_A2(0.5)| < 2, where A2×2 uses 100 steps and 10 restarts.
- **G2(iii):** DR_A2(2.0) < 10.
- G2 passes only if (i), (ii) and (iii) all pass.

**Rule for claims about strength.** We may say that A2 is at least as strong as Zaro's *schedule* under the same budget. We may **not** say that A2 is stronger than Zaro's original attack, because that attack uses a larger realised budget. Comparisons with A1-faithful are descriptive and always come with its realised norms.

### A2.4 — The primary AT budget (v1.0, Section 5): kept at ε = 0.5

**Reassessment.** v1.0's reason for choosing 0.5 was that Zaro's clean 1D-CNN kept 98.0% robust detection at ε = 0.1 and 91.1% at 0.2, so smaller budgets left little room for AT. Those numbers came from attacks whose realised budget was larger than nominal (A2.3). Two consequences:
- **The argument for a large primary budget is not weakened.** An attack held strictly inside the same nominal ball is weaker, so a clean model is likely to be *at least* as robust at 0.1 and 0.2 as Zaro reports, leaving even less room for AT.
- **Our ε = 0.5 is not Zaro's "0.5".** His realised perturbation at nominal 0.5 is about 0.92 at the median.

**Decision: ε = 0.5 stays primary, and ε = 0.2 stays secondary.** No methodological reason to change them has been found, and any change now would be an untested guess. The risk that the clean model is already robust within 0.5 is handled by G3's UNINFORMATIVE status (A2.6), not by changing the budget.

**What ε means.** ε is an **experimental design parameter**: a bound in standardised signed-log units, fitted on each training fold. It is not a measure of real attacker effort, and it is not comparable across datasets (Alsaadi et al. 2026 show such budgets can differ by orders of magnitude). We make no claim that 0.5 is "realistic".

### A2.5 — Statistical power: per contrast versus joint (adds to A1.6)

**The smallest detectable effects in A1.6 are per contrast** (a single paired t-test). The decision rule needs **both** C1 and C2 to be significant after Holm. The two contrasts share the AT arm, so they are correlated (r ≈ 0.5 in simulation). Simulated with 40,000 runs per row, assuming the clean and noise arms have equal means:

| Seeds | SD_d (pp) | True AT effect (pp) | P(C1 significant, unadjusted) | P(C1 **and** C2 significant after Holm, same sign) | P(both TOST-equivalent within ±5 pp) |
| --- | --- | --- | --- | --- | --- |
| 5 | 2 | 0 | 0.05 | 0.002 | 0.99 |
| 5 | 2 | 5 | 0.98 | 0.87 | 0.01 |
| 5 | 4 | 0 | 0.05 | 0.002 | 0.32 |
| 5 | 4 | 5 | 0.56 | **0.19** | 0.01 |
| 5 | 4 | 10 | 0.98 | 0.87 | 0.00 |
| 10 | 4 | 5 | 0.94 | 0.79 | 0.01 |
| 10 | 4 | 0 | 0.05 | 0.002 | 0.91 |

**Interpretation, fixed now:**
- With 5 seeds and SD_d near 4 pp, a true 5 pp AT effect is detected by the joint rule only about 19% of the time, and a true null is shown equivalent only about 32% of the time. The most likely outcome is then **inconclusive**, and it must be reported as such.
- The seed-extension rule (A1.6 point 2) is **kept unchanged**. It already triggers in this regime, and 10 seeds give 0.79 and 0.91. No flaw was found that would justify changing it.
- The decision rules, Holm across C1–C3 and the ±5 pp TOST margin are all unchanged.

### A2.6 — Exact formulas for G3 and G4 (replaces the G3 and G4 rows of A1.7, and the UNINFORMATIVE definition in A1.8)

**Notation.**
- For model m (clean, noise-0.5, AT-0.5), budget ε and attack set 𝒜, let R_m^𝒜(ε) be the share of flows still detected (score ≥ t_m) after **every** attack in 𝒜.
- It is computed per family on the common subset S (A1.3) and then averaged with equal weight over DoS, DDoS, PortScan and BruteForce.
- All quantities are in percentage points, from 0 to 100.
- Notation: 𝒜₃ = {A1-compliant, A2, A3} and 𝒜₂ = {A1-compliant, A2}.

**G3 (manipulation check).** It always uses R^𝒜₃ on S, so it does **not** depend on G4's outcome; this removes the circularity in A1.7.
- Headroom: **H = 100 − R_clean^𝒜₃(0.5)**.
- **UNINFORMATIVE** if H < 10.
- Otherwise the required gain is **g\* = min(20, 0.5 × H)**, which lies between 5 and 20.
- **PASS** if R_AT^𝒜₃(0.5) − R_clean^𝒜₃(0.5) ≥ g\* **and** R_AT^𝒜₃(0.5) − R_noise^𝒜₃(0.5) ≥ g\*.
- Otherwise **GATE-FAIL**.
- **Example:** if the clean model keeps 70% under attack, then H = 30 and g\* = 15. AT-0.5 must then reach at least 85% and must beat noise-0.5 by at least 15 pp.

**G4 (gradient masking, on AT-0.5).** For ε ∈ {0.2, 0.5}:
- room(ε) = R_AT^𝒜₂(ε), the share still detected after the gradient attacks alone (on S);
- gap(ε) = R_AT^𝒜₂(ε) − R_AT^𝒜₃(ε), how much the black-box attack A3 finds beyond the gradient attacks.

The two parts of G4:
- **Part (a) at ε:** UNINFORMATIVE if room(ε) < 10, because the gradient attacks already defeat at least 90%, leaving almost nothing for A3 to reveal. Otherwise it passes if gap(ε) ≤ 5.
- **Part (b):** detection after A2 alone, on E, at ε = 2.0 must be below 10.

The G4 status:
- **GATE-FAIL** if (b) fails, or if (a) fails at any ε where it is informative.
- **UNINFORMATIVE** if (b) passes and (a) is uninformative at both budgets.
- **PASS** otherwise.

**Primary robustness metric for reporting:** R^𝒜₂ on E if G4 is PASS; otherwise R^𝒜₃ on S.

### A2.7 — Can Amendment 1 be tagged and pushed?

**Yes, together with this amendment.** Amendment 1 stays unchanged as the historical record. The parts it superseded are listed above: the G2 formula, and G3/G4 with their UNINFORMATIVE definition. The rest of Amendment 1 stands, including the corrected projection, the A3-subset definitions, the threshold terminology, the feature-order freeze and the status definitions.

**Order of tagging:**
1. Tag `plan-v1.0-amend-1` on the Amendment 1 commit.
2. Tag `plan-v1.0-amend-2` on this commit.
3. Push `main` and all three tags.

### A2.8 — Final pilot implementation checklist (replaces A1.9)

1. **Integrity:** verify the SHA-256 checksums of the zip and the five CSVs; preprocess as in v1.0, Section 3.2; assert the row and family counts, the 82 features and the 42 perturbable ones, and both feature-order hashes. Keep raw labels as metadata only.
2. **Splits:** build the seed-0 pools and samples; assert that pools are disjoint, and that benign train, validation and test sets are disjoint, by row index.
3. **Leakage:** for every fold, assert that the held-out family is absent from the training data, scaler data, range and integer statistics, perturbation pools and surrogate.
4. **Projection:** implement the Amendment-1 projection in float64 and unit-test it, with every assertion, on the diagnostic sample before any training. Expected result: 0% outside the ball and 0 fallbacks.
5. **Training:** train clean, noise-0.2, AT-0.2, noise-0.5 and AT-0.5 on the all-known fold, with matched seeds and batch order. Log clean and adversarial losses for the AT bug check (A1.1).
6. **Threshold:** compute it from validation scores only, then save and hash it before any test scoring.
7. **Clean held-out folds:** for the clean model only, run the 6 held-out folds for G1. Never score AT or noise models on held-out families in the pilot.
8. **Subset S:** draw S with `default_rng(seed + 777)` and save its indices before any attack.
9. **Attacks:** run A1-faithful (recording realised norms), A1-compliant, A2-strong and A2×2 at ε ∈ {0.05, 0.1, 0.2, 0.5, 1.0, 2.0}, and A3 on S at ε ∈ {0.2, 0.5}. Run the projection assertions on every output except A1-faithful's.
10. **Metrics:** compute R^𝒜₂ on E, R^𝒜₂ and R^𝒜₃ on S, the audit-class shares of |Δz|, derived-feature violation rates, and test FPR overall and on true-benign versus Attempted flows.
11. **Gates:** evaluate G0–G6 with the formulas of A2.3 and A2.6 and the statuses of A1.8. Write each status with the numbers that produced it.
12. **Saving:** save configuration, seeds, versions, logs, metrics, checkpoints and timings to Drive. Runs must be resumable. Write any ERROR run to `errors/`.
13. **Reports:** build pilot tables and plots from saved files only. Extrapolate the measured time to the full plan, including the 30-feature sensitivity run (A2.2), for G6.

### Effect of Amendment 2 on conclusions

- **Novelty claim narrowed** (A2.1).
- **Threat-model wording made more modest** (A2.2).
- **Robustness comparisons with Zaro become descriptive only** (A2.3).
- **The joint power of the primary decision rule is stated honestly** (A2.5).
- **Unchanged:** the research question, the primary metric, the contrasts, the budgets, the margins, the seed rule and the frozen v1.0 text.

---

## Amendment 3 — final pre-publication checks (2026-12-05)

**Status:** proposed and awaiting the authors' approval. It will be tagged `plan-v1.0-amend-3`.

**Results seen before writing it: none from this study.** No model has been trained. New evidence: simulations of the seed-extension rule, and the authors' full reading of GT-CSAT.

v1.0, Amendment 1 and Amendment 2 are not edited. Where this amendment overrides them, it says so.

### A3.1 — Threat-model terminology (overrides wording in v1.0 §5, §7.1, A1.5, A2.2 and A2.8)

**Binding term.** Wherever an earlier text says "attacker-controllable features", "the 42 controllable features" or "initiator-contributed features", read it as **"the Zaro-defined 42-feature modifiable subset"**. The feature set itself, its hash and its use are unchanged.

**Three ideas are kept apart in every text, table and figure caption:**

1. **Feature selection.** The subset is chosen by a name rule in Zaro's `modifiable()` function. We reuse it for comparability; it is not our claim that these features can be controlled.
2. **Operational attacker control.** This is established only feature by feature, in `FEATURE_CONTROL_AUDIT.md`: 1 directly controlled, 13 costly, 16 victim-dependent, 12 unresolved. It is **not** established for the subset as a whole.
3. **Feature-space validity.** It is guaranteed only for the constraints we model: the ε-ball, the training range (extended to include x₀), integrality and triplet order (A1.2). Derived-feature identities and packet-level realisability are not guaranteed.

**The 12-feature-frozen sensitivity evaluation (A2.2)** measures how much robustness depends on the 12 unresolved features. It is **not** evidence of packet-level feasibility, because the remaining 30 features still include costly and victim-dependent ones. Its caption must say so.

**Supporting documents updated:** `FEATURE_CONTROL_AUDIT.md` (wording section) and `README.md`. The pilot checklist item that changes is in A3.5.

### A3.2 — GT-CSAT

- The authors read GT-CSAT (*Appl. Sci.* 16(8):3944) in full and found **no held-out attack-family evaluation**. Our own read of the page had been partial.
- It is classed as **adjacent** in `LITERATURE_CHECK.md`: AT and robustness–accuracy literature that evaluates robustness to perturbed *known* attack categories. It does not answer RQ1, and the novelty assessment of A2.1 is unchanged.

### A3.3 — The seed-extension rule was not reliable (replaces the rule in v1.0 §9, kept by A1.6 and A2.5)

**The claim being corrected.** A2.5 said the rule "already triggers in this regime" (SD_d about 4 pp). That was wrong.
- With 5 seeds, the expected 95% half-width is about 2.776 × SD_d / √5: 3.72 pp at SD_d = 3, **4.97 pp at SD_d = 4** and 6.21 pp at SD_d = 5.
- A trigger of "above 5 pp" therefore fires only about half the time near SD_d = 4.

**Simulation.** 40,000 runs per row. Arms: clean, noise, AT. Each contrast's SD is SD_d, with corr(C1, C2) = 0.5. The clean and noise means are equal, and AT differs by the stated true effect. "Joint sig." means C1 and C2 both significant after Holm, with the same sign. "Joint eq." means C1 and C2 both equivalent by TOST within ±5 pp.

| Rule | SD_d | True AT | P(extend) | n = 5 only: joint sig. / joint eq. | With rule: joint sig. / joint eq. | Always n = 10: joint sig. / joint eq. |
| --- | --- | --- | --- | --- | --- | --- |
| half-width > 5 (old) | 3 | 0 | 0.22 | 0.002 / 0.72 | 0.002 / 0.87 | 0.002 / 1.00 |
| half-width > 5 (old) | 3 | 5 | 0.22 | 0.43 / 0.01 | **0.63** / 0.01 | 0.98 / 0.01 |
| half-width > 5 (old) | 4 | 0 | 0.60 | 0.001 / 0.31 | 0.002 / **0.78** | 0.003 / 0.91 |
| half-width > 5 (old) | 4 | 5 | 0.60 | 0.20 / 0.01 | **0.60** / 0.01 | 0.79 / 0.01 |
| half-width > 5 (old) | 5 | 0 | 0.83 | 0.002 / 0.11 | 0.003 / 0.60 | 0.002 / 0.66 |
| half-width > 5 (old) | 5 | 5 | 0.83 | 0.10 / 0.01 | 0.46 / 0.01 | 0.52 / 0.01 |
| half-width > 3 | 3 | 5 | 0.84 | 0.43 / 0.01 | 0.96 / 0.01 | 0.98 / 0.01 |
| half-width > 3 | 4 | 5 | 0.96 | 0.19 / 0.01 | 0.78 / 0.01 | 0.78 / 0.01 |
| half-width > 3 | 5 | 5 | 0.99 | 0.10 / 0.01 | 0.52 / 0.01 | 0.52 / 0.01 |

(The "always n = 10" columns of the other rules repeat their own simulation draws and agree within ±0.01.)

**Reading:**
- The false joint-significance rate stays at 0.2–0.3% under every rule, so the problem is power, not error control.
- The old rule loses a lot of power at SD_d = 3–4.
- **Always running 10 seeds** gives the best power, and it removes every data-dependent decision about sample size.
- Even with 10 seeds, a 5 pp effect is detected jointly only about 52% of the time at SD_d = 5. That limit is stated, not engineered away.

**New rule, fixed now and independent of the direction of any effect:**
1. **The primary analysis uses 10 seeds (0–9)** for the primary model and the primary variants: the 1D-CNN, with clean, noise-ε_p and AT-ε_p (ε_p = 0.5, or 0.2 under the G5 contingency, A3.4), on the all-known fold and the four primary held-out folds. **There is no conditional extension.**
2. **Secondary analyses keep 5 seeds (0–4):** the other noise and AT variants, the Botnet and WebAttack held-out folds, the MLP, RF, the temporal check and the 30-feature sensitivity run.
3. **Only fallback:** if the pilot's G6 extrapolation shows that rule 1 cannot fit in the compute budget after every secondary cut (A3.4), the primary analysis falls back to "5 seeds, extended to 10 if either C1's or C2's 95% half-width exceeds 3 pp". The 3 pp threshold depends only on variance; at SD_d = 3–5 it triggers 84–99% of the time, with power close to always running 10 seeds. This fallback is decided from compute alone, before any held-out result exists.

**Added compute:** 5 folds × 3 variants × 5 extra seeds = 75 extra 1D-CNN trainings, 25 of them AT, plus their robustness evaluations. This is included in G6.

### A3.4 — Consistency fixes found during the final check

1. **G3 and G4 under the G5 contingency.** If G5 makes AT-0.2 primary (A1.7, kept), then G3's headroom H, its gains and G4 are computed for the **primary** AT variant against noise at the **same** budget, with evaluation at that budget: ε_p = 0.2 instead of 0.5. All formulas of A2.6 apply with 0.5 replaced by ε_p. Without this rule, a G5 switch would have left G3 checking a variant that is no longer primary.
2. **G6 scope-cut order** (replaces v1.0 §10.3 and A1.7). Cut in this order until the extrapolation fits 15 T4 GPU-hours:
   1. AT-1.0 and noise-1.0 (secondary, only run if G3 is GATE-FAIL);
   2. the 30-feature sensitivity run;
   3. the temporal check;
   4. MLP down to 3 seeds;
   5. the primary analysis down to the A3.3 fallback;
   6. AT training steps K from 10 to 5, for all AT variants alike.
   Primary metrics, contrasts and gates are never cut.
3. **Cross-check of all gates (no other inconsistency found):**
   - G0 now includes the projection assertions (A1.2), the feature-order hashes (A1.5), the threshold hash (A1.4) and the S indices (A1.3).
   - G1 is unaffected by the projection, since clean training uses none.
   - G2 uses only A1-compliant and A2 (A2.3).
   - G3 and G4 use the exact formulas of A2.6, with ε_p.
   - G5's FPR window is a test-FPR diagnostic with no recalibration (A1.4).
   - G6 uses the cut order above.
   - Statuses follow A1.8: G0–G2 are blocking, G3–G6 are not.
   - No gate is evaluated on held-out results of AT or noise models during the pilot (v1.0 §6.3, item 5).

### A3.5 — Changes to the final pilot checklist (A2.8; other items unchanged)

- **Item 1:** "the 82 features and the 42 perturbable ones" becomes "the 82 features and the Zaro-defined 42-feature modifiable subset".
- **Item 10:** the per-feature |Δz| shares are labelled by audit class from `FEATURE_CONTROL_AUDIT.md`, with the caption "feature-space perturbation; not evidence of operational attacker control".
- **Item 13:** the G6 extrapolation must include the 10-seed primary analysis (A3.3) and use the cut order of A3.4.
- **New item 14:** every output table and figure carries the plan version (v1.0 + Amendments 1–3) and the Git commit hash of the code.

### Effect of Amendment 3 on conclusions

- **The threat model is described more precisely**, with no change to what is computed.
- **The primary analysis has more statistical power** (10 seeds) and no data-dependent sample-size rule.
- **The G5 contingency now carries the manipulation and masking checks with it.**
- **Unchanged:** the research question, the primary metric, the contrasts, the budgets, the margins, the attacks and the gate thresholds.

---

## Approval record (2026-12-07)

This is a record of approval, not an amendment. It changes nothing in the plan.

- On 2026-12-07 the authors approved Amendments 1, 2 and 3 as written above. The status line "proposed and awaiting the authors' approval" in each amendment is historical: it describes the state when the amendment was written.
- Approved versions are identified by these Git tags:

| Tag | Content |
| --- | --- |
| `plan-v1.0-frozen` | Frozen analysis plan v1.0 (2026-12-05) |
| `plan-v1.0-amend-1` | v1.0 + Amendment 1 |
| `plan-v1.0-amend-2` | v1.0 + Amendments 1–2 |
| `plan-v1.0-amend-3` | v1.0 + Amendments 1–3 |
| `plan-v1.0-approved` | The above, plus this approval record and the licence |

- **The plan in force for the pilot and main experiments is v1.0 as modified by Amendments 1–3.** Any later change follows the amendment policy (v1.0 §14).
- **No model of this study had been trained at the time of approval.**
- **Licence:** the text of this repository is licensed under CC BY 4.0 (see `LICENSE`). The CIC-IDS2017 data is not included and remains under its providers' terms.

---

## Amendment 4 — after the pilot: G2 GATE-FAIL and the definition of A2 (2026-12-11; revised 2026-12-11)

**Status: PROPOSED — NOT APPROVED.** It requires approval by the author (Maidul Islam) before any part of it is used.
No academic supervisor is involved in this project, and the intended co-author has not reviewed it (`AUTHORSHIP.md`).
Until then the plan in force is v1.0 + Amendments 1–3 (tag
`plan-v1.0-approved`). This revision implements the eight mandatory corrections of an independent audit of the
first draft (draft: commit `5d1e7a7`, tag `plan-v1.0-amend-4`).

**Written with knowledge of pilot results.** Unlike Amendments 1–3, this amendment was written after the pilot
(seed 0) and after a diagnostic on the pilot's data. Readers should weigh it accordingly.

### A4.1 — The pilot result, recorded permanently

The pilot (code `pilot-v1.1`, Kaggle T4; `pilot/results/pilot-v1.1_seed0/`) gave: G0 PASS, G1 PASS,
**G2 GATE-FAIL**, G3 PASS, G4 GATE-FAIL, G5 PASS, G6 PASS.
- G2(i) failed at ε = 0.5 only: DR_A2 = 31.72 % vs DR_A1c = 30.42 % (+1.31 pp; limit +0.5 pp). G2(ii) passed
  (0.13 pp < 2) and G2(iii) passed (0.50 % < 10).
- G4(b) failed: A2 at ε = 2.0 left 17.14 % detection on AT-0.5 (limit < 10 %).

**The pilot's G2 status is GATE-FAIL and stays GATE-FAIL.** No later run changes this record. A later PASS under the
corrected attack is a separate result and is reported as such.
v1.0 §10.3 fixes the response to a G2 failure: strengthen the attack (more restarts, or a constraint-aware attack)
and record it as an amendment, without weakening the criterion.

### A4.2 — Diagnostic and its result

Protocol: `pilot/DIAGNOSTIC_G2.md`, committed under tag `pilot-v1.2` (commit `96a7987`, 2026-12-09) before the
diagnostic ran on 2026-12-10. It used the pilot's own checkpoints; thresholds and the pilot's A1c and A2 values
were reproduced exactly (D1). Output: `diag_g2_outputs.zip` (SHA-256
4abb6fc40c501774668e0d6495bcd278ef2a258250b6097c864e93ab9a70847e), copied unchanged to `pilot/results/diagnostic_g2/`.

| Clean 1D-CNN, seed 0, detection after attack (pp) | ε 0.05 | 0.1 | 0.2 | 0.5 | 1.0 | 2.0 |
|---|---|---|---|---|---|---|
| A1c | 99.83 | 99.73 | 98.20 | 30.42 | 1.40 | 0.99 |
| Original A2 (v1.0 §7.3 as kept by A2.3) | 99.84 | 99.73 | 98.54 | 31.72 | 1.40 | 0.50 |
| A2r | 99.83 | 99.73 | 98.06 | 26.03 | 1.40 | 0.42 |
| A2r-best | 99.83 | 99.73 | 98.11 | 25.89 | 1.38 | 0.40 |

On AT-0.5 at ε = 2.0 (the G4(b) quantity): A1c 67.54, original A2 17.40, A2r 11.15, A2r-best 9.38 (pp).

- **The protocol's hypothesis was not supported.** It proposed that A2 stalls because rounding undoes its small
  steps. D3 found no stalling: the projected point changed in 98.9 % (ε 0.2) and ≈100 % (ε 0.5) of steps, and no flow
  stayed at its start. **Why the original A2 was weaker is not established.** D2 shows that A1c and the original A2
  evaded partly different flows (e.g. DDoS: 353 flows evaded only by A1c, 248 only by A2), which is also consistent
  with optimiser variance rather than a systematic defect.
- Both constraint-aware variants satisfied G2(i) at all four ε, and G2(iii), **on seed 0**.

### A4.3 — The uncovered case, and what kind of change this is

`DIAGNOSTIC_G2.md` covered "stalling found and a variant passes" (adopt it) and "no variant passes" (move to CAPGD).
It did not cover the observed case: **no stalling, but both variants pass.** A2r-best is proposed because:
1. v1.0 §10.3 prescribes strengthening the attack with a constraint-aware method; this does not depend on knowing
   the mechanism.
2. On seed 0 it is at least as strong as the original A2 at every ε measured, so it can only lower measured
   robustness.
3. "A2r-best if both pass" was fixed in the protocol before any diagnostic result existed.

**Classification.** This is mainly a technical correction of the measuring instrument that v1.0 §10.3 anticipated.
It also has outcome-dependent elements, which are contained as follows:
- The attack was chosen on seed 0's test set E. So seed-0 gate values under the new attack cannot serve as
  independent evidence (test snooping in the sense of Arp et al., 2022). They are non-binding (A4.6).
- On seed 0 the new attack moved G4(b) from 17.40 % to 9.38 %, just below the 10 % limit, and G4 decides the primary
  robustness metric (A2.6). This seed-0 value is not used to decide G4 (A4.6).

### A4.4 — New definition of A2, and the conflict with v1.0 §7.2

**A2 (corrected):** L∞ PGD in standardised signed-log space on the Zaro-defined 42-feature modifiable subset.
- 50 steps, step α = 2.5ε/50, uniform random start in the ε-box, 5 restarts.
- At every step the iterate moves by α·sign(∇z) on the modifiable subset. It is then clipped to the ε-box intersected
  with the continuous range [min(lo, x0), max(hi, x0)], in z.
- After every step the iterate is fully projected by the Amendment-1 projection and scored.
- The lowest-logit feasible point over all steps and restarts is returned, and the Amendment-1 assertions are
  checked on it.

**A2×2** is the same with 100 steps and 10 restarts. Code: `attack_a2` in `pilot/pilot_lib.py`. The original A2 is
`attack_a2_v1`.

**Resolution of the conflict with v1.0 §7.2.** v1.0 §7.2 applies the projection after every PGD step "so that the
attack optimises the point it actually returns" [Our choice]. For the corrected A2 only, this amendment replaces that
rule and its reason:
- the iterate itself is not rounded or re-ordered;
- every iterate is still mapped by the full projection, and only projected, feasible points are scored and returned.

So the returned point is still always feasible and inside the ε-ball (the A1.2 guarantees are unchanged), but the
optimisation runs over the relaxed set. §7.2 still applies unchanged to noise examples, to AT training examples, to
A1c (at the end) and to A3. Returning the best point found follows Auto-PGD (Croce & Hein, 2020).
**Limitation, to be stated in the thesis:** the reason per-step full projection made the original A2 weaker is unknown.

### A4.5 — Both A2 definitions are run and reported (v1.0 §14)

v1.0 §14 requires that, when a flaw is corrected, both the original and the corrected analyses are reported.
Therefore, in the validation run and in the main study, **both `attack_a2` and `attack_a2_v1` are run on every model
that is attacked**, and two worst-case sets are defined. This explicitly replaces, for these two sets, v1.0 §7.3's
wording "every attack that was run on it":

| Analysis | Worst case on E | Worst case on S | Role |
|---|---|---|---|
| **Corrected (primary)** | {A1c, corrected A2} = R₁₂ | {A1c, corrected A2, A3} = R₁₂₃ˢ | All gates, all robustness results and the primary robustness metric (A2.6) |
| **Original (§14)** | {A1c, original A2} | {A1c, original A2, A3} | Reported in full next to the corrected analysis, labelled "original analysis (pre-Amendment-4 attack)"; no gate uses it |

The code writes both, as tables `R2_E_pp` / `R3_S_pp` and `ORIGINAL_ANALYSIS_R2_E_pp` / `ORIGINAL_ANALYSIS_R3_S_pp`.

### A4.6 — Binding validation on seed 10; seed-0 re-checks are non-binding

- **Validation seed 10.** It is used by neither the pilot (seed 0) nor the main study (seeds 0–9, A3.3), and it never
  enters any main-study analysis.
- **What runs on seed 10.** The frozen pipeline trains clean, noise-ε_p and AT-ε_p from scratch, with ε_p = 0.5
  (fixed by the seed-0 G5: AT-0.5 known-family drop 0.08 pp, not more than 15). The thresholds are frozen on benign
  validation before any test score. Every attack (A1-faithful, A1c, original A2, corrected A2, A3 on S; A2×2 on the
  clean model) runs once.
- **Binding gates.** **G2, G3, G4 and G6 computed on seed 10 are binding** (formulas of A2.3, A2.6 and A3.4,
  unchanged). G0's assertions run as always. G1 and G5 are not re-evaluated; their seed-0 values (PASS) stand.
- **G4 and the robustness metric.** The primary robustness metric for the main study is decided by **seed 10's G4**,
  under the A2.6 rule (R₁₂ on E if G4 is PASS; otherwise R₁₂₃ˢ on S). Seed 0's 9.38 % is not used for this.
- **The main study may start** only if G0 and the seed-10 G2 are PASS, together with the seed-0 G1 (PASS).
- **Seed-0 re-checks under the corrected A2** are **non-binding implementation checks only**. They show that the
  code runs and reproduces the diagnostic, and they decide nothing. Their notebook and output folder are labelled
  NON-BINDING.
- Code: `Pilot(seed=10, variants=[...])` and `Pilot.validation_gates()` in `pilot/pilot_run.py`;
  `evaluate_gates(..., mode="validation")` in `pilot/pilot_lib.py`; notebook `pilot/validation_seed10_kaggle.ipynb`.
  The run happens once; the code refuses a second run into the same folder.

### A4.7 — If the seed-10 validation fails

- **If the seed-10 G2 is not PASS:** A2 is **not** changed again by inspection, and the main study does not start.
  The next step is a new amendment that introduces an adaptive attack in the style of Auto-PGD / CAPGD (Croce & Hein,
  2020; Simonetto et al., 2024), adapted to L∞ and to this study's constraints. It would be checked on a further
  fresh seed that is not used elsewhere.
- **If the seed-10 G3 or G4 is not PASS:** the actions already fixed apply (v1.0 §10.3; A2.6; A3.4). For G3: one
  alternative, AT-1.0. For G4: R₁₂₃ˢ on S as the primary robustness metric, reported as a limitation.
- No threshold is changed in any case.

### A4.8 — G6 recalculated with measured costs of both attack definitions

Measured on Kaggle T4:
- Pilot trainings: clean 21.9 s, noise 39.8 s, AT 195.1 s.
- Pilot evaluation of one model: 112.1 s (A1-faithful, A1c, original A2, A3 on S).
- Corrected A2, six ε, one model: 152 s (diagnostic log timestamps).

So the evaluation of one model with both A2 definitions takes 264.1 s. These numbers were entered into the frozen
G6 extrapolation (`extrapolate_compute`, unchanged); the result is in `pilot/results/g6_recalculation_A4.json`.

| Scenario | Estimated full plan | G6 | Cuts needed (A3.4 order) | After cuts |
|---|---|---|---|---|
| Original A2 only (pilot) | 13.98 h | PASS | none | 13.98 h |
| Both A2 definitions, G3 PASS | 17.15 h | GATE-FAIL | drop AT-1.0 (not run anyway when G3 passes); drop the 30-feature sensitivity run; drop the temporal check; MLP to 3 seeds | 13.47 h |
| Both A2 definitions, G3 GATE-FAIL | 20.17 h | GATE-FAIL | the same four cuts | 13.47 h |

- **Consequence:** reporting both analyses (A4.5) is expected to cost the 30-feature sensitivity run, the temporal
  check and two MLP seeds. No primary analysis, contrast or gate is cut.
- The binding G6 is the one computed from the seed-10 measured times (A4.6). These figures are an estimate made before
  that run.
- The validation run itself is estimated at about 0.3 T4-hours, outside the main-study budget.
- Assumptions (unchanged from the pilot): MLP cost ≤ 1D-CNN; RF on CPU, not counted. The corrected A2's time was
  measured in the diagnostic code path, which does slightly more bookkeeping than `attack_a2`.

### A4.9 — What does not change

- **Unchanged:**
  - the research questions and hypotheses (v1.0 §1);
  - the primary metric U and the contrasts C1–C3 (§8.2, §9 as amended by A3.3);
  - every gate criterion and threshold (including G2(i)'s 0.5 pp, G2(iii)'s 10 % and G4(b)'s 10 %);
  - the budgets, models, variants, seeds 0–9, data rules, A1c and A3.
- **Confirmatory status.** No noise or AT model has been scored on a held-out family (v1.0 §10.1). So U and C1–C3
  have not been observed, and this amendment cannot have been influenced by them; RQ1 remains confirmatory. RQ2 and
  RQ3 (robustness) use an attack amended after the pilot. The thesis must say so wherever they are reported.
- The pilot results (`pilot/results/pilot-v1.1_seed0/`) and the diagnostic (`pilot/results/diagnostic_g2/`) stay on
  record unchanged.

### A4.10 — Labels and approval

- Until approval, code and README describe Amendment 4 as PROPOSED, NOT APPROVED (`pilot_lib.PLAN_VERSION`, `README.md`).
- The tag `pilot-v1.3`, used by the seed-10 and seed-0 notebooks, is created only if this amendment is approved.
- No validation-seed or main-study run may start before approval.

---

## Approval record (2026-12-13)

This is a record of approval, not an amendment. It changes nothing in the plan.

- On 2026-12-13 the author, **Maidul Islam**, approved **Amendment 4** as revised in commits `c94f76c` and `7857a10`
  (his words in the project conversation: "all the process are approved"). The status line "PROPOSED — NOT APPROVED"
  in Amendment 4 is historical: it describes the state before this record.
- The plan in force is now **v1.0 + Amendments 1–4**, tagged `plan-v1.0-amend-4-approved`. The tag
  `plan-v1.0-amend-4` (commit `5d1e7a7`) marks the first, superseded draft of Amendment 4.
- The code for the binding seed-10 validation (A4.6) is tagged `pilot-v1.3` at this same commit.
- No academic supervisor is involved. The intended co-author has not reviewed Amendment 4 (`AUTHORSHIP.md`). The
  amendment was prepared and audited with AI assistance (Claude, Anthropic).
- **At the time of approval, no noise or AT model had been scored on a held-out family, and neither the validation
  seed nor the main study had been run.**
