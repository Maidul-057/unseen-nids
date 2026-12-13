"""Frozen statistical analysis of the main study (plan v1.0 s8-s9, Amendments 1-4).

Run once, after every primary job is done:  python study/analysis.py <main_output_dir> <validation_gates.json> <out_dir>
It reads only the job files and decides nothing beyond the pre-registered rules:
  * unit of analysis = seed; primary model 1D-CNN; primary budget eps_p (0.5 unless the G5 contingency applied);
  * C1 = AT - clean, C2 = AT - noise, C3 = noise - clean, paired per-seed differences in U (pp);
  * two-sided paired t-test (df = n-1), Holm across C1-C3; 95% t-intervals; TOST +-5 pp with the 90% interval;
  * decision table of v1.0 s9; 10 seeds (0-9), no extension (A3.3);
  * primary robustness metric chosen by the binding seed-10 G4 (A4.6, A2.6); original-A2 analysis reported (A4.5).
Secondary results get intervals and no confirmatory claim (v1.0 s9).
"""
import glob, json, os, sys
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pilot"))
import pilot_lib as P

ALPHA, MARGIN = 0.05, 5.0


def load_jobs(main_dir):
    rows = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(main_dir, "jobs", "*.json")))]
    P.require(rows, f"no job files in {main_dir}/jobs")
    return rows


def u_table(rows):
    """U (pp) per model/variant/seed: mean held-out detection over the four primary families; NaN if a fold is missing."""
    h = pd.DataFrame([{"model": r["model"], "variant": r["variant"], "seed": r["seed"], "fold": r["fold"],
                       "det": 100 * r["heldout_detection"]} for r in rows if r["fold"] != "allknown"])
    piv = h.pivot_table(index=["model", "variant", "seed"], columns="fold", values="det")
    for f in P.PRIMARY_FAMS:
        if f not in piv:
            piv[f] = np.nan
    piv["U"] = piv[P.PRIMARY_FAMS].mean(axis=1, skipna=False)
    return piv.reset_index()


def paired(a, b):
    """Paired per-seed difference a - b (pp): t-test, 95% CI, TOST (+-5 pp, 90% CI)."""
    d = np.asarray(a, float) - np.asarray(b, float)
    n = len(d)
    m, sd = float(d.mean()), float(d.std(ddof=1)) if n > 1 else float("nan")
    se = sd / np.sqrt(n) if n > 1 else float("nan")
    if n < 2:
        return {"n": n, "mean": m}
    if se == 0:                                   # identical differences: the t statistic is undefined
        p = 1.0 if m == 0 else 0.0
        ci95 = ci90 = (m, m)
    else:
        t = m / se
        p = float(2 * stats.t.sf(abs(t), n - 1))
        q95, q90 = stats.t.ppf(0.975, n - 1), stats.t.ppf(0.95, n - 1)
        ci95, ci90 = (m - q95 * se, m + q95 * se), (m - q90 * se, m + q90 * se)
    return {"n": n, "mean": m, "sd": sd, "p": p, "ci95": list(map(float, ci95)), "ci90": list(map(float, ci90)),
            "equivalent_tost": bool(ci90[0] > -MARGIN and ci90[1] < MARGIN), "diffs": d.tolist()}


def holm(ps):
    order = np.argsort(ps)
    adj, run = np.empty(len(ps)), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        adj[i] = run
    return adj.tolist()


def contrasts(U, model, eps, seeds, holm_adjust):
    get = lambda v: U[(U.model == model) & (U.variant == v) & (U.seed.isin(seeds))].set_index("seed")["U"]
    arms = {"clean": get("clean"), "noise": get(f"noise-{eps}"), "AT": get(f"AT-{eps}")}
    common = sorted(set.intersection(*[set(a.dropna().index) for a in arms.values()]))
    out = {"model": model, "eps": eps, "seeds_used": common, "seeds_planned": list(seeds),
           "complete": common == list(seeds),
           "arm_means_pp": {k: float(a.loc[common].mean()) if common else None for k, a in arms.items()}}
    if len(common) < 2:
        out["note"] = "fewer than 2 complete seeds"
        return out
    C = {"C1 (AT - clean)": paired(arms["AT"].loc[common], arms["clean"].loc[common]),
         "C2 (AT - noise)": paired(arms["AT"].loc[common], arms["noise"].loc[common]),
         "C3 (noise - clean)": paired(arms["noise"].loc[common], arms["clean"].loc[common])}
    if holm_adjust:
        adj = holm([C[k]["p"] for k in C])
        for k, a in zip(C, adj):
            C[k]["p_holm"] = a
            C[k]["significant_holm"] = bool(a < ALPHA)
    out["contrasts"] = C
    return out


