# Feature-control audit of the 42 perturbable features (2026-12-05)

*Updated by Amendment 3 (2026-12-05): the threat-model wording section.*

Supporting document for Amendment 2 (A2.2). **It changes no feature set.** It changes how the threat model is described.

## Sources and method

- **CICFlowMeter logic, verified from source code:** `BasicFlow.java` in Engelen's corrected CICFlowMeter fork (github.com/GintsEngelen/CICFlowMeter), the extractor behind the improved CIC-IDS2017 release. We confirmed from the code:
  - **"Forward" packets** are packets whose source equals the source of the flow's **first** packet.
  - **Packet Length Min/Max/Mean/Std/Variance** and **Average Packet Size** are computed over the payload sizes of **all** packets in **both** directions.
  - **Flow IAT** uses gaps between consecutive packets in either direction.
  - **Flow Duration** is the time from the first to the last packet in either direction.
  - **Subflow Fwd** values are forward totals divided by a subflow count. The count increases whenever two consecutive packets, in either direction, are more than 1 s apart.
  - **Forward bulk statistics** need four or more consecutive forward payload packets that are not interrupted by a backward bulk.
  - **Active/Idle** are updated from gaps of more than 1 s between packets in either direction, and also depend on the extractor's activity and flow timeouts.
  - **"Total TCP Flow Time"** is assigned outside `BasicFlow` (as `cumulativeConnectionDuration`). We have **not** verified its definition.
- **Category definitions, verified from full text:** Alsaadi et al. (2026), *Technologies* 14:647.
  - Category 1: features the attacker "can set essentially at will, at negligible cost".
  - Category 2: features the attacker "can move, but not for free", such as volume-tied quantities.
  - Category 3: features "determined outside the attacker's reach", such as statistics over victim-emitted packets or quantities fixed by the protocol.
  - Their rule: the direction of aggregation is the main signal. A minimum or maximum over both directions can be set by whichever party emits the extreme packet; a sum or mean over both directions can be shifted by either party in proportion to its share.
  - **Their full per-feature list is in a private repository.** For CICIDS2017 they publish categories for only 11 features (their Table 11), using the original release's feature names.
- **Assumption:** the attacker is the flow initiator, so "forward" means attacker-emitted. This holds for DoS, DDoS, brute force, web attacks and both kinds of port scan (including the internal infiltration scans), and for botnet flows started by the bots. It may fail for flows the victim initiates.

## Classification

**Labels used below:**
- **Published:** the category was taken from Alsaadi et al., Table 11.
- **Rule:** we applied their stated rule to the verified CICFlowMeter definition.
- **Unresolved:** neither source settles the feature.

