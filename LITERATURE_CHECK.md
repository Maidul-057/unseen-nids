# Pre-publication literature check (2026-12-05)

*Updated by Amendment 3 (2026-12-05): the GT-CSAT row and the novelty notes.*

Supporting document for Amendment 2 (A2.1). The question checked is RQ1: at a fixed benign operating point, does adversarial training change detection of attack families held out of training, compared with clean training and a matched noise control?

**How each paper was read:**
- **Full text:** we read the whole paper.
- **Partial:** we saw only part of the page through a web tool.
- **Abstract:** we saw only the abstract or a snippet.

## Comparison matrix

| Paper | Read | Exact question | Dataset (release) | AT? | Noise or augmentation? | Unseen attack families? | Fixed benign FPR? | Relation to RQ1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Zaro 2026, arXiv:2611.00713 | Full text + code | Does robustness to perturbed known attacks predict leave-one-family-out detection? | **Improved CIC-IDS2017** (our release); CSE-CIC-IDS2018 | No | Random-noise scenario at test time only | Yes (6 families) | Yes (1%, from benign validation) | **Foundation.** Names AT as an open next step |
| Alsaadi et al. 2026, *Technologies* 14:647 | Full text | Are fixed perturbation budgets comparable across NIDS datasets? Proposes dataset-calibrated budgets and a validity test | **Original** CICIDS2017 (original feature names, no timestamp column, 10.9% duplicates), TON_IoT, UNSW-NB15 | No | No | Not as a protocol; one whole-day-holdout observation for RF | No (attack success rate) | **Adjacent:** threat model and budgets (used in A2.2) |
| Peppes et al. 2026, *Appl. Sci.* 16:10178 | Full text | Does an LLM evade a tabular NIDS? Does GAN augmentation help a multimodal detector? | Engelen et al.'s **2021 corrected redistribution** (2,100,814 flows, 84 attributes): **not** our release. Attempted flows dropped; no de-duplication | No | **GAN augmentation** | **Yes, one family (PortScan)** | Yes (0.1/1/5% of benign test traffic, i.e. a test-set threshold) and a validation-calibrated point | **Closest structural overlap:** augmentation × held-out family × fixed FPR × 5 seeds. Not AT, no direction control, one family, different release. Result: no detectable effect, and held-out detection varied from 0.76% to 53.3% across seeds |
| Younas 2026, *J. Comput. Virol. Hack. Tech.* 23:4 | Full text | Can open-world conformal abstention detect zero-day families under an FPR budget? | **Original** CIC-IDS2017 (2,830,743 flows); UNSW-NB15 | No | No | Yes (leave-one-family-out) | Yes (1% target; observed 1.62% for its method) | **Adjacent:** open-set alternative; shows target and observed FPR differ |
| Ahamed et al. 2026, *Front. Comput. Sci.* 8:1834407 | Full text | An integrated evaluation protocol for phishing-URL detectors (robustness, generalisation, explanation stability) | PHIUSIIL, PhishTank (URLs, **not NIDS**) | Yes | Input randomisation | Its "families" are **URL mutation strategies**, not unseen phishing types | No (accuracy-based) | **Adjacent; different meaning of "unseen family".** Finds that AT does not transfer to an unseen *mutation* family |
| Simonetto et al. 2024, NeurIPS (CAPGD/CAA), arXiv:2406.00775 | Full text | A constrained adaptive attack for tabular deep learning | Includes CTU-13 botnet (feature-engineered) | Evaluated against AT | No | No | No | **Method only:** constraint repair at every step, random start; plain gradient attacks were ineffective on CTU |
| He et al. 2026, *ESWA* 301:130491 (TabAttackBench), arXiv:2505.21027 | Full text | How effective and imperceptible are attacks on tabular data? | 11 non-network tabular datasets | No | No | No | No | **Method only:** ℓ∞ attacks succeed more but are less imperceptible than ℓ2 |
| Simonetto et al. 2024 (TabularBench), arXiv:2408.07579 | Full text | Benchmark of AT and augmentation for robust tabular deep learning | 5 datasets incl. CTU-13 | Yes | Yes (generative augmentation) | No (in-distribution and robust accuracy only) | No | **Adjacent:** AT on tabular data, no held-out families |
| GT-CSAT, *Appl. Sci.* 16(8):3944 (Apr 2026) | Our own read: partial. **The authors read it in full** (2026-12-05) | Cost-sensitive, game-theoretic AT to escape the robustness–accuracy trade-off | Cloud Vulnerabilities Dataset, CICIDS-2017 (release not stated in the part we saw), UNSW-NB15 | Yes, against standard AT and an undefended baseline, evaluated with six evasion attacks (FGSM, PGD, C&W, BIM, DeepFool, IDSGAN-style) | No | **No held-out attack-family evaluation** (per the authors' full read) | No (its 5%/2% are training-time cost targets, not an evaluation operating point) | **Adjacent:** AT and robustness–accuracy literature. Its protocol measures robustness to perturbed versions of *known* attack categories, not detection of attack families absent from training, so it does not answer RQ1 |
| AMDS 2026, arXiv:2603.00859 | Full text | Multi-stage ensemble defense | NIDS benchmarks | Baseline | No | "Unseen attack types" means unseen *adversarial algorithms* | No | **Adjacent;** its AT-generalisation claim does not concern traffic families |
| Alhussien et al. 2024, *IEEE TNSM* | Partial (tool summary) | Transfer of constrained attacks; defense by AT | UNSW-NB15, IoT-23 | Yes | No | No ("zero-day" means new evasion variants) | No | **Adjacent** |
| TRUST-IDS 2026, preprints.org | Full text | Shift-aware, robust, explainable NIDS | NSL-KDD, UNSW-NB15 | Augmentation inside a fused system | No | Withheld families used for validation | No (about 12.6% FPR) | **Partial overlap.** Its augmentation ablation reports no novel-type detection |

## Revised assessment of RQ1's novelty

- **Verified:**
  - None of the full texts we read measures how **adversarial training** changes **held-out attack-family** detection in a NIDS at a **fixed benign operating point**.
  - The closest new paper (Peppes et al. 2026) does test whether **training-time augmentation** changes held-out-family detection at fixed FPRs over 5 seeds. But it uses GAN augmentation, a multimodal detector, a single held-out family and a different release of the dataset, and it found no detectable effect amid very large seed-to-seed variation.
- **Consequence for how we frame the contribution:**
  - The general idea that "augmentation might change unseen-family detection" has now been tested once, with a null result.
  - Our contribution is narrower and must be stated that way: the effect of **adversarial (worst-case-direction) training specifically**, separated from undirected augmentation by a matched noise control, across four held-out families, with a check that the robustness manipulation worked, on the improved release.
  - Peppes et al. must be cited as the nearest precedent. Their seed variability supports our per-seed reporting.
- **GT-CSAT:** the authors read it in full and confirmed it has no held-out-family evaluation (2026-12-05). It is classed as adjacent.
- **Still unverified:** any study published after our searches, or not indexed by them, may exist. This remains a **search-based absence, not proof**.
- **Verdict:** RQ1 remains defensible for an undergraduate thesis, as a narrowly framed, controlled study. It should not be described as the first study of augmentation and unseen-family detection.
