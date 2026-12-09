# Diagnostic protocol for the pilot G2 GATE-FAIL (written before the diagnostic is run)

Date: 2026-12-09. Status: protocol fixed before any diagnostic result exists.
Plan: v1.0 + Amendments 1-3. Pilot run: code `pilot-v1.1` (commit 2a2a1bb), seed 0, Kaggle T4.

## What failed

G2(i) (Amendment 2, A2.3) requires DR_A2(ε) ≤ DR_A1c(ε) + 0.5 pp for ε ∈ {0.05, 0.1, 0.2, 0.5} on the clean 1D-CNN.
At ε = 0.5: DR_A2 = 31.72 %, DR_A1c = 30.42 % (difference +1.31 pp). G2(ii) passed (|A2×2 − A2| = 0.13 pp) and
G2(iii) passed (DR_A2(2.0) = 0.50 %). G4(b) also failed: A2 at ε = 2.0 leaves 17.14 % detection on AT-0.5 (criterion < 10 %).

The action fixed in v1.0 s10.3 for a G2 failure is: strengthen the attack (more restarts, or a constraint-aware attack)
and record it as an amendment; do not weaken the criterion. G2(ii) already shows that doubling steps and restarts
changes A2 by only 0.13 pp, so more restarts alone are not expected to help.

## Hypothesis (H)

A2 applies the full Amendment-1 projection after every step, including rounding of integer features. Its step
(α = 2.5ε/50 = 0.025 at ε = 0.5) is often too small to move an integer feature to the next integer, so the rounding
returns the iterate to the same point and the attack stalls. A1c takes larger steps (ε/4) in continuous space and
rounds once at the end, so it is not stalled in this way.

## Diagnostic measurements (descriptive only; not gates, not study results)

All on the pilot's seed-0 models (loaded from the pilot output if attached, otherwise retrained with the same code
and checked against the frozen pilot thresholds), the pilot's set E and thresholds, equal-weight mean over DoS, DDoS,
PortScan and BruteForce, in pp.

* D1 Reproduction: A1c and A2 on the clean model, with the pilot's exact generator sequence; compared with the pilot's values.
* D2 Per flow at ε = 0.5 (clean model): counts of flows evaded by A1c but not A2, and the reverse, by family.
* D3 Stalling of A2 (one restart, ε ∈ {0.2, 0.5}): mean share of steps in which the projected raw point changes;
  share of flows that never move after the random start; share of modifiable feature values that are integer-constrained.
* D4 Two constraint-aware variants, defined here before they are run (50 steps, α = 2.5ε/50, random start, 5 restarts):
  * **A2r (relaxed)**: each step keeps z inside the ε-box and inside the continuous raw range [min(lo, x0), max(hi, x0)]
    on the modifiable subset, without rounding or triplet ordering; the full Amendment-1 projection is applied once at the
    end and checked; the restart with the lowest final logit is kept.
  * **A2r-best**: as A2r, but after every step the iterate is fully projected and scored, and the lowest-logit feasible
    point seen over all steps and restarts is kept.
  Both are reported at ε ∈ {0.05, 0.1, 0.2, 0.5, 1.0, 2.0} on the clean model, with G2(i) and G2(iii) recomputed for them,
  and at ε = 2.0 on AT-0.5 (the G4(b) quantity).

## How the result will be used

* If D3 shows substantial stalling and A2r or A2r-best satisfies G2(i) at all four ε, H is supported. Amendment 4 will then
  propose that variant as A2 (choosing A2r-best if both pass, as the stronger by construction), keep every G2/G4 criterion
  unchanged, and require the pilot's G2-G4 to be re-run with the new A2 before the main run.
* If neither variant satisfies G2(i), H is not sufficient. Amendment 4 will then propose a published constraint-aware attack
  (CAPGD; Simonetto et al., 2024) and nothing proceeds until G2 passes.
* Choosing a stronger attack can only lower measured robustness, so it works against, not for, a finding that AT helps.
* The pilot's own results (G0-G6 as computed) stay on record unchanged.
