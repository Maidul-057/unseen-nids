"""Checks the frozen statistics against independent references (no study data)."""
import os, sys
import numpy as np
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import analysis as A

rng = np.random.default_rng(1)
a, b = rng.normal(50, 5, 10), rng.normal(47, 5, 10)
r = A.paired(a, b)
ref = stats.ttest_rel(a, b)
assert abs(r["p"] - ref.pvalue) < 1e-12, (r["p"], ref.pvalue)
d = a - b; se = d.std(ddof=1) / np.sqrt(10)
assert abs(r["ci95"][0] - (d.mean() - stats.t.ppf(.975, 9) * se)) < 1e-12
assert abs(r["ci90"][1] - (d.mean() + stats.t.ppf(.95, 9) * se)) < 1e-12
# TOST: equivalent iff both one-sided tests reject at 5% <=> 90% CI inside (-5, 5)
for shift in (0.0, 4.0, 6.0):
    rr = A.paired(a, a - shift + rng.normal(0, 1, 10))
    lo = stats.ttest_1samp(np.array(rr["diffs"]) + 5, 0, alternative="greater").pvalue
    hi = stats.ttest_1samp(np.array(rr["diffs"]) - 5, 0, alternative="less").pvalue
    assert rr["equivalent_tost"] == (max(lo, hi) < 0.05), (shift, rr["ci90"], lo, hi)
# Holm, hand example: p = (0.01, 0.04, 0.03) -> sorted 0.01*3=0.03, 0.03*2=0.06, max(0.06, 0.04*1)=0.06
assert np.allclose(A.holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
assert np.allclose(A.holm([0.2, 0.01, 0.5]), [0.4, 0.03, 0.5])
# decision table
mk = lambda m, sig, eq: {"mean": m, "significant_holm": sig, "equivalent_tost": eq}
c = lambda c1, c2, c3: {"contrasts": {"C1 (AT - clean)": c1, "C2 (AT - noise)": c2, "C3 (noise - clean)": c3}}
assert A.decide(c(mk(5, True, False), mk(4, True, False), mk(1, False, True))) == "AT changes held-out detection beyond augmentation"
assert A.decide(c(mk(5, True, False), mk(-4, True, False), mk(9, True, False))) != "AT changes held-out detection beyond augmentation"
assert A.decide(c(mk(5, True, False), mk(0.5, False, True), mk(4.5, True, False))) == "Augmentation effect, not specific to AT"
assert A.decide(c(mk(0.3, False, True), mk(0.1, False, True), mk(0.2, False, True))) == "No meaningful effect"
assert A.decide(c(mk(3, False, False), mk(1, False, True), mk(2, False, False))) == "Inconclusive"
print("statistics tests passed")
