"""Software test of the main-study runner and the frozen analysis on SYNTHETIC data only (numbers are meaningless).
Usage: python study/tests/smoke_main.py <repo_dir> <tmp_dir>"""
import json, os, shutil, sys, zipfile
import numpy as np, pandas as pd

repo, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(repo, "pilot")); sys.path.insert(0, os.path.join(repo, "study"))
shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
feats = json.load(open(os.path.join(repo, "feature_order.json")))["features"]
rng = np.random.default_rng(0)
LABELS = {"BENIGN": 3000, "BENIGN - Attempted": 60, "DoS Hulk": 400, "DDoS": 400, "Portscan": 150,
          "Infiltration - Portscan": 150, "FTP-Patator": 300, "Botnet": 200, "Web Attack - Brute Force": 120,
          "Infiltration": 10, "Heartbleed": 5}
rows = []
for k, (lab, n) in enumerate(LABELS.items()):
    shift = 0 if lab.startswith("BENIGN") else (k % 6) + 1
    X = np.round(np.abs(rng.normal(50 + 25 * shift, 40, size=(n, len(feats)))) * rng.uniform(0.5, 3, len(feats)))
    d = pd.DataFrame(X, columns=feats); d["Label"] = lab; rows.append(d)
D = pd.concat(rows, ignore_index=True).sample(frac=1, random_state=1).reset_index(drop=True)
for c in ["id", "Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port", "Attempted Category"]:
    D[c] = 0
D["Timestamp"] = "2017-07-03 09:00:00"
names = ["friday.csv", "monday.csv", "thursday.csv", "tuesday.csv", "wednesday.csv"]
os.makedirs(os.path.join(tmp, "csv"))
for i in range(5):
    D.iloc[i::5].to_csv(os.path.join(tmp, "csv", names[i]), index=False)

import pilot_lib as P, main_lib as M, analysis as A
for n in names:                                   # swap integrity constants for the synthetic ones (tests only)
    P.SHA[n] = P.sha256_file(os.path.join(tmp, "csv", n))
orig_import, orig_load = P.import_zaro, P.load_data
def import_small(*a, **k):
    Z = orig_import(*a, **k)
    Z.args.benign_train, Z.args.benign_test, Z.args.fam_train, Z.args.fam_test, Z.args.epochs = 1500, 600, 200, 80, 2
    return Z
def load_small(Z, data_dir, log):
    P.EXPECTED_ROWS = {"raw": len(D), "kept": None}
    df, fe = Z.load()
    P.EXPECTED_ROWS["kept"] = len(df); P.EXPECTED_FAMILIES = df.family.value_counts().to_dict()
    P.SHA["feature_order"] = P.sha256_text(fe); P.SHA["modifiable_subset"] = P.sha256_text([c for c in fe if Z.modifiable(c)])
    P.N_FEATURES, P.N_MODIFIABLE = len(fe), sum(Z.modifiable(c) for c in fe)
    return orig_load(Z, data_dir, log)
P.import_zaro, P.load_data = import_small, load_small
P.A2_STEPS, P.A2_RESTARTS, P.S_PER_FAMILY = 4, 2, 20
P.EPS_EVAL = [0.2, 0.5, 2.0]

# config from a (fake) binding seed-10 gate file: G6 cuts as in A4.8
G = {"G0": {"status": "PASS"}, "G2": {"status": "PASS"}, "G3": {"status": "PASS"}, "G4": {"status": "GATE-FAIL"},
     "G6": {"status": "GATE-FAIL", "fits_after_cuts": True,
            "cuts_needed_in_order": ["drop AT-1.0", "drop 30-feature sensitivity", "drop temporal check", "MLP to 3 seeds"]}}
cfg = M.config_from_validation(G)
assert cfg == {**cfg, "eps_p": 0.5, "n_mlp_seeds": 3, "include_eps1": False, "include_temporal": False, "include_feat30": False}, cfg
full = M.build_jobs(**cfg)
counts = pd.Series([j["block"] for j in full]).value_counts().to_dict()
assert counts == {"primary": 150, "descriptive": 30, "secondary-eps": 70, "secondary-mlp": 105, "reference-rf": 35}, counts
for bad in ({**G, "G2": {"status": "GATE-FAIL"}},
            {**G, "G6": {**G["G6"], "cuts_needed_in_order": G["G6"]["cuts_needed_in_order"] + ["AT steps K 10 -> 5 (all AT variants)"]}}):
    try:
        M.config_from_validation(bad); raise SystemExit("bad config not refused")
    except P.PilotError as e:
        print("refused:", str(e)[:70])

# small job list for the test: 3 primary seeds, 2 secondary seeds, 1 MLP seed
jobs = M.build_jobs(**{**cfg, "n_mlp_seeds": 1}, primary_seeds=(0, 1, 2), secondary_seeds=(0, 1))
out = os.path.join(tmp, "main")
log = P.Logger(os.path.join(out, "log.txt"))
ctx = M.load_context(repo, None, os.path.join(tmp, "csv"), os.path.join(tmp, "data"), out, log)
# session 1 stops early (time limit), session 2 resumes
assert M.run_all(ctx, jobs, out, log, stop_after_hours=0.0003) is False
n1 = len(os.listdir(os.path.join(out, "jobs")))
mt = {f: os.path.getmtime(os.path.join(out, "jobs", f)) for f in os.listdir(os.path.join(out, "jobs"))}
assert M.run_all(ctx, jobs, out, log, stop_after_hours=99) is True
assert all(os.path.getmtime(os.path.join(out, "jobs", f)) == t for f, t in mt.items()), "finished jobs were re-run"
assert len(os.listdir(os.path.join(out, "jobs"))) == len(jobs)
print(f"resume OK: {n1} jobs in session 1, {len(jobs)} total")
# every held-out job respects leakage rules; RF has no gradient attacks
r = json.load(open(os.path.join(out, "jobs", "rf_s0_clean_allknown.json")))
assert "A3only_S_0.5" not in r and os.path.exists(os.path.join(out, "attacks", "rf_s0_clean_allknown.npz"))
try:
    split = ctx.split(0); P.fold_training(split, P.FAMS, held="DoS"); raise SystemExit("leak not caught")
except P.PilotError:
    pass
# frozen analysis
vg = os.path.join(tmp, "vg.json"); json.dump({"seed": 10, "binding": True, "gates": G}, open(vg, "w"))
R = A.main(out, vg, os.path.join(tmp, "analysis"), eps_p=0.5, primary_seeds=(0, 1, 2))
assert R["primary_robustness_metric"] == "R123_S" and R["primary"]["complete"]
assert R["primary_decision"] in ("AT changes held-out detection beyond augmentation", "Augmentation effect, not specific to AT",
                                 "No meaningful effect", "Inconclusive")
assert os.path.exists(os.path.join(tmp, "analysis", "RESULTS.md")) and "rf|clean" in R["allknown_summary"]
assert "orig_R12_E_0.5" in R["allknown_summary"]["cnn|AT-0.5"]
# refuses when seed-10 G2 failed
json.dump({"seed": 10, "binding": True, "gates": {**G, "G2": {"status": "GATE-FAIL"}}}, open(vg, "w"))
try:
    A.main(out, vg, os.path.join(tmp, "a2")); raise SystemExit("analysis ran despite G2 fail")
except P.PilotError as e:
    print("analysis refused:", str(e)[:60])
print("decision (synthetic, meaningless):", R["primary_decision"])
print("MAIN SMOKE TEST PASSED (synthetic data; numbers are meaningless)")