def decide(c):
    """Decision table of v1.0 s9, applied to the primary contrasts."""
    C1, C2, C3 = (c["contrasts"][k] for k in ("C1 (AT - clean)", "C2 (AT - noise)", "C3 (noise - clean)"))
    if C1["significant_holm"] and C2["significant_holm"] and np.sign(C1["mean"]) == np.sign(C2["mean"]):
        return "AT changes held-out detection beyond augmentation"
    if C1["significant_holm"] and C3["significant_holm"] and C2["equivalent_tost"]:
        return "Augmentation effect, not specific to AT"
    if C1["equivalent_tost"] and C2["equivalent_tost"]:
        return "No meaningful effect"
    return "Inconclusive"


def robustness(rows, main_dir):
    """Per all-known neural (and RF) model: detection under attack, equal-weight mean over the primary families (pp)."""
    out = []
    for r in rows:
        if r["fold"] != "allknown":
            continue
        f = os.path.join(main_dir, "attacks", f"{r['model']}_s{r['seed']}_{r['variant']}_allknown.npz")
        P.require(os.path.exists(f), f"missing attack file {f}")
        A = np.load(f)
        fam, S = A["fam_E"], A["S"]
        pm = lambda d: P.primary_mean_pp(P.family_rates(d, fam))
        pmS = lambda d: P.primary_mean_pp(P.family_rates(d, fam[S]))
        rec = {"model": r["model"], "variant": r["variant"], "seed": r["seed"], "K_pp": r["K_pp"],
               "test_fpr": r["test_fpr"], "auroc": r["auroc"]}
        for e in P.EPS_A3:
            rec[f"A3only_S_{e}"] = pmS(A[f"A3S_{e}"])
        if r["model"] != "rf":
            for e in P.EPS_EVAL:
                rec[f"R12_E_{e}"] = pm(A[f"A1c_{e}"] & A[f"A2_{e}"])
                rec[f"orig_R12_E_{e}"] = pm(A[f"A1c_{e}"] & A[f"A2v1_{e}"])
                for a in ("A1f", "A1c", "A2v1", "A2"):
                    rec[f"{a}_{e}"] = pm(A[f"{a}_{e}"])
            for e in P.EPS_A3:
                rec[f"R123_S_{e}"] = pmS((A[f"A1c_{e}"] & A[f"A2_{e}"])[S] & A[f"A3S_{e}"])
                rec[f"orig_R123_S_{e}"] = pmS((A[f"A1c_{e}"] & A[f"A2v1_{e}"])[S] & A[f"A3S_{e}"])
        out.append(rec)
    return pd.DataFrame(out)


def mean_ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return {"n": int(len(x)), "mean": float(x.mean()) if len(x) else None}
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return {"n": int(len(x)), "mean": float(x.mean()), "ci95": [float(x.mean() - h), float(x.mean() + h)]}


