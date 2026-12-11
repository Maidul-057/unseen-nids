"""Software smoke test on SYNTHETIC data only (no real data, no real results).
Runs every pilot stage end to end on tiny fake CSVs with the real schema, on CPU, with the integrity
constants swapped for the synthetic ones. It checks code paths, assertions, resumability and output files;
the numbers it prints mean nothing.  Usage: python pilot/tests/smoke_synthetic.py <repo_dir> <tmp_dir>"""
import json, os, shutil, sys, zipfile
import numpy as np, pandas as pd

repo, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(repo, "pilot"))
shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
feats = json.load(open(os.path.join(repo, "feature_order.json")))["features"]
rng = np.random.default_rng(0)
LABELS = {"BENIGN": 3000, "BENIGN - Attempted": 60, "DoS Hulk": 400, "DDoS": 400, "Portscan": 150,
          "Infiltration - Portscan": 150, "FTP-Patator": 300, "Botnet": 200, "Web Attack - Brute Force": 120,
          "Infiltration": 10, "Heartbleed": 5}
TRIP = [("Fwd Packet Length Min", "Fwd Packet Length Mean", "Fwd Packet Length Max"),
        ("Flow IAT Min", "Flow IAT Mean", "Flow IAT Max"), ("Packet Length Min", "Packet Length Mean", "Packet Length Max"),
        ("Fwd IAT Min", "Fwd IAT Mean", "Fwd IAT Max"), ("Active Min", "Active Mean", "Active Max"),
        ("Idle Min", "Idle Mean", "Idle Max"), ("Bwd Packet Length Min", "Bwd Packet Length Mean", "Bwd Packet Length Max"),
        ("Bwd IAT Min", "Bwd IAT Mean", "Bwd IAT Max")]
rows = []
for k, (lab, n) in enumerate(LABELS.items()):
    shift = 0 if lab.startswith("BENIGN") else (k % 6) + 1
    X = np.round(np.abs(rng.normal(50 + 40 * shift, 30 + 5 * shift, size=(n, len(feats)))) * rng.uniform(0.5, 3, len(feats)))
    X[:, 1::3] += rng.random((n, len(range(1, len(feats), 3)))) * 0.5          # some non-integer columns
    d = pd.DataFrame(X, columns=feats)
    for a, b, c in TRIP:
        if a in d:
            v = np.sort(d[[a, b, c]].to_numpy(), 1); d[a], d[b], d[c] = v[:, 0], v[:, 1], v[:, 2]
    d["Label"] = lab
    rows.append(d)
D = pd.concat(rows, ignore_index=True).sample(frac=1, random_state=1).reset_index(drop=True)
for c in ["id", "Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port", "Attempted Category"]:
    D[c] = 0
D["Timestamp"] = "2017-07-03 09:00:00"
zp = os.path.join(tmp, "fake.zip")
names = ["friday.csv", "monday.csv", "thursday.csv", "tuesday.csv", "wednesday.csv"]
with zipfile.ZipFile(zp, "w") as z:
    for i, part in enumerate([D.iloc[k::5] for k in range(5)]):
        z.writestr(f"CICIDS2017_improved/{names[i]}", part.to_csv(index=False))

import pilot_lib as P
# swap integrity constants for the synthetic ones (THIS IS THE ONLY PLACE THEY ARE CHANGED, AND ONLY IN TESTS)
P.SHA["zip"] = P.sha256_file(zp)
with zipfile.ZipFile(zp) as z:
    os.makedirs(os.path.join(tmp, "ex"))
    z.extractall(os.path.join(tmp, "ex"))
for n in names:
    P.SHA[n] = P.sha256_file(os.path.join(tmp, "ex", "CICIDS2017_improved", n))
os.environ["SMOKE"] = "1"
import pilot_run as R

orig_import = P.import_zaro
def import_small(*a, **k):
    Z = orig_import(*a, **k)
    Z.args.benign_train, Z.args.benign_test, Z.args.fam_train, Z.args.fam_test, Z.args.epochs = 1500, 600, 200, 80, 3
    return Z