| # | Feature | Computed over | Our class | Basis |
| --- | --- | --- | --- | --- |
| 1 | Fwd Header Length | forward header bytes, summed | **Directly controlled** (Cat. 1) | Published (Cat. 1). Note: the sum also scales with the forward packet count. |
| 2 | Total Fwd Packet | forward | Influenced, costly (Cat. 2) | Rule (volume-tied; the paper's own flooding example) |
| 3 | Total Length of Fwd Packet | forward payload | Influenced, costly | Rule (volume-tied) |
| 4 | Fwd Packet Length Max | forward payload | Influenced, costly | Rule |
| 5 | Fwd Packet Length Min | forward payload | Influenced, costly | Rule |
| 6 | Fwd Packet Length Mean | forward payload | Influenced, costly | Rule (the same quantity as Fwd Segment Size Avg) |
| 7 | Fwd Packet Length Std | forward payload | Influenced, costly | Published (Cat. 2) |
| 8 | Fwd Segment Size Avg | forward payload | Influenced, costly | Published (Cat. 2, as "Avg Fwd Segment Size") |
| 9 | Fwd Act Data Pkts | forward packets with payload | Influenced, costly | Rule |
| 10–14 | Fwd IAT Total / Mean / Std / Max / Min | forward timing | Influenced, costly | Rule. The attacker sets its own timing, but for rate-based attacks timing is tied to volume, and TCP pacing partly follows the victim's ACKs |
| 15 | Fwd Packets/s | forward count ÷ flow duration (both directions) | Influenced, **constrained** (mixed) | Rule |
| 16 | Subflow Fwd Packets | forward ÷ subflow count (both directions) | Influenced, constrained (mixed) | Rule |
| 17 | Subflow Fwd Bytes | forward ÷ subflow count (both directions) | Influenced, constrained (mixed) | Published (Cat. 2) |
| 18 | Flow Duration | first to last packet, both directions | Influenced, constrained | Rule. It can be lengthened, but not shortened below the victim's last response |
| 19 | Flow Bytes/s | both directions ÷ duration | Influenced, constrained | Rule |
| 20 | Flow Packets/s | both directions ÷ duration | Influenced, constrained | Rule |
| 21 | Flow IAT Mean | both directions | Influenced, constrained | Published (Cat. 2) |
| 22 | Flow IAT Max | both directions | Influenced, constrained | Published (Cat. 2) |
| 23 | Flow IAT Std | both directions | Influenced, constrained | Rule |
| 24 | Flow IAT Min | both directions | Influenced, constrained | Rule. The attacker can lower it but cannot raise it above the victim's own gaps |
| 25 | Packet Length Max | payload, both directions | Influenced, constrained | Published (Cat. 2, as "Max Packet Length"). It can be raised but not lowered below the victim's largest payload |
| 26 | Packet Length Min | payload, both directions | Influenced, constrained | Rule. It can be lowered but not raised above the victim's smallest payload |
| 27 | Packet Length Mean | payload, both directions | Influenced, constrained | Rule |
| 28 | Packet Length Std | payload, both directions | Influenced, constrained | Published (Cat. 2) |
| 29 | Packet Length Variance | payload, both directions | Influenced, constrained | Rule (Std squared) |
| 30 | Average Packet Size | payload, both directions | Influenced, constrained | Published (Cat. 2) |
| 31–33 | Fwd Bytes/Bulk Avg, Fwd Packet/Bulk Avg, Fwd Bulk Rate Avg | forward bulks, interrupted by backward bulks | **Unresolved** | Whether a bulk exists depends on the victim not interleaving traffic; no published category |
| 34–37 | Active Mean / Std / Max / Min | activity periods, both directions | **Unresolved** | Depends on both parties and on extractor timeouts; no published category |
| 38–41 | Idle Mean / Std / Max / Min | idle periods, both directions, plus flow timeout | **Unresolved** | The same, plus the extractor's flow-timeout parameter |
| 42 | Total TCP Flow Time | assigned outside BasicFlow | **Unresolved** | Definition not verified |

**Summary:**
- 1 directly controlled.
- 13 attacker-emitted, influenced and costly.
- 16 influenced but constrained by the victim's contribution (bidirectional or mixed).
- 12 unresolved.
- 0 victim-only (Category 3).

**One divergence from Zaro.** Alsaadi et al. place `Init_Win_bytes_forward` in Category 1, but Zaro's rule freezes it (`fwd init win bytes`). On that feature Zaro is more conservative.

## What our ε-box does and does not model

- **What it does:** it changes each of the 42 features independently, up or down, by at most ε in standardised signed-log units, inside the feasibility constraints of Amendment 1.
- **(a) No cost:** it ignores the cost of moving Category 2 features. The attack may weaken itself and still count as an evasion.
- **(b) No one-sidedness:** it ignores one-sided feasibility for bidirectional extremes. For example, it may lower Packet Length Max below what the victim's own packets would allow.
- **(c) No derived identities:** relations such as bytes per second are not enforced; their violation rates are reported.
- **(d) Unresolved features:** it moves 12 features whose controllability is unresolved.

## Recommended threat-model wording for the thesis (revised by Amendment 3, 2026-12-05)

Three ideas must be kept apart:

| Idea | Meaning | What we can claim |
| --- | --- | --- |
| **Feature selection** | Which features the perturbation may change: the **Zaro-defined 42-feature modifiable subset**, chosen by a name rule in Zaro's `modifiable()` function | Only that we reuse Zaro's selection, for comparability |
| **Operational attacker control** | Whether a real attacker could move a feature by changing its own packets, and at what cost | Per the audit above: 1 directly controlled, 13 costly, 16 victim-dependent, 12 unresolved. **Not established** for the subset as a whole |
| **Feature-space validity** | Whether a perturbed vector satisfies the constraints we model: ε-ball, training range, integrality, triplet order (Amendment 1) | Guaranteed for those constraints only. Derived-feature identities are not enforced, and packet-level realisability is not checked |

Suggested sentence:

> We perturb the Zaro-defined 42-feature modifiable subset within an L∞ budget in standardised signed-log space, subject to range, integrality and ordering constraints. This is a **feature-space stress test** of the detector. It is not a model of operational attacker capability: by our audit, only 1 of the 42 features is directly attacker-controlled, 13 can be moved only at a cost to the attack, 16 also depend on the victim's traffic, and 12 have unresolved controllability. The perturbed vectors satisfy our feature-space constraints, but we do not show that they can be realised as packet sequences, and ε is not a measure of attacker effort.

**The 12-feature-frozen sensitivity evaluation (Amendment 2, A2.2)** shows only how much the robustness numbers depend on the 12 unresolved features. It is **not** evidence of packet-level feasibility, because the remaining 30 features still include costly and victim-dependent ones.

Words to avoid: "attacker-controllable features" or "initiator-contributed features" (for the whole subset), "realistic attacks", "operational evasion", "feasible adversarial flows".
