"""Main study runner (plan v1.0 + Amendments 1-4). Resumable job by job across Kaggle sessions.

Each job = (model, seed, variant, fold). It trains one model on one fold, freezes its threshold on benign validation,
scores the test flows it is allowed to score, and, for the all-known fold of a neural model, runs every attack.
Nothing here decides anything: the frozen statistics are in study/analysis.py.

Scope (v1.0 s4-s9; A1.1; A3.3; A3.4; A4.5; A4.8):
  primary    1D-CNN, seeds 0-9, clean / noise-eps_p / AT-eps_p, folds all-known + DoS, DDoS, PortScan, BruteForce
  descriptive 1D-CNN, seeds 0-4, primary variants, folds Botnet and WebAttack
  secondary  1D-CNN, seeds 0-4, noise / AT at the other eps, all 7 folds
  secondary  MLP, seeds 0..(n_mlp-1), all five variants, all 7 folds
  reference  RF, seeds 0-4, clean, all 7 folds (A3 black-box only for robustness)
  optional   AT-1.0 / noise-1.0 (only if the binding G3 is GATE-FAIL), temporal check, 30-feature sensitivity:
             included only if the binding G6 does not cut them (A3.4). The last two are not implemented here and the
             runner refuses them; if G6 keeps them, they must be implemented and frozen before the main run.
"""
import json, os, time
import numpy as np
import pandas as pd
import pilot_lib as P

FOLDS_PRIMARY = ["allknown"] + P.PRIMARY_FAMS
FOLDS_ALL = ["allknown"] + P.FAMS


def config_from_validation(G):
    """The main-study scope follows mechanically from the binding seed-10 gates (A4.6, A4.8, A3.4)."""
    P.require(G["G0"]["status"] == "PASS" and G["G2"]["status"] == "PASS",
              "binding seed-10 G0/G2 not PASS: the main study may not start (A4.6, A4.7)")
    cuts = G["G6"]["cuts_needed_in_order"]
    P.require(G["G6"]["status"] == "PASS" or G["G6"]["fits_after_cuts"], "G6: the plan does not fit even after all cuts")
    P.require("primary to the A3.3 fallback (planning value 5 seeds)" not in cuts and
              "AT steps K 10 -> 5 (all AT variants)" not in cuts,
              "G6 requires cutting the primary analysis or K: not implemented; needs a decision before the main run")
    return {"eps_p": 0.5,                                   # seed-0 G5 PASS (A4.6)
            "n_mlp_seeds": 3 if "MLP to 3 seeds" in cuts else 5,
            "include_eps1": G["G3"]["status"] == "GATE-FAIL" and "drop AT-1.0" not in cuts,
            "include_temporal": G["G6"]["status"] == "GATE-FAIL" and "drop temporal check" not in cuts
                                or G["G6"]["status"] == "PASS",
            "include_feat30": G["G6"]["status"] == "GATE-FAIL" and "drop 30-feature sensitivity" not in cuts
                              or G["G6"]["status"] == "PASS",
            "g6_cuts": cuts, "seed10_G3": G["G3"]["status"], "seed10_G4": G["G4"]["status"]}


def load_context(repo_dir, zip_path, csv_src, data_dir, out_dir, log):
    """Verified data, Zaro's loader and module, exactly as in the pilot (G0 assertions included)."""
    if zip_path:
        P.prepare_dataset(zip_path, data_dir, log)
    else:
        P.prepare_dataset_from_csvs(csv_src, data_dir, log)
    Z = P.import_zaro(repo_dir, data_dir, os.path.join(out_dir, "zaro_tmp"), log)
    df, feats = P.load_data(Z, data_dir, log)
    return Context(Z, df, feats, log)


def build_jobs(eps_p=0.5, n_mlp_seeds=3, include_eps1=False, include_temporal=False, include_feat30=False,
               primary_seeds=tuple(range(10)), secondary_seeds=tuple(range(5)), **_):
    """The full job list, primary jobs first (so an interrupted study still finishes the primary analysis first)."""
    P.require(eps_p in (0.2, 0.5), "eps_p must be 0.2 or 0.5 (A1.7, A3.4)")
    P.require(not include_temporal and not include_feat30,
              "temporal check and 30-feature sensitivity are not implemented; they are expected to be cut by G6 (A4.8). "
              "If the binding G6 keeps them, implement and freeze them before the main run.")
    eps_s = 0.2 if eps_p == 0.5 else 0.5
    prim = ["clean", f"noise-{eps_p}", f"AT-{eps_p}"]
    sec = [f"noise-{eps_s}", f"AT-{eps_s}"]
    J = []
    add = lambda block, model, seeds, variants, folds: J.extend(
        {"block": block, "model": model, "seed": s, "variant": v, "fold": f} for s in seeds for v in variants for f in folds)
    add("primary", "cnn", primary_seeds, prim, FOLDS_PRIMARY)                     # A3.3 rule 1: seeds 0-9
    add("descriptive", "cnn", secondary_seeds, prim, ["Botnet", "WebAttack"])     # A3.3 rule 2: seeds 0-4
    add("secondary-eps", "cnn", secondary_seeds, sec, FOLDS_ALL)
    add("secondary-mlp", "mlp", list(secondary_seeds)[:n_mlp_seeds], prim + sec, FOLDS_ALL)
    add("reference-rf", "rf", secondary_seeds, ["clean"], FOLDS_ALL)
    if include_eps1:
        add("secondary-eps1", "cnn", secondary_seeds, ["noise-1.0", "AT-1.0"], FOLDS_ALL)
    keys = [job_key(j) for j in J]
    P.require(len(keys) == len(set(keys)), "duplicate jobs")
    return J