P.import_zaro = import_small
orig_load = P.load_data
def load_small(Z, data_dir, log):
    P.EXPECTED_ROWS = {"raw": len(D), "kept": None}
    df, fe = Z.load()
    P.EXPECTED_ROWS["kept"] = len(df)
    P.EXPECTED_FAMILIES = df.family.value_counts().to_dict()
    P.SHA["feature_order"] = P.sha256_text(fe)
    P.SHA["modifiable_subset"] = P.sha256_text([c for c in fe if Z.modifiable(c)])
    P.N_FEATURES, P.N_MODIFIABLE = len(fe), sum(Z.modifiable(c) for c in fe)
    return orig_load(Z, data_dir, log)
P.load_data = load_small
P.A2_STEPS, P.A2_RESTARTS = 6, 2          # small, for speed (the frozen values are 50 and 5)
P.S_PER_FAMILY = 30

def run(out):
    pl = R.Pilot(repo, zp, out, data_dir=os.path.join(tmp, "data"))
    import torch
    real = torch.cuda.is_available
    torch.cuda.is_available = lambda: True            # setup() refuses to run without a GPU
    torch.cuda.get_device_name = lambda i=0: "CPU (smoke test)"
    pl.setup()
    torch.cuda.is_available = real                    # Zaro's DEV must be 'cpu' here
    torch.cuda.empty_cache = lambda: None
    torch.backends.cudnn.deterministic = False
    pl.data(); pl.projector_test(); pl.train_all_known(); pl.thresholds(); pl.clean_eval()
    pl.loao_clean(); pl.attacks(); G, T = pl.gates(); pl.figures()
    return pl, G