def main(main_dir, val_gates_path, out_dir, eps_p=0.5, primary_seeds=tuple(range(10))):
    os.makedirs(out_dir, exist_ok=True)
    rows = load_jobs(main_dir)
    vg = json.load(open(val_gates_path))
    P.require(vg.get("seed") == 10 and vg.get("binding"), "validation_gates.json must be the binding seed-10 file")
    G = vg["gates"]
    P.require(G["G2"]["status"] == "PASS" and G["G0"]["status"] == "PASS",
              "the binding seed-10 G0/G2 are not PASS: the main study should not have been run (A4.6)")
    rob_metric = "R12_E" if G["G4"]["status"] == "PASS" else "R123_S"
    eps_s = 0.2 if eps_p == 0.5 else 0.5
    U = u_table(rows)
    U.to_csv(os.path.join(out_dir, "U_table.csv"), index=False)
    R = {"plan": P.PLAN_VERSION, "eps_p": eps_p, "primary_robustness_metric": rob_metric,
         "seed10_G4": G["G4"]["status"], "n_job_files": len(rows)}

    # ---- primary (confirmatory)
    prim = contrasts(U, "cnn", eps_p, list(primary_seeds), holm_adjust=True)
    R["primary"] = prim
    R["primary_decision"] = decide(prim) if prim["complete"] else "NOT DECIDED: primary seeds incomplete"

    # ---- secondary (intervals only)
    R["secondary"] = {
        "cnn_other_eps": contrasts(U, "cnn", eps_s, list(range(5)), holm_adjust=False),
        "mlp_eps_p": contrasts(U, "mlp", eps_p, sorted(U[U.model == "mlp"].seed.unique().tolist()), holm_adjust=False),
        "mlp_other_eps": contrasts(U, "mlp", eps_s, sorted(U[U.model == "mlp"].seed.unique().tolist()), holm_adjust=False)}
    # per-family differences (CNN, primary seeds)
    fam = {}
    for f in P.PRIMARY_FAMS:
        g = lambda v: U[(U.model == "cnn") & (U.variant == v) & (U.seed.isin(prim["seeds_used"]))].set_index("seed")[f]
        fam[f] = {"C1": paired(g(f"AT-{eps_p}"), g("clean")), "C2": paired(g(f"AT-{eps_p}"), g(f"noise-{eps_p}")),
                  "C3": paired(g(f"noise-{eps_p}"), g("clean"))}
    R["secondary"]["per_family_cnn"] = fam
    # descriptive held-out families
    desc = {}
    for f in ("Botnet", "WebAttack"):
        for r in rows:
            if r["fold"] == f and r["model"] == "cnn":
                desc.setdefault(f, {}).setdefault(r["variant"], []).append(100 * r["heldout_detection"])
    R["descriptive_botnet_webattack"] = {f: {v: mean_ci(x) for v, x in d.items()} for f, d in desc.items()}

    # ---- known-family detection, FPR, robustness, gap
    rob = robustness(rows, main_dir)
    rob.to_csv(os.path.join(out_dir, "robustness_by_model.csv"), index=False)
    summ = {}
    for (model, v), d in rob.groupby(["model", "variant"]):
        s = {"K_pp": mean_ci(d.K_pp), "test_fpr": mean_ci(d.test_fpr), "auroc": mean_ci(d.auroc)}
        for c in d.columns:
            if c.startswith(("R12_E_", "R123_S_", "orig_", "A3only_", "A1f_", "A1c_", "A2v1_", "A2_")):
                s[c] = mean_ci(d[c])
        summ[f"{model}|{v}"] = s
    R["allknown_summary"] = summ
    gap = {}
    for v in ("clean", f"noise-{eps_p}", f"AT-{eps_p}"):
        uu = U[(U.model == "cnn") & (U.variant == v)].set_index("seed")["U"]
        rr = rob[(rob.model == "cnn") & (rob.variant == v)].set_index("seed")
        for e in (0.2, 0.5):
            col = f"{rob_metric}_{e}"
            s = sorted(set(uu.dropna().index) & set(rr.index))
            gap[f"{v}|eps{e}"] = mean_ci((rr.loc[s, col] - uu.loc[s]).values)
    R["gap_R_minus_U"] = gap
    # RF reference
    R["reference_rf"] = {"U": mean_ci(U[(U.model == "rf")].U), **summ.get("rf|clean", {})}

    with open(os.path.join(out_dir, "analysis.json"), "w") as fh:
        json.dump(R, fh, indent=1, default=str)
    write_report(R, os.path.join(out_dir, "RESULTS.md"))
    return R


def write_report(R, path):
    L = [f"# Main-study results (frozen analysis)\n", f"Plan: {R['plan']}. Primary budget ε_p = {R['eps_p']}. "
         f"Primary robustness metric: {R['primary_robustness_metric']} (seed-10 G4 {R['seed10_G4']}).\n",
         "## Primary analysis (confirmatory): 1D-CNN, seeds 0-9, U in pp\n"]
    p = R["primary"]
    L.append(f"Seeds used: {p['seeds_used']} (complete: {p['complete']}). Arm means: "
             + ", ".join(f"{k} {v:.2f}" for k, v in p["arm_means_pp"].items() if v is not None) + "\n")
    if "contrasts" in p:
        L.append("| Contrast | Mean (pp) | 95% CI | p | p (Holm) | 90% CI | Equivalent ±5 pp |\n|---|---|---|---|---|---|---|")
        for k, c in p["contrasts"].items():
            L.append(f"| {k} | {c['mean']:.2f} | [{c['ci95'][0]:.2f}, {c['ci95'][1]:.2f}] | {c['p']:.4f} | "
                     f"{c['p_holm']:.4f} | [{c['ci90'][0]:.2f}, {c['ci90'][1]:.2f}] | {c['equivalent_tost']} |")
    L.append(f"\n**Decision (v1.0 §9 table): {R['primary_decision']}**\n")
    L.append("## Secondary analyses (intervals only, no confirmatory claim)\n")
    for k, c in R["secondary"].items():
        if k == "per_family_cnn" or "contrasts" not in c:
            continue
        L.append(f"**{k}** (seeds {c['seeds_used']}):")
        for n, cc in c["contrasts"].items():
            L.append(f"- {n}: {cc['mean']:.2f} pp, 95% CI [{cc['ci95'][0]:.2f}, {cc['ci95'][1]:.2f}]")
        L.append("")
    L.append("Gap(ε) = R(ε) − U, 1D-CNN (mean, 95% CI):\n")
    for k, g in R["gap_R_minus_U"].items():
        if "ci95" in g:
            L.append(f"- {k}: {g['mean']:.2f} [{g['ci95'][0]:.2f}, {g['ci95'][1]:.2f}] (n={g['n']})")
    open(path, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], eps_p=float(sys.argv[4]) if len(sys.argv) > 4 else 0.5)
