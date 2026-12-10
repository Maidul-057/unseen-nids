"""Diagnostic for the pilot G2 GATE-FAIL (uses A2 as defined before Amendment 4, attack_a2_v1). Protocol: pilot/DIAGNOSTIC_G2.md (fixed before running).
Descriptive only: nothing here is a gate or a study result. Uses the pilot's code unchanged."""
import json, os, time
import numpy as np
import pilot_lib as P

PILOT_THRESHOLDS = {"clean": -3.1408850121498126, "AT-0.5": -3.163852436542527}   # pilot-v1.1, thresholds.json
PILOT_DR = {"A1c": {0.05: 99.82901593263817, 0.1: 99.73037911849953, 0.2: 98.19851455008829, 0.5: 30.41754222607189,
                    1.0: 1.3967085318319619, 2.0: 0.9852750108271978},
            "A2": {0.05: 99.83984313055934, 0.1: 99.73037911849953, 0.2: 98.54449861745012, 0.5: 31.723754872239063,
                   1.0: 1.3967085318319619, 2.0: 0.498051104374188}}


def _find(name, root="/kaggle/input"):
    for r, _, fs in os.walk(root):
        if name in fs:
            return os.path.join(r, name)
    return None


def get_models(pl, log, search_root="/kaggle/input"):
    """Pilot checkpoints if attached as input; otherwise retrain with the pilot code. Thresholds are recomputed
    from validation and compared with the pilot's frozen ones (exact match expected for loaded checkpoints)."""
    import torch
    models, info = {}, {}
    for v in ("clean", "AT-0.5"):
        ck = _find(f"allknown_{v}.pt", search_root) if os.path.exists(search_root) else None
        if ck:
            m = pl.Z.NETS[P.KIND](pl.Xtr.shape[1]).to(pl.Z.DEV)
            m.load_state_dict(torch.load(ck, map_location=pl.Z.DEV)); m.eval()
            src = "pilot checkpoint " + ck
        else:
            m, tl = P.train_variant(pl.Z, pl.sp, pl.proj, pl.Xtr, pl.ytr, P.SEED, v, log)
            src = "retrained with pilot code (checkpoint not attached)"
        thr = P.threshold(P.logits(m, pl.sp.to_z(pl.Xval), pl.Z.DEV))
        info[v] = {"source": src, "threshold": thr, "pilot_threshold": PILOT_THRESHOLDS[v],
                   "abs_diff": abs(thr - PILOT_THRESHOLDS[v])}
        models[v] = (m, thr)
        log(f"diagnostic model {v}: {src}; threshold {thr} (pilot {PILOT_THRESHOLDS[v]})")
    return models, info


def pgd_diag(m, proj, X, eps, steps, alpha, restarts, mode, gen, dev, bs=4096, stats=None):
    """mode 'full'    = A2 exactly as in the pilot (full projection every step);
       mode 'relaxed' = A2r: eps-box and continuous range every step, full projection once at the end;
       mode 'best'    = A2r-best: as relaxed, keeping the lowest-logit fully projected point over all steps."""
    import torch
    T = torch
    mask = proj.mask
    out = np.empty_like(X)
    moved_share, never_moved = [], []
    for i in range(0, len(X), bs):
        x0 = T.tensor(X[i:i + bs], dtype=T.float64, device=dev)
        z0 = proj.toz(x0)
        lo_e, hi_e = T.minimum(proj.lo, x0), T.maximum(proj.hi, x0)
        zL = T.where(mask, T.maximum(z0 - eps, proj.toz(lo_e)), z0)
        zU = T.where(mask, T.minimum(z0 + eps, proj.toz(hi_e)), z0)
        best_x, best_s = x0.clone(), None
        for r in range(restarts):
            u = (T.rand(x0.shape, generator=gen, dtype=T.float64).to(dev) * 2 - 1) * eps * mask
            if mode == "full":
                Xp = proj.project(z0 + u, x0, z0, eps); z = proj.toz(Xp)
            else:
                z = T.minimum(T.maximum(z0 + u, zL), zU)
            moves = T.zeros(len(x0), dtype=T.float64, device=dev)
            Xprev = proj.project(z, x0, z0, eps) if mode != "full" else Xp
            rb_x, rb_s = None, None
            for _ in range(steps):
                z = z.detach().requires_grad_(True)
                gz, = T.autograd.grad(m(z.float()).sum(), z)
                z = z.detach() - alpha * gz.sign() * mask
                if mode == "full":
                    Xn = proj.project(z, x0, z0, eps); z = proj.toz(Xn)
                else:
                    z = T.minimum(T.maximum(z, zL), zU)
                    Xn = proj.project(z, x0, z0, eps) if mode == "best" or stats is not None else None
                if Xn is not None:
                    moves += (Xn != Xprev).any(1).double(); Xprev = Xn
                if mode == "best":
                    with T.no_grad():
                        s = m(proj.toz(Xn).float()).double()
                    if rb_s is None:
                        rb_x, rb_s = Xn.clone(), s
                    else:
                        b = s < rb_s
                        rb_x = T.where(b[:, None], Xn, rb_x); rb_s = T.where(b, s, rb_s)
            if mode == "best":
                Xf = rb_x
            else:
                Xf = proj.project(z, x0, z0, eps)
            proj.check(Xf, x0, eps, f"diagnostic {mode}")
            with T.no_grad():
                s = m(proj.toz(Xf).float()).double()
            if best_s is None:
                best_x, best_s = Xf, s
            else:
                b = s < best_s
                best_x = T.where(b[:, None], Xf, best_x); best_s = T.where(b, s, best_s)
            if r == 0:
                moved_share.append((moves / steps).cpu().numpy()); never_moved.append((moves == 0).cpu().numpy())
        out[i:i + bs] = best_x.cpu().numpy()
    if stats is not None:
        ms, nm = np.concatenate(moved_share), np.concatenate(never_moved)
        stats.update({"mean_share_of_steps_that_move_pct": float(ms.mean() * 100),
                      "flows_never_moving_after_start_pct": float(nm.mean() * 100)})
    return out