out = os.path.join(tmp, "out")
pl, G = run(out)
print({g: G[g]["status"] for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6")}, "fallbacks", pl.proj.fallbacks)
need = ["config.json", "env.json", "split_indices.json", "projector_unit_test.json", "thresholds.json", "clean_eval.json",
        "loao_clean.json", "S_indices.json", "gates.json", "log.txt", "figures/robustness_R2_E.png",
        "figures/G1_reproduction.png", "tables/R3_S_pp.csv", "tables/clean_heldout_G1.csv"]
missing = [f for f in need if not os.path.exists(os.path.join(out, f))]
assert not missing, missing
# resumability: a second run must load everything and give identical gates
mt = {f: os.path.getmtime(os.path.join(out, "checkpoints", f)) for f in os.listdir(os.path.join(out, "checkpoints"))}
pl2, G2 = run(out)
assert {f: os.path.getmtime(os.path.join(out, "checkpoints", f)) for f in mt} == mt, "checkpoints were retrained"
strip = lambda g: json.dumps({k: v for k, v in g.items() if k != "G6"}, sort_keys=True, default=str)
assert strip(G) == strip(G2), "resumed run gave different gates"
# leakage assertion must fire
split = pl.split
try:
    P.fold_training({**split, "atr": {**split["atr"], "DoS": split["atr"]["DoS"]}}, P.FAMS, held="DoS"); raise SystemExit("leak not caught")
except P.PilotError as e:
    print("leakage check fires:", e)
# projection assertion must fire on an out-of-ball point
import torch
x0 = torch.tensor(pl.E[:50], dtype=torch.float64); bad = x0.clone()
j = int(np.flatnonzero(pl.sp.mask)[0]); bad[:, j] = bad[:, j] * 50 + 1000
try:
    pl.proj.check(bad, x0, 0.1, "deliberate"); raise SystemExit("ball violation not caught")
except P.PilotError as e:
    print("projection check fires:", str(e)[:80])
# Kaggle route: unpacked CSVs verified and linked
P.prepare_dataset_from_csvs(os.path.join(tmp, "ex"), os.path.join(tmp, "data_csv"), pl.log)
P.SHA["monday.csv"] = "0" * 64
try:
    P.prepare_dataset_from_csvs(os.path.join(tmp, "ex"), os.path.join(tmp, "data_csv2"), pl.log); raise SystemExit("csv checksum not caught")
except P.PilotError as e:
    print("csv checksum check fires:", str(e)[:60])
# a different output folder with a wrong checksum must be an ERROR
P.SHA["zip"] = "0" * 64
try:
    P.prepare_dataset(zp, os.path.join(tmp, "data"), pl.log); raise SystemExit("checksum not caught")
except P.PilotError as e:
    print("checksum check fires:", str(e)[:60])
# G2 diagnostic: once with the pilot checkpoints, once retraining
P.SHA["zip"] = P.sha256_file(zp); P.SHA["monday.csv"] = P.sha256_file(os.path.join(tmp, "ex", "CICIDS2017_improved", "monday.csv"))
import diagnostic_g2 as DG
r1 = DG.run(pl2, os.path.join(tmp, "diag1"), search_root=out)
assert all("pilot checkpoint" in v["source"] for v in r1["models"].values())
assert all(v["abs_diff"] < 1e-9 for v in [{"abs_diff": abs(r1["models"][k]["threshold"] - pl2.thr[k])} for k in ("clean", "AT-0.5")])
r2 = DG.run(pl2, os.path.join(tmp, "diag2"), search_root=os.path.join(tmp, "nothing"))
assert all("retrained" in v["source"] for v in r2["models"].values())
print("diagnostic OK:", r1["D3_stalling_A2"], {k: r1["D4_clean"][k]["G2i_all"] for k in ("A2r", "A2r-best")})
# Amendment-4 re-check flow: reuse checkpoints and A2-free results, recompute attacks and gates
import torch
oa = os.path.join(tmp, "out_A4"); os.makedirs(oa)
for d in ("checkpoints", "train_logs"):
    shutil.copytree(os.path.join(out, d), os.path.join(oa, d))
for f in ("thresholds.json", "clean_eval.json", "loao_clean.json", "split_indices.json"):
    shutil.copy(os.path.join(out, f), oa)
pa = R.Pilot(repo, zp, oa, data_dir=os.path.join(tmp, "data"))
real = torch.cuda.is_available; torch.cuda.is_available = lambda: True; torch.cuda.get_device_name = lambda i=0: "CPU"
pa.setup(); torch.cuda.is_available = real
pa.data(); pa.projector_test(); pa.train_all_known(); thr = pa.thresholds()
for v in P.VARIANTS:
    assert P.threshold(P.logits(pa.models[v], pa.sp.to_z(pa.Xval), pa.Z.DEV)) == thr[v], v
pa.clean_eval(); pa.loao_clean(); pa.attacks(); GA, _ = pa.gates(); pa.figures()
print("re-check gates:", {g: GA[g]["status"] for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6")})
assert os.path.exists(os.path.join(oa, "tables", "ORIGINAL_ANALYSIS_R2_E_pp.csv")), "original-analysis table missing"
assert "A2v1" in pa.att["clean"][0]["seconds_by_A2_definition"]
# Amendment-4 validation flow (seed 10, three variants, binding gates, run once)
ov = os.path.join(tmp, "val10")
pv = R.Pilot(repo, zp, ov, data_dir=os.path.join(tmp, "data"), seed=10, variants=["clean", "noise-0.5", "AT-0.5"])
torch.cuda.is_available = lambda: True
pv.setup(); torch.cuda.is_available = real
assert json.load(open(os.path.join(ov, "config.json")))["seed"] == 10
pv.data(); pv.projector_test(); pv.train_all_known(); pv.thresholds(); pv.clean_eval(); pv.attacks()
GV = pv.validation_gates(eps_p=0.5)
assert GV["G1"]["status"] == "NOT EVALUATED" and GV["G5"]["status"] == "NOT EVALUATED"
assert GV["blocking_gates_checked"] == ["G0", "G2"]
s0 = set(json.load(open(os.path.join(out, "split_indices.json")))["bte"]); s10 = set(json.load(open(os.path.join(ov, "split_indices.json")))["bte"])
assert s0 != s10, "seed 10 must give a different split"
try:
    pv.validation_gates(eps_p=0.5); raise SystemExit("second validation run not refused")
except P.PilotError as e:
    print("run-once guard fires:", str(e)[:60])
print("validation gates (synthetic):", {g: GV[g]["status"] for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6")})
print("SMOKE TEST PASSED (synthetic data; numbers are meaningless)")
