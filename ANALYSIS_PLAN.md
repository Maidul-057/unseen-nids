# Frozen Analysis Plan

**Does adversarial training change the detection of unseen attack families? A controlled study of flow-based intrusion detectors on corrected CIC-IDS2017**

| | |
| --- | --- |
| Version | 1.0 (frozen) |
| Frozen on | 2026-12-05 (Asia/Dhaka) |
| Authors | Maidul Islam; [second student]; supervisor: [name] — Department of CSE, Shahjalal University of Science and Technology (SUST) |
| Status | Written and audited **before** any model of this study was trained. |
| Amendments | Only through `AMENDMENTS.md`, dated, with a reason (Section 14). |

**How to read the labels in this document**

- **[Convention]** — an established practice, with its source.
- **[Our choice]** — a decision we made for this study. It is a design criterion, not a scientific standard, and another study could reasonably choose differently.
- **[Measured]** — a number we computed from the data or from published results before freezing.
- **[Assumption]** — something we believe but have not verified.

---

## 1. Research question and hypotheses

### 1.1 Background
Zaro (2026, arXiv:2611.00713) showed on corrected CIC-IDS2017 that detection of perturbed known attacks (90.9–99.7% at budgets ≤ 0.2) greatly overstates detection of attack families that were absent from training (mean 22.8–76.2% at 1% FPR). That study evaluated **no defense**, and names defenses such as adversarial training as an open question. In our searches (documented in the project's research log) we found no study that measures how adversarial training changes held-out-family detection in NIDS. **This is a search-based absence, not proof that no such study exists.**

### 1.2 Primary research question (RQ1)
At a fixed operating point of 1% false-positive rate on benign traffic, does adversarial training (AT) change the detection rate of attack families that were held out of training, compared with (a) the same model trained on clean data and (b) the same model trained with random noise of the same budget?

### 1.3 Supporting questions
- **RQ2 (manipulation check):** Does AT actually raise robustness to a strong white-box attack? If not, RQ1 cannot be interpreted.
- **RQ3:** How does the gap between robust detection and held-out detection change under AT?
- **RQ4:** What does AT cost in clean known-attack detection and in measured false-positive rate?
- **RQ5:** Is the pattern the same for each family, for the smaller AT budget, and for a second architecture (MLP)?

### 1.4 Hypotheses
The literature contains claims in both directions, and none of them is backed by a held-out-family experiment that we could find. So the hypotheses are two-sided:

- **H0 (no meaningful change):** the change in mean held-out detection due to AT lies within ±5 percentage points (pp), both against clean training and against the noise control.
- **H1a (harm):** AT lowers mean held-out detection.
- **H1b (help beyond augmentation):** AT raises mean held-out detection by more than the noise control does.
- **H1c (augmentation effect):** AT and noise both change held-out detection by a similar amount. This would mean the effect comes from adding perturbed data, not from the adversarial direction.

The ±5 pp margin is **[Our choice]**. It is larger than the seed-to-seed standard deviation of Zaro's 1D-CNN four-family mean (1.7 pp **[Measured]** from his published results) and smaller than any between-model difference he reports.

**Known asymmetry [Measured]:** in Zaro's published results for the clean 1D-CNN, held-out DDoS is detected at 100% in all 5 seeds, and held-out BruteForce at 0%. So, for this model, a fall in the mean can come mainly from DDoS, and a rise only from DoS, PortScan and BruteForce. Per-family results are therefore always reported next to the mean.

## 2. Contributions and expected outcomes

1. A controlled, pre-registered measurement of AT's effect on held-out-family detection in neural NIDS on corrected data.
2. A matched noise control that separates the effect of the adversarial direction from the effect of any augmentation.
3. A re-test of Zaro's robustness numbers with a stronger attack (random start, restarts, projection at every step, plus a black-box check).
4. Open code, configuration and per-seed results.

**Every outcome is reportable.** A positive, negative or equivalence result answers RQ1. A wide interval is reported as **inconclusive**, not as "no effect". A failed manipulation check (AT gives no robustness) is itself a finding about this data and these models.

**We do not claim** a new defense, a first adaptive-attack study, or results beyond feature-space attacks.

## 3. Dataset

### 3.1 Version and integrity **[Measured]**
Improved CIC-IDS2017 (Engelen et al., 2021; Liu et al., IEEE CNS 2022), distributed by imec-DistriNet as `CICIDS2017_improved.zip`. The data files are **not** in this repository.

| File | Bytes | SHA-256 |
| --- | --- | --- |
| CICIDS2017_improved.zip | 343,549,013 | 97fdb91d339e2d8cf5627f981b831e5e7e400b981c58181c451a38fd03c48883 |
| friday.csv | 285,188,226 | ebd499e6f23bd59f9cb81bec28178491b02b925fa5640a24215c9437d79482d0 |
| monday.csv | 207,875,155 | 51fe5dc962626efb4ae70dce0303072fb780da0932822b651202ee9c2fbc1aff |
| thursday.csv | 189,519,159 | 78a4d11eaf473d099e30e71ddb01e0f38218e844c0a9cdd36602145d674af482 |
| tuesday.csv | 178,397,720 | e2a0a5b631dfc6b455cc9f9a88b944110637d70a7f74171473925f76f38b6b0c |
| wednesday.csv | 291,290,505 | bf46c5f3c792e8817381f724511229569606918eaf07ac986d7a2592b6341bc2 |

The notebook refuses to run if any checksum differs.

**Licence:** we found no explicit licence text for the improved release. We cite the original dataset (Sharafaldin et al., 2018) and both correction papers, and we do not redistribute the files. **[Unresolved]**

### 3.2 Preprocessing (identical to Zaro's published code) **[Convention: Zaro 2026 pipeline]**
1. Drop identifier columns: `id`, `Flow ID`, `Src IP`, `Src Port`, `Dst IP`, `Dst Port`, `Timestamp`, `Attempted Category`.
2. Map labels to families (3.3).
3. Convert to numbers. Treat ±inf as missing and drop rows with any missing feature.
4. Drop exact duplicates of (features + family).
5. Drop feature vectors that appear with more than one family (label conflicts).
6. Drop constant columns.

**Expected counts [Measured on our copy, and identical to Zaro's Table I]:**

| Step | Rows |
| --- | --- |
| Raw | 2,099,976 |
| After step 3 | 2,099,971 |
| After step 4 | 1,715,225 |
| After step 5 | 1,715,197 (28 removed: 14 benign, 14 port-scan) |

- **Features:** 82.
- **Families:** Benign 1,432,904; DoS 171,634; DDoS 95,144; PortScan 7,695; BruteForce 6,933; Botnet 736; WebAttack 104; Infiltration 36; Heartbleed 11.

The notebook asserts these exact counts.

### 3.3 Attack-family grouping (Zaro's rule, applied in this order)

| Raw labels | Family |
| --- | --- |
| BENIGN, any `… - Attempted` | Benign |
| DoS Hulk, GoldenEye, Slowloris, Slowhttptest | DoS |
| DDoS | DDoS |
| Portscan, Infiltration - Portscan | PortScan |
| FTP-Patator, SSH-Patator | BruteForce |
| Web Attack – Brute Force, XSS, SQL Injection | WebAttack |
| Botnet | Botnet |
| Infiltration | Infiltration (excluded) |
| Heartbleed | Heartbleed (excluded) |

### 3.4 Three data issues and how they affect interpretation

**(a) PortScan is mostly internal infiltration scanning [Measured].**
- After cleaning, 6,026 of the 7,695 PortScan flows (78%) are Thursday "Infiltration - Portscan" flows: scans run from an infected internal host. Only 1,669 (22%) come from Friday's external port scan.
- **Decision [Our choice]:** keep Zaro's grouping. It is defensible by behaviour (both are scans), and it keeps our clean results directly comparable with his.
- **Safeguard:** the two sources are always held out **together**, so a PortScan fold never trains on one kind of scan and tests on the other.
- **Interpretation:** "held-out PortScan" mainly means internal scanning. For every PortScan result we report detection separately by raw label. This needs no extra training.

**(b) About 97% of raw port-scan flows are exact duplicates [Measured].**
- 230,833 raw PortScan flows reduce to 7,695 unique ones (3.3% kept). One feature vector alone occurs 8,160 times. All other attack families keep 100% of their rows; benign keeps 89.9%.
- **Decision [Convention: Engelen et al. 2021; Zaro 2026]:** de-duplicate before splitting.
- **Why it matters:** without this step, identical copies would sit in both training and test sets. Port-scan results would then measure memorisation, not detection.
- **Interpretation:** detection rates are measured per **unique** feature vector, not per real-world flow. A detector that misses one very frequent scan vector misses far more real traffic than the reported rate suggests. We state this in the thesis.

**(c) The 11,979 "Attempted" flows are counted as benign [Measured / Convention].**
- These flows belong to an attack run but carry no malicious payload (for example, a handshake with no data). The dataset authors advise against treating them as attacks. We have seen this advice reported by Zaro and by third-party documentation, but have not read it on the authors' own page.
- After cleaning, 9,091 remain and form 0.63% of the benign class (9,091 of 1,432,904). Their sources: Slowhttptest 3,368; Slowloris 1,844; Web brute force 1,292; Botnet 1,198; XSS 655; Hulk 580; GoldenEye 80; Infiltration 30; SSH 27; FTP 12; SQL injection 5.
- None of them shares a feature vector with any attack flow **[Measured]**.
- **Why it matters:** these flows enter the benign validation set that sets the 1% threshold, and the benign test set that measures FPR. If detectors score them high, part of the measured "false-positive rate" is really attack-adjacent traffic.
- **Safeguard:** we report FPR separately on true-benign and Attempted flows. Neither the threshold rule nor the primary metric is changed.

### 3.5 Exclusions [Convention: Zaro 2026]
- Infiltration (36 flows) and Heartbleed (11 flows) are excluded from both training and testing, because a family needs at least 50 flows to be used.
- Botnet and WebAttack are trained on and held out, but **excluded from the primary mean**. After the 70/30 split they have about 221 and 32 test flows, and in Zaro's results including them raises the seed standard deviation of the 1D-CNN mean from 1.7 to 8.3 pp **[Measured]**.

## 4. Models and their roles

| Model | Role | Specification **[Convention: Zaro 2026 code]** |
| --- | --- | --- |
| 1D-CNN | **Primary** | Conv1d(1→32, k3) – ReLU – Conv1d(32→64, k3) – ReLU – AdaptiveMaxPool(8) – Linear(512→128) – ReLU – Linear(128→1) |
| MLP | Secondary (replication across architectures) | Linear(d→256) – ReLU – Dropout 0.1 – Linear(256→256) – ReLU – Linear(256→1) |
| Random Forest | Undefended reference, clean only | 100 trees, min_samples_leaf 2, class_weight balanced |

- **Why the 1D-CNN is primary [Our choice]:** Zaro published per-seed results for it, which gives us an external reproduction check.
- **Why the MLP is included:** it is the simplest differentiable model and continues our earlier DNN line.
- **Why no other models:** XGBoost and FT-Transformer would add compute without adding an answer to RQ1. AT for tree models needs different methods and is out of scope.

## 5. Training variants

All neural models use the same settings **[Convention: Zaro 2026]**: input in "z-space" (signed-log transform, then standardisation fitted on the training fold), Adam with learning rate 1e-3, batch size 512, 10 epochs, BCEWithLogits loss with positive-class weight = n_benign / n_attack, and no early stopping.

| Variant | What changes during training |
| --- | --- |
| `clean` | Nothing. |
| `noise-ε` (ε ∈ {0.2, 0.5}) | In every batch, each attack row is chosen with probability ρ = 0.5 and replaced by z + ε·s, where s is a random ±1 sign on each attacker-controllable feature. The result is then projected to valid values (Section 7.2). |
| `AT-ε` (ε ∈ {0.2, 0.5}) | The same rows, chosen with the same random stream, are replaced by a PGD example: random start, K = 10 steps, step size α = 2.5ε/K, projection at every step. The model is in eval mode while examples are generated. |

- **Only attack rows are perturbed** **[Convention for evasion threat models in NIDS]**: the attacker controls malicious flows, not benign ones.
- **The primary AT budget is ε = 0.5 [Our choice, justified by Measured data].** Zaro's clean 1D-CNN already keeps 98.0% robust detection at ε = 0.1 and 91.1% at ε = 0.2, so a smaller budget leaves almost no room for AT to work.
- **ε = 0.2 is secondary.** It is the more realistic budget.
- **What ε means:** ε is in standardised signed-log units, not raw units. The thesis will report the multiplicative change in raw feature values that each ε implies, using Zaro's `eps_scale` diagnostic.
- **ρ = 0.5 [Our choice]**, as a common default for mixed clean/adversarial batches. Debicha et al. (2021) found no direct link between this ratio and robustness, and we do not tune it.
- **Matched randomness:** within a seed, all variants use the same data sample, the same initial weights (`torch.manual_seed(seed)`) and the same batch order. Only the perturbation differs.

## 6. Splits and leakage safeguards

### 6.1 Splits **[Convention: Zaro 2026]**
For each seed:
- Each family is shuffled with that seed and split 70/30 into a training pool and a test pool.
- **Training sample:** 100,000 benign flows, of which the first 20% (20,000) are kept aside as **benign validation**, used only to set the threshold. Plus up to 15,000 flows per attack family.
- **Test sample:** 40,000 benign flows plus up to 5,000 per attack family.
- These samples are drawn once per seed and reused across all folds and variants, which makes the comparisons paired.

### 6.2 Folds
- **All-known fold:** trained on all six usable families. Used for known-attack detection and robustness.
- **Held-out fold f** (for each f in DoS, DDoS, PortScan, BruteForce, Botnet, WebAttack): trained without f; scored on f's test flows and on benign test flows.

### 6.3 Safeguards (each one checked by an assertion in code)
1. The held-out family appears in no array used for training, scaling, valid-range bounds, triplet or relation fitting, AT or noise generation, or the transfer-attack surrogate.
2. The threshold is computed only from benign-validation scores. Benign-validation, benign-test and benign-training rows are disjoint, checked by index.
3. Training and test pools are disjoint, checked by row index.
4. No hyper-parameter, epoch count, budget or threshold is chosen using any test score. Everything in this plan is fixed.
5. **During the pilot, AT and noise models are not scored on held-out families.** The main outcome stays unseen until the full run.
6. **Disclosed, not a leak:** de-duplication, label-conflict removal and constant-column removal use the whole dataset before splitting, as in Zaro's pipeline. They use no family-specific test information.
7. **Known limitation:** a random flow-level split can put flows of one session on both sides. This mainly inflates known-attack results, not held-out ones. Sensitivity check: Zaro's temporal split option, on 1 seed, for the clean and AT-0.5 1D-CNN only.

## 7. Threat model and attacks

### 7.1 Threat model
- **Goal:** evasion. Make malicious flows score below the detection threshold.
- **Knowledge:** white-box, meaning full access to the model's gradients, including the AT model. This is adaptive to the defense **[Convention: Carlini et al., 2019; Tramèr et al., 2020]**.
- **Capability:** change only the 42 attacker-controllable features (forward-direction, timing and flow-level size/rate features, by Zaro's `modifiable()` rule). The notebook asserts the count is 42.
- **Budget:** L∞ distance ≤ ε in z-space.
- **Scope:** feature-space attacks only. We do not claim that the perturbed flows could be produced as real packets.

### 7.2 Valid-value projection
Applied after every PGD step and to every noise or adversarial training example, in raw feature space:
1. Clip each feature to the minimum and maximum of the training fold.
2. Round integer-valued features.
3. Re-order each (min, mean, max) triplet so that min ≤ mean ≤ max (8 triplets).

Zaro applies this projection only once, at the end of the attack. We apply it at every step **[Our choice]**, so that the attack optimises the point it actually returns. Derived-feature identities (for example, bytes per second) are **not** enforced. We report the percentage of perturbed flows violating each identity by more than 1%, as Zaro does.

### 7.3 Attacks used for evaluation
Each attack is run on the all-known model of each variant. Inputs are the test flows of the four primary families plus Botnet and WebAttack.
- **A1, Zaro's attack** (for comparability): 10 steps, step ε/4, no random start, projection only at the end.
- **A2, strong PGD** **[Convention: Madry et al., 2018]**: uniform random start in the ε-box, 50 steps, step α = 2.5ε/50, 5 restarts, projection at every step. The loss is the attack logit (lower is better for the attacker). For each flow, the restart with the lowest final score is kept.
- **A3, SimBA-style black-box search** **[Convention: Guo et al., 2019; Zaro 2026]**: up to 500 flows per family, two passes over the controllable features, trying ±ε on each and keeping a change only if it lowers the score.
- **Budgets:** ε ∈ {0.05, 0.1, 0.2, 0.5}, plus {1.0, 2.0} for the gradient-masking check only.
- **Worst-case robust detection** **[Convention, in the spirit of Croce & Hein, 2020]**: a flow counts as detected under attack only if it stays above the threshold under every attack that was run on it.

## 8. Metrics

### 8.1 Operating point (applied identically to every model, variant, fold and seed)
1. The score for neural models is the raw output **logit** **[Our choice]**. Zaro uses the sigmoid of the logit, which ranks flows the same way, but in float32 the sigmoid rounds to exactly 1.0 for large logits and creates ties. Random Forest uses the predicted probability.
2. Threshold: t = `numpy.quantile(benign_validation_scores, 0.99)` with the default linear interpolation, over the 20,000 benign-validation flows.
3. A flow is flagged if its score ≥ t.
4. **Measured FPR** is the share of the 40,000 benign test flows flagged. It is always reported, overall and separately for true-benign and Attempted flows.

The 1% target is **[Our choice]**, matching Zaro for comparability. Evaluating at a fixed low false-positive rate is recommended practice for security detectors **[Convention: Arp et al., 2022, "Dos and Don'ts of Machine Learning in Computer Security"]**; the exact value 1% is not a standard.

### 8.2 Primary metric
**U** = the mean over DoS, DDoS, PortScan and BruteForce of the held-out detection rate of the 1D-CNN. One value per variant per seed.

### 8.3 Secondary metrics
- Held-out detection per family (with PortScan also split by raw label), and for Botnet and WebAttack (descriptive only).
- **K:** known-family detection on the all-known fold.
- **R(ε):** worst-case robust detection on the all-known fold, by attack and by ε.
- **Gap(ε) = R(ε) − U** at ε = 0.2 (comparable with Zaro) and ε = 0.5. Note: R comes from the all-known model and U from the held-out models, as in Zaro's design.
- Measured FPR.
- AUROC (supplementary only).
- Rate of derived-feature identity violations.
- All of the above for the MLP (secondary) and for clean RF (reference).

## 9. Seeds and statistical analysis

- **Unit of analysis:** the seed. Flows within a seed are not independent replicates, so flow-level tests are exploratory only.
- **Seeds:** 0–4, the same as Zaro, so the clean reproduction can be compared seed by seed.
- **Primary contrasts (1D-CNN, budget 0.5), each a paired per-seed difference in U:**
  - C1 = AT-0.5 − clean
  - C2 = AT-0.5 − noise-0.5
  - C3 = noise-0.5 − clean
- **Tests:**
  - Difference tests: two-sided paired t-test (df = n − 1), with a Holm correction across C1–C3 **[Convention: Holm, 1979]**.
  - Intervals: 95% t-confidence intervals.
  - Equivalence: two one-sided tests (TOST) with a ±5 pp margin, using the 90% confidence interval **[Convention: Lakens, 2017; margin is Our choice]**.
- **Decision rules [Our choice]:**

| Conclusion | Required evidence |
| --- | --- |
| AT changes held-out detection beyond augmentation | C1 and C2 both significant after Holm, in the same direction |
| Augmentation effect, not specific to AT | C1 and C3 significant, and C2 equivalent within ±5 pp |
| No meaningful effect | C1 and C2 both equivalent within ±5 pp |
| Otherwise | **Inconclusive** — report the intervals |

- **Seed extension rule (fixed now) [Our choice]:**
  - **Trigger:** after seeds 0–4, the 95% CI half-width of C1 or C2 is above 5 pp.
  - **Action:** run seeds 5–9 for the 1D-CNN only, then analyse all 10 seeds.
  - **Why this is allowed:** the rule depends only on the spread of the results, not on their direction, and it is applied once.
- **Secondary analyses:** the same contrasts at ε = 0.2, the same analysis for the MLP, and per-family differences. They are reported with intervals and labelled secondary; they get no separate confirmatory claims.
- **Relationship (RQ3):** across variants and seeds, the Spearman correlation between R(0.5) and U, as a description only, given the small n. Also the change in Gap.

## 10. Pilot and go/no-go gates

### 10.1 Pilot design
- **Run:** seed 0, 1D-CNN.
- **All-known fold:** all five variants, evaluated for clean detection, FPR and the attacks.
- **Held-out folds:** the clean model on all six, for reproduction only.
- **Not run in the pilot:** held-out scoring of the AT and noise models.

### 10.2 Gates (all fixed now; none may be changed after seeing pilot results)

| # | Gate | Pass criterion | Kind |
| --- | --- | --- | --- |
| G0 | Integrity and leakage | All checksums, counts (3.2) and assertions (6.3) pass; 42 controllable features; projection outputs inside bounds, integer where required, triplets ordered | Software and data check |
| G1 | Reproduction | Clean 1D-CNN known-family detection within 1 pp of Zaro's seed 0 (0.9996); held-out detection per family within 5 pp of Zaro's seed 0 (DoS 0.0244, DDoS 1.0000, PortScan 0.0567, BruteForce 0.0000) | Engineering target [Our choice] |
| G2 | Attack strength | On the clean model: detection under A2 alone ≤ detection under A1 + 0.5 pp at every ε (our attack is at least as strong as Zaro's); doubling A2 to 100 steps and 10 restarts changes A2 detection at ε 0.5 by < 2 pp; worst-case R(0.5) < 30% | Engineering target [Our choice; checklist from Carlini et al., 2019] |
| G3 | Manipulation | R(0.5) of AT-0.5 exceeds R(0.5) of clean **and** of noise-0.5 by ≥ 20 pp each | Design criterion [Our choice] |
| G4 | Gradient masking | On AT-0.5: A3 does not reach detection more than 5 pp below A2 at ε 0.2 and 0.5; at ε = 2.0, A2 detection < 10% | Engineering target [Our choice; based on Athalye et al., 2018; Carlini et al., 2019] |
| G5 | Clean cost | AT-0.5 known-family detection within 5 pp of clean, and measured FPR within 0.5–2.0% for every variant | Usefulness bound [Our choice] |
| G6 | Compute | Pilot time × (full plan ÷ pilot) ≤ 15 T4 GPU-hours | Practical limit [Our choice] |

**Note on G1:** small GPU and library differences can move results, so the tolerances are engineering margins, not exact-replication tests.

### 10.3 What happens when a gate fails
The notebook distinguishes three outcomes: **ERROR** (an exception, a checksum mismatch or a failed assertion, meaning a software or data problem), **GATE-FAIL** (the code ran correctly but a criterion was missed) and **PASS**.

| Gate | Action if it fails |
| --- | --- |
| G0 | Stop. Fix the code or data. Nothing else may run until G0 passes. |
| G1 | Diagnose: library versions, GPU nondeterminism, differences from Zaro's code. If the cause is a version difference that does not change meaning, record it as an amendment and continue. Otherwise fix the code. |
| G2 | Strengthen the attack (more restarts, or a constraint-aware attack such as CAPGD; Simonetto et al., 2024) and record it as an amendment. Do not weaken the criterion. |
| G3 | Check the AT loop for bugs first. Then try **one** pre-specified alternative: AT budget 1.0. If G3 still fails, the main question cannot be answered on this data. That is reported as the main finding, and the thesis narrows to it. |
| G4 | Report gradient-based robustness as unreliable and use A3 as the robustness measure. Note it as a limitation. |
| G5 | Record the cost as a result. If AT-0.5 loses more than 15 pp of known-family detection, AT-0.2 becomes the primary AT variant. This contingency is decided now, before any result. |
| G6 | Cut scope in this order: MLP to 3 seeds; AT training steps K from 10 to 5; drop the temporal sensitivity check. |

## 11. Compute and reproducibility

- **Full plan:**
  - 1D-CNN and MLP: 7 folds × 5 variants × 5 seeds = 175 trainings per model, 70 of them AT.
  - RF: 7 folds × 5 seeds = 35 trainings.
  - Plus the attacks and the temporal check.
- **Estimate [Assumption]:** about 6–16 T4 GPU-hours. The measured reference is Zaro's 76 minutes on a Colab T4 for his whole run, which had no AT. AT with K = 10 costs roughly 11 times a clean training. The pilot replaces this estimate with a measurement (G6).
- **Reproducibility requirements:**
  - Code: a vendored copy of Zaro's `experiment.py` (SHA-256 `8c4127b3c9601edc1662b3f44a63f798816e0fe15673b58676a20fffb32fc53d`, MIT licence), with our additions in separate files.
  - Seeds set for `numpy`, `torch` and Python. cuDNN set to deterministic mode with benchmarking off.
  - Recorded with every run: library versions, GPU model, data checksums and the plan version.
  - Saved to Google Drive: configuration JSON, per-run metrics CSV, logs and model checkpoints. Runs can resume after a Colab disconnect.
  - Comparison file: Zaro's published per-seed results (SHA-256 `276169f01dc2955d09d73b785408e38de550496f69c37b56c7a64c24a2f127ed`).
- **Workload:** about 12–14 weeks for two students, as in the project roadmap.

## 12. Assumptions and unresolved items

1. The licence of the improved CIC-IDS2017 release is unconfirmed (3.1).
2. The advice to treat Attempted flows as benign was seen through secondary sources, not on the dataset authors' page.
3. The compute estimate is unmeasured until the pilot (11).
4. GPU nondeterminism may make exact per-seed reproduction impossible; G1's tolerances allow for this.
5. Free-tier Colab GPU availability varies and is not guaranteed.
6. The novelty of RQ1 rests on a search-based absence. The search will be repeated before the main run, and any new paper will be added to `AMENDMENTS.md` with its effect on the claims.
7. Names of the second student and the supervisor are to be added. This is not a methodological change.

## 13. Pre-freeze audit (what the review changed)

Before freezing, we checked the draft against seven questions. Each finding below changed the plan.

| Question | Finding | Change made |
| --- | --- | --- |
| Is RQ1 directly answerable? | Yes, but the planned mean hides that DDoS is at the ceiling and BruteForce at the floor for the clean 1D-CNN | Per-family reporting made mandatory; asymmetry stated in 1.4 |
| Do the baselines isolate AT? | The draft had one noise budget but two AT budgets, so AT-0.2 had no matched control | Noise control added at **each** AT budget; same rows, same random stream, same projection |
| Is the noise control fair? | Random-sign noise sits on the corners of the ε-box, as do PGD points that use sign steps, so the perturbation sizes match. The remaining difference is the direction, which is the intended contrast | Kept; reasoning stated in 5 |
| Is PGD suitable for tabular flows? | Projecting only at the end means the attack optimises a different point from the one it returns. TabularBench found plain gradient attacks can be weak under feature constraints | Projection at every step; random start and restarts; per-flow worst case over three attacks; black-box check; CAPGD as the pre-specified fallback |
| Leakage and test-set tuning? | The pilot could have revealed the main outcome | AT and noise models are not scored on held-out families in the pilot; all thresholds fixed here |
| Does the statistical design support the conclusions? | Flow-level McNemar tests treat flows as independent (pseudo-replication); "no difference" was not a formal test | Seed as the unit; Holm across three contrasts; TOST for equivalence; "inconclusive" defined; seed extension rule fixed |
| Metric artefacts? | Sigmoid scores saturate at 1.0 in float32, creating ties at the 1% threshold | Logit used as the score; measured FPR always reported |
| Can every gate actually fail? | Gate G2 compared the worst case (which includes Zaro's attack A1) with A1 itself, so it could never fail | G2 now compares our strong attack A2 alone with A1 |
| Feasible for two students on Colab? | AT trainings dominate compute; Colab sessions disconnect | Checkpointing and resume; G6 with a fixed scope-cut order |

## 14. Amendment policy

- After the freeze, any change goes in `AMENDMENTS.md` with the date, what changed, why, whether any result had been seen, and which conclusions it affects.
- A frozen threshold is never changed because a result was disappointing.
- If a methodological flaw is discovered, it is documented first, a correction is proposed, and both the original and the corrected analyses are reported.

## 15. References

- Arp, D. et al. (2022). Dos and Don'ts of Machine Learning in Computer Security. USENIX Security.
- Athalye, A., Carlini, N., Wagner, D. (2018). Obfuscated Gradients Give a False Sense of Security. ICML.
- Carlini, N. et al. (2019). On Evaluating Adversarial Robustness. arXiv:1902.06705.
- Croce, F., Hein, M. (2020). Reliable evaluation of adversarial robustness with an ensemble of diverse parameter-free attacks. ICML.
- Debicha, I., Debatty, T., Dricot, J.-M., Mees, W. (2021). Adversarial Training for Deep Learning-based Intrusion Detection Systems. arXiv:2104.09852.
- Engelen, G., Rimmer, V., Joosen, W. (2021). Troubleshooting an Intrusion Detection Dataset: the CICIDS2017 Case Study. IEEE SPW.
- Guo, C. et al. (2019). Simple Black-box Adversarial Attacks. ICML.
- Holm, S. (1979). A Simple Sequentially Rejective Multiple Test Procedure. Scandinavian Journal of Statistics.
- Lakens, D. (2017). Equivalence Tests. Social Psychological and Personality Science.
- Liu, L., Engelen, G., Lynar, T., Essam, D., Joosen, W. (2022). Error Prevalence in NIDS Datasets: A Case Study on CIC-IDS-2017 and CSE-CIC-IDS-2018. IEEE CNS.
- Madry, A. et al. (2018). Towards Deep Learning Models Resistant to Adversarial Attacks. ICLR.
- Sharafaldin, I., Lashkari, A. H., Ghorbani, A. A. (2018). Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization. ICISSP.
- Simonetto, T. et al. (2024). Constrained Adaptive Attack: Effective Adversarial Attack Against Deep Neural Networks for Tabular Data. arXiv:2406.00775.
- Simonetto, T., Ghamizi, S., Cordy, M. (2024). TabularBench: Benchmarking Adversarial Robustness for Tabular Deep Learning in Real-world Use-cases. arXiv:2408.07579.
- Tramèr, F. et al. (2020). On Adaptive Attacks to Adversarial Example Defenses. NeurIPS.
- Zaro, A. (2026). Adversarial Robustness Is Not Zero-Day Generalization. arXiv:2611.00713. Code: github.com/abdulhamid-zaro/robustness-vs-zeroday-nids (MIT).
