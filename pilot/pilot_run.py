"""Resumable pilot stages (seed 0, 1D-CNN). Called cell by cell from pilot_seed0.ipynb.
Every stage saves its outputs under OUT and is skipped on re-run when its outputs exist.
Plan: v1.0 + Amendments 1-3. See pilot_lib.py for the rules each function implements."""
import json, os, platform, subprocess, time
import numpy as np
import pandas as pd
import pilot_lib as P


def _dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))


def _load(path):
    with open(path) as f:
        return json.load(f)


class Pilot:
    def __init__(self, repo_dir, zip_path, out_dir, data_dir="/content/data", csv_src=None, seed=None, variants=None):
        """zip_path: the verified zip (Colab); or zip_path=None and csv_src=folder with the unpacked CSVs (Kaggle).
        seed / variants: default to the pilot (seed 0, all five variants). The Amendment-4 validation run uses
        seed 10 with clean, noise-0.5 and AT-0.5 (see AMENDMENTS.md, Amendment 4, A4.6)."""
        self.repo, self.zip, self.out, self.data_dir, self.csv_src = repo_dir, zip_path, out_dir, data_dir, csv_src
        self.seed = P.SEED if seed is None else int(seed)
        self.variants = list(P.VARIANTS) if variants is None else list(variants)
        P.require(set(self.variants) <= set(P.VARIANTS) and "clean" in self.variants, f"bad variants {self.variants}")
        os.makedirs(out_dir, exist_ok=True)
        self.log = P.Logger(os.path.join(out_dir, "log.txt"))
        self.p = lambda *a: os.path.join(out_dir, *a)

    # ------------------------------------------------------------ stage 1
    def setup(self):
        import torch, sklearn
        commit = subprocess.run(["git", "-C", self.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        tag = subprocess.run(["git", "-C", self.repo, "describe", "--tags", "--exact-match"], capture_output=True, text=True).stdout.strip()
        cfg = {"plan": P.PLAN_VERSION, "code_commit": commit, "code_tag": tag, "seed": self.seed, "model": P.KIND,
               "variants": self.variants, "eps_eval": P.EPS_EVAL, "rho": P.RHO, "at_steps": P.AT_STEPS,
               "a2": [P.A2_STEPS, P.A2_RESTARTS], "S_per_family": P.S_PER_FAMILY, "tol_z": P.TOL_Z}
        if os.path.exists(self.p("config.json")):
            old = _load(self.p("config.json"))
            keep = {k: v for k, v in old.items() if k not in ("code_commit", "code_tag")}
            now = {k: v for k, v in cfg.items() if k not in ("code_commit", "code_tag")}
            P.require(keep == now, "config.json in the output folder differs from this code: use a new output folder")
            P.require(old.get("code_commit") == commit,
                      f"outputs were produced by commit {old.get('code_commit')}, this is {commit}: use a new output folder")
        _dump(cfg, self.p("config.json"))
        env = {"python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__,
               "pandas": pd.__version__, "sklearn": sklearn.__version__,
               "cuda": torch.cuda.is_available(), "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
        _dump(env, self.p("env.json"))
        P.require(env["cuda"], "no GPU: set Runtime > Change runtime type > T4 GPU")
        torch.backends.cudnn.deterministic, torch.backends.cudnn.benchmark = True, False
        self.log("setup", cfg, env)
        return cfg, env

    # ------------------------------------------------------------ stage 2
    def data(self):
        if self.zip is not None:
            P.prepare_dataset(self.zip, self.data_dir, self.log)
        else:
            P.require(self.csv_src is not None, "give either zip_path or csv_src")
            P.prepare_dataset_from_csvs(self.csv_src, self.data_dir, self.log)
        self.Z = P.import_zaro(self.repo, self.data_dir, self.p("zaro_tmp"), self.log)
        zres = os.path.join(self.repo, "third_party", "zaro", "zaro_results_main.csv")
        P.require(P.sha256_file(zres) == P.SHA["zaro_results_main.csv"], "Zaro results file hash mismatch")
        z = pd.read_csv(zres)
        c = z[(z.model == "cnn") & (z.seed == 0)]
        ref_ind = float(c[(c.scenario == "in_dist") & (c.family == "ALL")].detection_rate.iloc[0])
        P.require(abs(ref_ind - P.ZARO_SEED0["in_dist_ALL"]) < 5e-5, "Zaro reference value mismatch (in_dist)")
        for f, v in P.ZARO_SEED0["loao"].items():
            got = float(c[(c.scenario == "loao") & (c.family == f)].detection_rate.iloc[0])
            P.require(abs(got - v) < 5e-5, f"Zaro reference value mismatch (loao {f})")
        self.df, self.feats = P.load_data(self.Z, self.data_dir, self.log)
        self.split = P.make_split(self.Z, self.df, self.feats, self.seed, self.log)
        idx = {k: self.split[k].index.tolist() for k in ("btr", "bva", "bte")}
        idx.update({f"atr_{f}": self.split["atr"][f].index.tolist() for f in P.FAMS})
        idx.update({f"ate_{f}": self.split["ate"][f].index.tolist() for f in P.FAMS})
        if os.path.exists(self.p("split_indices.json")):
            P.require(_load(self.p("split_indices.json")) == idx, "re-run produced a different split: stop")
        else:
            _dump(idx, self.p("split_indices.json"))
        # all-known fold, test set E (same order as Zaro's Xa), labels for reporting
        X = lambda d: d[self.feats].to_numpy(np.float64)
        self.Xtr, self.ytr = P.fold_training(self.split, P.FAMS)
        self.sp = self.Z.Space(self.Xtr, self.feats)
        self.E = X(pd.concat([self.split["ate"][f] for f in P.FAMS]))
        self.fam_E = np.concatenate([[f] * len(self.split["ate"][f]) for f in P.FAMS])
        self.raw_E = np.concatenate([self.split["ate"][f].raw_label.to_numpy() for f in P.FAMS])
        self.Xb, self.raw_b = X(self.split["bte"]), self.split["bte"].raw_label.to_numpy()
        self.Xval = X(self.split["bva"])
        self.proj = P.Projector(self.sp, self.Z.DEV)
        self.log("data stage done; E size", len(self.E))

    # ------------------------------------------------------------ stage 3 (A2.8 item 4)
    def projector_test(self):
        import torch
        rng = np.random.default_rng(123)
        pick = rng.choice(len(self.E), size=min(2000, len(self.E)), replace=False)
        x0 = torch.tensor(self.E[pick], dtype=torch.float64, device=self.Z.DEV)
        z0 = self.proj.toz(x0)
        g = torch.Generator(device="cpu").manual_seed(7)
        rep, f0 = {}, self.proj.fallbacks
        for eps in (0.05, 0.2, 0.5, 2.0):
            s = (torch.randint(0, 2, x0.shape, generator=g) * 2 - 1).to(self.Z.DEV, torch.float64)
            Xp = self.proj.project(z0 + eps * s * self.proj.mask, x0, z0, eps)
            self.proj.check(Xp, x0, eps, f"unit test eps={eps}")
            dz = (self.proj.toz(Xp) - z0).abs()[:, self.proj.mask]
            rep[eps] = {"max_dz": float(dz.max()), "mean_max_dz": float(dz.max(1).values.mean()),
                        "unchanged_flows_pct": float((dz.max(1).values < 1e-12).double().mean() * 100)}
        P.require(self.proj.fallbacks == f0, "projection fallback used in the unit test")
        _dump(rep, self.p("projector_unit_test.json"))
        self.log("projector unit test PASS", rep)
        return rep

    # ------------------------------------------------------------ stage 4
    def train_all_known(self):
        import torch
        self.models, self.tlogs = {}, {}
        for v in self.variants:
            ck, tl = self.p("checkpoints", f"allknown_{v}.pt"), self.p("train_logs", f"allknown_{v}.json")
            if os.path.exists(ck) and os.path.exists(tl):
                m = self.Z.NETS[P.KIND](self.Xtr.shape[1]).to(self.Z.DEV)
                m.load_state_dict(torch.load(ck, map_location=self.Z.DEV)); m.eval()
                self.models[v], self.tlogs[v] = m, _load(tl)
                self.log(f"loaded checkpoint {v}")
                continue
            m, tlog = P.train_variant(self.Z, self.sp, self.proj, self.Xtr, self.ytr, self.seed, v, self.log)
            if v.startswith("AT"):
                tlog["bug_check_passed"] = P.at_bug_check(tlog)
                P.require(tlog["bug_check_passed"], f"AT bug check failed for {v} (A1.1): adversarial loss did not fall")
            os.makedirs(self.p("checkpoints"), exist_ok=True)
            torch.save(m.state_dict(), ck); _dump(tlog, tl)
            self.models[v], self.tlogs[v] = m, tlog

    # ------------------------------------------------------------ stage 5 (A1.4): thresholds before any test score
    def thresholds(self):
        path = self.p("thresholds.json")
        if os.path.exists(path):
            self.thr = {k: v for k, v in _load(path).items() if k in self.variants}
            self.log("thresholds loaded (frozen)"); return self.thr
        Zval = self.sp.to_z(self.Xval)
        self.thr = {v: P.threshold(P.logits(self.models[v], Zval, self.Z.DEV)) for v in self.variants}
        blob = json.dumps(self.thr, sort_keys=True)
        _dump({**self.thr, "_sha256": P.sha256_text([blob]), "_frozen_at": time.strftime("%Y-%m-%d %H:%M:%S")}, path)
        self.log("thresholds frozen", self.thr)
        return self.thr

    # ------------------------------------------------------------ stage 6: clean detection and test FPR
    def clean_eval(self):
        from sklearn.metrics import roc_auc_score
        path = self.p("clean_eval.json")
        P.require(os.path.exists(self.p("thresholds.json")), "thresholds must be frozen before test scoring (A1.4)")
        if os.path.exists(path):
            self.ce = _load(path); return self.ce
        ZE, Zb = self.sp.to_z(self.E), self.sp.to_z(self.Xb)
        attempted = np.char.find(self.raw_b.astype(str), "Attempted") >= 0
        out = {}
        for v in self.variants:
            sE, sb = P.logits(self.models[v], ZE, self.Z.DEV), P.logits(self.models[v], Zb, self.Z.DEV)
            det, fp = sE >= self.thr[v], sb >= self.thr[v]
            rates = P.family_rates(det, self.fam_E)
            ps = self.fam_E == "PortScan"
            out[v] = {"in_dist_ALL": float(det.mean()), "known_rates": rates, "known_pp": P.primary_mean_pp(rates),
                      "test_fpr": float(fp.mean()), "test_fpr_true_benign": float(fp[~attempted].mean()),
                      "test_fpr_attempted": float(fp[attempted].mean()) if attempted.any() else None,
                      "n_attempted_in_test": int(attempted.sum()),
                      "auroc": float(roc_auc_score(np.r_[np.zeros(len(sb)), np.ones(len(sE))], np.r_[sb, sE])),
                      "portscan_by_source": {s: float(det[ps & (self.raw_E == s)].mean())
                                             for s in sorted(set(self.raw_E[ps]))}}
        zs = lambda X: self.Z.net_score(self.models["clean"], self.sp.to_z(X))
        thz = float(np.quantile(zs(self.Xval), 0.99))
        out["clean"]["diagnostic_zaro_sigmoid_in_dist_ALL"] = float((zs(self.E) >= thz).mean())
        _dump(out, path); self.ce = out
        self.log("clean eval", {v: (round(out[v]["known_pp"], 2), round(out[v]["test_fpr"], 4)) for v in out})
        return out

    # ------------------------------------------------------------ stage 7: clean model on held-out folds (G1 only)
    def loao_clean(self):
        import torch
        path = self.p("loao_clean.json")
        res = _load(path) if os.path.exists(path) else {"folds": {}, "train_seconds": []}
        for held in P.FAMS:
            if held in res["folds"]:
                continue
            fams = [f for f in P.FAMS if f != held]
            Xtr, ytr = P.fold_training(self.split, fams, held=held)
            spL = self.Z.Space(Xtr, self.feats)
            projL = P.Projector(spL, self.Z.DEV)
            m, tlog = P.train_variant(self.Z, spL, projL, Xtr, ytr, self.seed, "clean", self.log)   # CLEAN ONLY
            th = P.threshold(P.logits(m, spL.to_z(self.Xval), self.Z.DEV))
            Xh = self.split["ate"][held][self.feats].to_numpy(np.float64)
            dh = P.logits(m, spL.to_z(Xh), self.Z.DEV) >= th
            fp = P.logits(m, spL.to_z(self.Xb), self.Z.DEV) >= th
            r = {"detection": float(dh.mean()), "n": int(len(dh)), "test_fpr": float(fp.mean()), "threshold": th}
            if held == "PortScan":
                lab = self.split["ate"][held].raw_label.to_numpy()
                r["by_source"] = {s: float(dh[lab == s].mean()) for s in sorted(set(lab))}
            res["folds"][held] = r
            res["train_seconds"].append(tlog["seconds"])
            _dump(res, path)
            del m; torch.cuda.empty_cache()
        self.loao = res
        self.log("clean held-out detection", {k: round(v["detection"], 4) for k, v in res["folds"].items()})
        return res

    # ------------------------------------------------------------ stage 8: attacks on all-known models
    def attacks(self):
        import torch
        Spath = self.p("S_indices.json")
        if os.path.exists(Spath):
            S = np.array(_load(Spath)["S"])
        else:
            S = P.draw_subset_S(self.fam_E, self.seed)
            _dump({"S": S.tolist(), "drawn_before_attacks": True}, Spath)   # A1.3
        self.S = S
        os.makedirs(self.p("attacks"), exist_ok=True)
        self.att = {}
        for v in self.variants:
            jpath, npath = self.p("attacks", f"{v}.json"), self.p("attacks", f"{v}.npz")
            if os.path.exists(jpath) and os.path.exists(npath):
                self.att[v] = (_load(jpath), dict(np.load(npath))); continue
            m, thr, dev = self.models[v], self.thr[v], self.Z.DEV
            score = lambda X: P.logits(m, self.sp.to_z(X), dev) >= thr
            gen = torch.Generator(device="cpu").manual_seed(self.seed + 900)
            gen_v1 = torch.Generator(device="cpu").manual_seed(self.seed + 910)
            secs = {"A2v1": 0.0, "A2": 0.0}
            rng = np.random.default_rng(self.seed + 901)
            t0 = time.time()
            det, meta = {}, {"realised_norm_A1f": {}, "violations_A2": {}, "dz_shares_A2": {}}
            clean_det = score(self.E)
            for eps in P.EPS_EVAL:
                Xf = self.Z.craft(m, self.sp, self.E, eps, 10)                       # A1-faithful (comparability only)
                nr, nm = P.realised_norms(self.sp, self.E, Xf)
                meta["realised_norm_A1f"][eps] = {"median": float(np.median(nr)), "p99": float(np.quantile(nr, .99)),
                                                  "outside_ball_pct": float((nr > eps + 1e-5).mean() * 100),   # 1e-5: float32 inside craft()
                                                  "nonmod_changed_pct": float(nm.mean() * 100)}
                det[f"A1f_{eps}"] = score(Xf)
                det[f"A1c_{eps}"] = score(P.attack_a1_compliant(m, self.proj, self.E, eps, dev))
                ta = time.time()
                det[f"A2v1_{eps}"] = score(P.attack_a2_v1(m, self.proj, self.E, eps, dev, gen_v1))   # original A2 (A4.5)
                secs["A2v1"] += time.time() - ta; ta = time.time()
                Xa2 = P.attack_a2(m, self.proj, self.E, eps, dev, gen)                             # corrected A2 (A4.4)
                det[f"A2_{eps}"] = score(Xa2)
                secs["A2"] += time.time() - ta
                if eps in (0.2, 0.5):
                    meta["violations_A2"][eps] = self.sp.violations(Xa2.copy())
                    ev = clean_det & ~det[f"A2_{eps}"]
                    meta["dz_shares_A2"][eps] = P.dz_shares_by_class(self.sp, self.feats, self.E[ev], Xa2[ev]) if ev.any() else {}
            for eps in P.EPS_A3:
                det[f"A3S_{eps}"] = score(P.attack_a3(m, self.proj, self.E[S], eps, dev, rng))
            meta["eval_seconds"] = time.time() - t0
            meta["seconds_by_A2_definition"] = secs
            if v == "clean":   # G2(ii), pilot only
                det["A2x2_0.5"] = score(P.attack_a2(m, self.proj, self.E, 0.5, dev, gen, steps=2 * P.A2_STEPS,
                                                    restarts=2 * P.A2_RESTARTS))
            det["clean"] = clean_det
            meta["projection_fallbacks_total"] = self.proj.fallbacks
            np.savez_compressed(npath, **det); _dump(meta, jpath)
            self.att[v] = (meta, det)
            self.log(f"attacks done for {v} in {meta['eval_seconds']:.0f}s")
        return self.att

    # ------------------------------------------------------------ stage 9: metrics and gates
    def gates(self):
        fam, S = self.fam_E, self.S
        pm = lambda d, idx=None: P.primary_mean_pp(P.family_rates(d if idx is None else d[idx], fam if idx is None else fam[idx]))
        R2_E, R2_S, R3_S, A1c, A2, A1f = {}, {}, {}, {}, {}, {}
        O2_E, O3_S, A2v1 = {}, {}, {}       # original analysis: worst case over {A1c, original A2} (+A3 on S), A4.5
        for v in self.variants:
            meta, det = self.att[v]
            det = {k: np.asarray(x, bool) for k, x in det.items()}
            R2_E[v] = {e: pm(det[f"A1c_{e}"] & det[f"A2_{e}"]) for e in P.EPS_EVAL}
            R2_S[v] = {e: pm((det[f"A1c_{e}"] & det[f"A2_{e}"]), S) for e in P.EPS_A3}
            R3_S[v] = {e: P.primary_mean_pp(P.family_rates((det[f"A1c_{e}"] & det[f"A2_{e}"])[S] & det[f"A3S_{e}"], fam[S]))
                       for e in P.EPS_A3}
            A1c[v] = {e: pm(det[f"A1c_{e}"]) for e in P.EPS_EVAL}
            A2[v] = {e: pm(det[f"A2_{e}"]) for e in P.EPS_EVAL}
            A1f[v] = {e: pm(det[f"A1f_{e}"]) for e in P.EPS_EVAL}
            if f"A2v1_{P.EPS_EVAL[0]}" in det:
                O2_E[v] = {e: pm(det[f"A1c_{e}"] & det[f"A2v1_{e}"]) for e in P.EPS_EVAL}
                O3_S[v] = {e: P.primary_mean_pp(P.family_rates((det[f"A1c_{e}"] & det[f"A2v1_{e}"])[S] & det[f"A3S_{e}"], fam[S]))
                           for e in P.EPS_A3}
                A2v1[v] = {e: pm(det[f"A2v1_{e}"]) for e in P.EPS_EVAL}
        clean_det = np.asarray(self.att["clean"][1]["A2x2_0.5"], bool)
        times = {"t_clean": float(np.mean([self.tlogs["clean"]["seconds"]] + self.loao["train_seconds"])),
                 "t_noise": float(np.mean([self.tlogs[v]["seconds"] for v in self.variants if v.startswith("noise")])),
                 "t_at": float(np.mean([self.tlogs[v]["seconds"] for v in self.variants if v.startswith("AT")])),
                 "t_eval": float(np.mean([self.att[v][0]["eval_seconds"] for v in self.variants]))}
        res = {"projection_fallbacks": self.proj.fallbacks,
               "clean_in_dist_ALL": self.ce["clean"]["in_dist_ALL"],
               "clean_loao": {f: self.loao["folds"][f]["detection"] for f in P.FAMS},
               "known_detection_pp": {v: self.ce[v]["known_pp"] for v in self.variants},
               "test_fpr": {v: self.ce[v]["test_fpr"] for v in self.variants},
               "DR_A1c": A1c["clean"], "DR_A2": A2["clean"], "DR_A2x2_0.5": pm(clean_det),
               "R2_S": R2_S, "R3_S": R3_S, "DR_A2_E_eps2": {v: A2[v][2.0] for v in self.variants},
               "at_bug_check": {v: self.tlogs[v].get("bug_check_passed") for v in self.variants if v.startswith("AT")},
               "times": times}
        G = P.evaluate_gates(res)
        tables = {"R2_E_pp": R2_E, "R2_S_pp": R2_S, "R3_S_pp": R3_S, "A1c_pp": A1c, "A2_pp": A2,
                  "A1_faithful_pp_comparability_only": A1f}
        if A2v1:
            tables.update({"ORIGINAL_ANALYSIS_R2_E_pp": O2_E, "ORIGINAL_ANALYSIS_R3_S_pp": O3_S, "ORIGINAL_A2_pp": A2v1})
        _dump({"plan": P.PLAN_VERSION, "gates": G, "metrics": res, "tables": tables}, self.p("gates.json"))
        os.makedirs(self.p("tables"), exist_ok=True)
        for name, tab in tables.items():
            pd.DataFrame(tab).to_csv(self.p("tables", f"{name}.csv"))
        pd.DataFrame({v: {"known_pp": self.ce[v]["known_pp"], "test_fpr": self.ce[v]["test_fpr"], "auroc": self.ce[v]["auroc"]}
                      for v in self.variants}).T.to_csv(self.p("tables", "clean_detection.csv"))
        pd.DataFrame(self.loao["folds"]).T.to_csv(self.p("tables", "clean_heldout_G1.csv"))
        self.G, self.tables = G, tables
        self.log("GATES", {g: G[g]["status"] for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6")})
        return G, tables

    def validation_gates(self, eps_p=0.5, seed0_g3_status=None):
        """Amendment 4, A4.6: binding G2, G3, G4 and G6 on the validation seed. G0's assertions run as always;
        G1 and G5 are not evaluated here (their seed-0 values stand); eps_p is fixed by the seed-0 G5."""
        P.require(not os.path.exists(self.p("validation_gates.json")), "validation gates already computed: run once only")
        P.require({"clean", f"noise-{eps_p}", f"AT-{eps_p}"} <= set(self.variants), "validation needs clean, noise and AT at eps_p")
        fam, S = self.fam_E, self.S
        pm = lambda d, idx=None: P.primary_mean_pp(P.family_rates(d if idx is None else d[idx], fam if idx is None else fam[idx]))
        dets = {v: {k: np.asarray(x, bool) for k, x in self.att[v][1].items()} for v in self.variants}
        R2_S = {v: {e: pm(d[f"A1c_{e}"] & d[f"A2_{e}"], S) for e in P.EPS_A3} for v, d in dets.items()}
        R3_S = {v: {e: P.primary_mean_pp(P.family_rates((d[f"A1c_{e}"] & d[f"A2_{e}"])[S] & d[f"A3S_{e}"], fam[S]))
                    for e in P.EPS_A3} for v, d in dets.items()}
        A1c = {e: pm(dets["clean"][f"A1c_{e}"]) for e in P.EPS_EVAL}
        A2 = {v: {e: pm(d[f"A2_{e}"]) for e in P.EPS_EVAL} for v, d in dets.items()}
        times = {"t_clean": float(self.tlogs["clean"]["seconds"]),
                 "t_noise": float(np.mean([self.tlogs[v]["seconds"] for v in self.variants if v.startswith("noise")])),
                 "t_at": float(np.mean([self.tlogs[v]["seconds"] for v in self.variants if v.startswith("AT")])),
                 "t_eval": float(np.mean([self.att[v][0]["eval_seconds"] for v in self.variants]))}
        res = {"projection_fallbacks": self.proj.fallbacks, "DR_A1c": A1c, "DR_A2": A2["clean"],
               "DR_A2x2_0.5": pm(dets["clean"]["A2x2_0.5"]), "R2_S": R2_S, "R3_S": R3_S,
               "DR_A2_E_eps2": {v: A2[v][2.0] for v in self.variants},
               "at_bug_check": {v: self.tlogs[v].get("bug_check_passed") for v in self.variants if v.startswith("AT")},
               "times": times}
        G = P.evaluate_gates(res, mode="validation", eps_p=eps_p)
        _dump({"plan": P.PLAN_VERSION, "seed": self.seed, "binding": True, "gates": G, "metrics": res},
              self.p("validation_gates.json"))
        self.G = G
        self.log("VALIDATION GATES (binding, A4.6)", {g: G[g]["status"] for g in ("G0", "G2", "G3", "G4", "G6")})
        return G

    def figures(self):
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        os.makedirs(self.p("figures"), exist_ok=True)
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for v in self.variants:
            ax.plot(P.EPS_EVAL, [self.tables["R2_E_pp"][v][e] for e in P.EPS_EVAL], marker="o", label=v)
        ax.set_xscale("log"); ax.set_xlabel("ε (standardised signed-log units, L∞)")
        ax.set_ylabel("Detection after attack, % (mean of 4 primary families)")
        ax.set_title(f"Pilot seed 0, 1D-CNN: worst case of A1-compliant and A2 on E\n{P.PLAN_VERSION}", fontsize=8)
        ax.set_ylim(-2, 102); ax.grid(alpha=.3); ax.legend(fontsize=8)
        fig.tight_layout(); fig.savefig(self.p("figures", "robustness_R2_E.png"), dpi=150); plt.close(fig)
        fig, ax = plt.subplots(figsize=(6, 4))
        x = np.arange(len(P.PRIMARY_FAMS))
        ours = [self.loao["folds"][f]["detection"] * 100 for f in P.PRIMARY_FAMS]
        ref = [P.ZARO_SEED0["loao"][f] * 100 for f in P.PRIMARY_FAMS]
        ax.bar(x - .2, ref, .4, label="Zaro (2026) seed 0"); ax.bar(x + .2, ours, .4, label="This pilot, seed 0")
        ax.set_xticks(x); ax.set_xticklabels(P.PRIMARY_FAMS); ax.set_ylabel("Held-out detection, % (clean 1D-CNN)")
        ax.set_title(f"G1 reproduction check\n{P.PLAN_VERSION}", fontsize=8); ax.legend(fontsize=8)
        fig.tight_layout(); fig.savefig(self.p("figures", "G1_reproduction.png"), dpi=150); plt.close(fig)
        self.log("figures saved")