def run(pl, out_dir, search_root="/kaggle/input"):
    import torch
    log = pl.log
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    models, minfo = get_models(pl, log, search_root)
    dev, fam, E = pl.Z.DEV, pl.fam_E, pl.E
    pm = lambda det, idx=slice(None): P.primary_mean_pp(P.family_rates(det[idx], fam[idx]))
    R = {"protocol": "pilot/DIAGNOSTIC_G2.md", "models": minfo}

    mc, thc = models["clean"]
    score = lambda m, th, X: P.logits(m, pl.sp.to_z(X), dev) >= th

    # D1: reproduction with the pilot's generator sequence (seed + 900, consumed eps by eps)
    gen = torch.Generator(device="cpu").manual_seed(P.SEED + 900)
    D1, det = {"A1c": {}, "A2": {}}, {}
    for eps in P.EPS_EVAL:
        det[("A1c", eps)] = score(mc, thc, P.attack_a1_compliant(mc, pl.proj, E, eps, dev))
        det[("A2", eps)] = score(mc, thc, P.attack_a2_v1(mc, pl.proj, E, eps, dev, gen))
        for a in ("A1c", "A2"):
            D1[a][eps] = {"diagnostic": pm(det[(a, eps)]), "pilot": PILOT_DR[a][eps]}
    R["D1_reproduction_pp"] = D1
    log("D1", {a: {e: round(v["diagnostic"], 3) for e, v in D1[a].items()} for a in D1})

    # D2: per-flow disagreement at eps 0.5
    a1, a2 = det[("A1c", 0.5)], det[("A2", 0.5)]
    R["D2_eps0.5"] = {f: {"n": int((fam == f).sum()), "evaded_by_A1c_not_A2": int(((~a1) & a2 & (fam == f)).sum()),
                          "evaded_by_A2_not_A1c": int(((~a2) & a1 & (fam == f)).sum())} for f in P.FAMS}

    # D3: stalling of A2 (one restart) and integer-constrained share
    g3 = torch.Generator(device="cpu").manual_seed(P.SEED + 950)
    D3 = {}
    for eps in (0.2, 0.5):
        st = {}
        pgd_diag(mc, pl.proj, E, eps, P.A2_STEPS, 2.5 * eps / P.A2_STEPS, 1, "full", g3, dev, stats=st)
        D3[eps] = st
    x0 = torch.tensor(E, dtype=torch.float64, device=dev)
    xi, _ = pl.proj.feasibility(x0)
    D3["integer_constrained_share_of_modifiable_values_pct"] = float(xi[:, pl.proj.mask].double().mean() * 100)
    R["D3_stalling_A2"] = D3
    log("D3", D3)

    # D4: constraint-aware variants on the clean model, all eps; G2(i)/(iii) recomputed
    D4 = {"A2r": {}, "A2r-best": {}}
    g4 = torch.Generator(device="cpu").manual_seed(P.SEED + 960)
    for mode, name in (("relaxed", "A2r"), ("best", "A2r-best")):
        for eps in P.EPS_EVAL:
            st = {}
            Xa = pgd_diag(mc, pl.proj, E, eps, P.A2_STEPS, 2.5 * eps / P.A2_STEPS, P.A2_RESTARTS, mode, g4, dev, stats=st)
            d = score(mc, thc, Xa)
            D4[name][eps] = {"DR_pp": pm(d), "DR_A1c_pp": D1["A1c"][eps]["diagnostic"], **st}
        g2i = {e: D4[name][e]["DR_pp"] <= D4[name][e]["DR_A1c_pp"] + 0.5 for e in P.EPS_GATE2}
        D4[name]["G2i_recomputed"] = g2i
        D4[name]["G2i_all"] = all(g2i.values())
        D4[name]["G2iii_recomputed"] = D4[name][2.0]["DR_pp"] < 10.0
        log(name, {e: round(D4[name][e]["DR_pp"], 3) for e in P.EPS_EVAL}, "G2(i)", g2i)
    R["D4_clean"] = D4

    # D4 on AT-0.5 at eps 2.0 (the G4(b) quantity)
    ma, tha = models["AT-0.5"]
    g5 = torch.Generator(device="cpu").manual_seed(P.SEED + 970)
    G4b = {"A1c": pm(score(ma, tha, P.attack_a1_compliant(ma, pl.proj, E, 2.0, dev))),
           "A2": pm(score(ma, tha, P.attack_a2_v1(ma, pl.proj, E, 2.0, dev, g5))), "pilot_A2": 17.1354481627078}
    for mode, name in (("relaxed", "A2r"), ("best", "A2r-best")):
        Xa = pgd_diag(ma, pl.proj, E, 2.0, P.A2_STEPS, 2.5 * 2.0 / P.A2_STEPS, P.A2_RESTARTS, mode, g5, dev)
        G4b[name] = pm(score(ma, tha, Xa))
    R["D4_AT0.5_eps2.0_pp"] = G4b
    log("G4(b) quantity on AT-0.5 at eps 2.0", G4b)

    R["projection_fallbacks"] = pl.proj.fallbacks
    R["seconds"] = time.time() - t0
    with open(os.path.join(out_dir, "diagnostic_g2.json"), "w") as f:
        json.dump(R, f, indent=1, default=str)
    return R