def job_key(j):
    return f"{j['model']}_s{j['seed']}_{j['variant']}_{j['fold']}"


class Context:
    """Data and per-seed splits, loaded once per session."""

    def __init__(self, Z, df, feats, log):
        self.Z, self.df, self.feats, self.log = Z, df, feats, log
        self.splits = {}

    def split(self, seed):
        if seed not in self.splits:
            self.splits[seed] = P.make_split(self.Z, self.df, self.feats, seed, self.log)
        return self.splits[seed]


def _rates_fpr(scores_b, thr, raw_b):
    fp = scores_b >= thr
    att = np.char.find(raw_b.astype(str), "Attempted") >= 0
    return {"test_fpr": float(fp.mean()), "test_fpr_true_benign": float(fp[~att].mean()),
            "test_fpr_attempted": float(fp[att].mean()) if att.any() else None, "n_attempted_in_test": int(att.sum())}


def run_job(ctx, j, out_dir, log):
    """Runs one job and writes jobs/<key>.json (and attacks/<key>.npz for attacked models). Returns the result dict."""
    import torch
    Z, feats, seed, model, variant, fold = ctx.Z, ctx.feats, j["seed"], j["model"], j["variant"], j["fold"]
    sp_ = ctx.split(seed)
    held = None if fold == "allknown" else fold
    train_fams = [f for f in P.FAMS if f != held]
    Xtr, ytr = P.fold_training(sp_, train_fams, held=held)              # leakage assertion (v1.0 s6.3 item 1)
    sp = Z.Space(Xtr, feats)                                            # scaling/ranges fitted on this fold only
    proj = P.Projector(sp, Z.DEV)
    X = lambda d: d[feats].to_numpy(np.float64)
    Xval, Xb, raw_b = X(sp_["bva"]), X(sp_["bte"]), sp_["bte"].raw_label.to_numpy()
    t0 = time.time()
    res = {**j, "plan": P.PLAN_VERSION, "n_train": int(len(Xtr))}
    if model == "rf":
        P.require(variant == "clean", "RF is clean only (v1.0 s4)")
        m = Z.Model("rf", sp, Xtr, ytr, seed)
        score = lambda Xa: m.score(Xa)                                  # predicted probability (v1.0 s8.1)
    else:
        m, tlog = P.train_variant(Z, sp, proj, Xtr, ytr, seed, variant, log, kind=model)
        if variant.startswith("AT"):
            res["at_bug_check_passed"] = P.at_bug_check(tlog)
            P.require(res["at_bug_check_passed"], f"AT bug check failed for {job_key(j)} (A1.1)")
        res["train_log"] = tlog
        score = lambda Xa: P.logits(m, sp.to_z(Xa), Z.DEV)              # logit (v1.0 s8.1)
    res["train_seconds"] = time.time() - t0
    thr = P.threshold(score(Xval))                                      # frozen before any test score (A1.4)
    res["threshold"] = thr
    res["threshold_sha256"] = P.sha256_text([repr(thr)])
    res.update(_rates_fpr(score(Xb), thr, raw_b))
    if held is not None:
        Xh = X(sp_["ate"][held])
        dh = score(Xh) >= thr
        res["heldout_detection"] = float(dh.mean())
        res["n_heldout"] = int(len(dh))
        if held == "PortScan":
            lab = sp_["ate"][held].raw_label.to_numpy()
            res["portscan_by_source"] = {s: float(dh[lab == s].mean()) for s in sorted(set(lab))}
    else:
        from sklearn.metrics import roc_auc_score
        E = X(pd.concat([sp_["ate"][f] for f in P.FAMS]))
        fam_E = np.concatenate([[f] * len(sp_["ate"][f]) for f in P.FAMS])
        sE = score(E)
        det = sE >= thr
        res["known_rates"] = P.family_rates(det, fam_E)
        res["K_pp"] = P.primary_mean_pp(res["known_rates"])
        res["auroc"] = float(roc_auc_score(np.r_[np.zeros(len(Xb)), np.ones(len(E))], np.r_[score(Xb), sE]))
        res.update(_attacks(Z, m, model, sp, proj, E, fam_E, seed, score, thr, out_dir, job_key(j), log))
    res["seconds"] = time.time() - t0
    os.makedirs(os.path.join(out_dir, "jobs"), exist_ok=True)
    tmp = os.path.join(out_dir, "jobs", job_key(j) + ".json.tmp")
    with open(tmp, "w") as f:
        json.dump(res, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    os.replace(tmp, os.path.join(out_dir, "jobs", job_key(j) + ".json"))   # atomic: a job is done or absent
    if model != "rf" and fold == "allknown":                            # attacked models are kept for audit
        os.makedirs(os.path.join(out_dir, "checkpoints"), exist_ok=True)
        torch.save(m.state_dict(), os.path.join(out_dir, "checkpoints", job_key(j) + ".pt"))
    return res


def _attacks(Z, m, model, sp, proj, E, fam_E, seed, score, thr, out_dir, key, log):
    """All-known fold: every attack of v1.0 s7.3 / A2.3 / A4.4-A4.5, on E (A3 on S)."""
    import torch
    S = P.draw_subset_S(fam_E, seed)                                    # drawn before any attack (A1.3)
    det = {"clean": score(E) >= thr}
    secs = {}
    out = {"S_indices_sha256": P.sha256_text([",".join(map(str, S))])}
    if model != "rf":
        gen = torch.Generator(device="cpu").manual_seed(seed + 900)
        gen_v1 = torch.Generator(device="cpu").manual_seed(seed + 910)
        viol = {}
        for k in ("A1f", "A1c", "A2v1", "A2"):
            secs[k] = 0.0
        for eps in P.EPS_EVAL:
            t = time.time(); det[f"A1f_{eps}"] = score(Z.craft(m, sp, E, eps, 10)); secs["A1f"] += time.time() - t
            t = time.time(); det[f"A1c_{eps}"] = score(P.attack_a1_compliant(m, proj, E, eps, Z.DEV)) >= thr
            secs["A1c"] += time.time() - t
            t = time.time(); det[f"A2v1_{eps}"] = score(P.attack_a2_v1(m, proj, E, eps, Z.DEV, gen_v1)) >= thr
            secs["A2v1"] += time.time() - t
            t = time.time(); Xa2 = P.attack_a2(m, proj, E, eps, Z.DEV, gen); det[f"A2_{eps}"] = score(Xa2) >= thr
            secs["A2"] += time.time() - t
            det[f"A1f_{eps}"] = det[f"A1f_{eps}"] >= thr
            if eps in (0.2, 0.5):
                viol[str(eps)] = sp.violations(Xa2.copy())
        out["identity_violations_A2"] = viol
    rng = np.random.default_rng(seed + 901)
    secs["A3"] = 0.0
    for eps in P.EPS_A3:
        t = time.time()
        if model == "rf":
            det[f"A3S_{eps}"] = _a3_rf(score, proj, E[S], eps, rng) >= thr
        else:
            det[f"A3S_{eps}"] = score(P.attack_a3(m, proj, E[S], eps, Z.DEV, rng)) >= thr
        secs["A3"] += time.time() - t
    os.makedirs(os.path.join(out_dir, "attacks"), exist_ok=True)
    np.savez_compressed(os.path.join(out_dir, "attacks", key + ".npz"), S=S, fam_E=fam_E, **det)
    out["attack_seconds"] = secs
    out["projection_fallbacks"] = proj.fallbacks
    return out


def _a3_rf(score, proj, X, eps, rng, passes=2):
    """A3 for the RF reference: the same coordinate search as P.attack_a3, querying the RF probability."""
    import torch
    x0 = torch.tensor(X, dtype=torch.float64)
    z0 = proj.toz(x0.to(proj.device)).cpu()
    zc = z0.clone()
    sc = lambda zz: torch.tensor(score(proj.project(zz.to(proj.device), x0.to(proj.device), z0.to(proj.device), eps).cpu().numpy()))
    best = sc(zc)
    idx = np.flatnonzero(proj.mask.cpu().numpy())
    for _ in range(passes):
        for jj in rng.permutation(idx):
            for d in (eps, -eps):
                cand = zc.clone(); cand[:, jj] = z0[:, jj] + d
                s = sc(cand); b = s < best
                zc[b, jj] = cand[b, jj]; best = torch.where(b, s, best)
    Xp = proj.project(zc.to(proj.device), x0.to(proj.device), z0.to(proj.device), eps)
    proj.check(Xp, x0.to(proj.device), eps, "A3 (RF) output")
    return Xp.cpu().numpy()


def run_all(ctx, jobs, out_dir, log, stop_after_hours=10.0):
    """Runs every job not yet done; stops starting new jobs after stop_after_hours (Kaggle sessions last 12 h)."""
    t0 = time.time()
    done = set(f[:-5] for f in os.listdir(os.path.join(out_dir, "jobs"))) if os.path.isdir(os.path.join(out_dir, "jobs")) else set()
    todo = [j for j in jobs if job_key(j) not in done]
    log(f"{len(done)} jobs already done, {len(todo)} to do")
    for n, j in enumerate(todo):
        if (time.time() - t0) / 3600 > stop_after_hours:
            log(f"time limit reached after {n} jobs; {len(todo) - n} left for the next session")
            return False
        r = run_job(ctx, j, out_dir, log)
        log(f"done {job_key(j)} in {r['seconds']:.0f}s ({n + 1}/{len(todo)})")
    log("ALL JOBS DONE")
    return True
