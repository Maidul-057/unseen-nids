"""Builds validation_seed10_kaggle.ipynb: the BINDING Amendment-4 check of G2, G3, G4 and G6 on the independent
validation seed 10 (Amendment 4, A4.6). Run only after Amendment 4 is approved, and only once.
(run: python pilot/make_validation_notebook.py)."""
import json, os

TAG = "pilot-v1.3"          # created only when Amendment 4 is approved
SEED = 10                   # not the pilot seed (0) and not a main-study seed (0-9)
EPS_P = 0.5                 # fixed by the seed-0 G5 (PASS, drop 0.08 pp)
cells = []
def add(kind, text):
    lines = text.strip("\n").split("\n")
    src = [l + "\n" for l in lines]; src[-1] = src[-1].rstrip("\n")
    c = {"cell_type": kind, "metadata": {}, "source": src}
    if kind == "code":
        c.update({"execution_count": None, "outputs": []})
    cells.append(c)

add("markdown", f"""
# Binding validation of Amendment 4 on seed {SEED} (Kaggle T4)

**Run only after Amendment 4 has been approved, and run it once.** Code: tag `{TAG}`.
Seed {SEED} is used by neither the pilot (seed 0) nor the main study (seeds 0-9). The frozen pipeline trains clean,
noise-{EPS_P} and AT-{EPS_P} from scratch on seed {SEED}; every attack runs once; G2, G3, G4 and G6 are computed as in
Amendment 2 (A2.3, A2.6) with ε_p = {EPS_P} fixed by the seed-0 G5. These statuses are **binding** (A4.6).
If G2 is not PASS, A2 is **not** modified again by inspection (A4.7). Inputs: the dataset only.
Accelerator **GPU T4 x2**, Internet **On**. Run with Save Version → Save & Run All.
""")
add("code", f"""
CODE_TAG = "{TAG}"
SEED     = {SEED}
EPS_P    = {EPS_P}
REPO_DIR = "/tmp/unseen-nids"
OUT_DIR  = "/kaggle/working/validation_seed{SEED}"
DATA_DIR = "/tmp/data"

import os, subprocess, sys, shutil
if not os.path.exists(REPO_DIR):
    subprocess.run(["git", "clone", "--quiet", "--branch", CODE_TAG, "--depth", "1",
                    "https://github.com/Maidul-057/unseen-nids.git", REPO_DIR], check=True)
print(subprocess.run(["git", "-C", REPO_DIR, "log", "-1", "--format=%H %d"], capture_output=True, text=True).stdout)
sys.path.insert(0, os.path.join(REPO_DIR, "pilot"))
import pilot_lib as P
print(P.PLAN_VERSION)

ZIP_PATH, CSV_SRC = None, None
for root, _, files in os.walk("/kaggle/input"):
    for f in files:
        fp = os.path.join(root, f)
        if os.path.getsize(fp) == 343549013 and P.sha256_file(fp) == P.SHA["zip"]:
            ZIP_PATH = fp
        if f == "friday.csv":
            CSV_SRC = os.path.dirname(fp)
print("zip:", ZIP_PATH, "| csv folder:", CSV_SRC)
assert ZIP_PATH or CSV_SRC, "Dataset not found: Add Input → Your Datasets → cicids2017-improved"
assert not os.path.exists(os.path.join(OUT_DIR, "validation_gates.json")), "already run: the validation runs once only"

import torch
gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
print("GPU:", gpu)
assert gpu and "T4" in gpu, "Set Accelerator to 'GPU T4 x2', then run again"
""")
add("code", """
import json, time, traceback
import pilot_run as R

def stage(name, fn):
    t = time.time()
    try:
        out = fn(); print(f"[{name}] done in {time.time() - t:.0f}s"); return out
    except Exception as e:
        os.makedirs(os.path.join(OUT_DIR, "errors"), exist_ok=True)
        kind = "integrity/assertion (PilotError)" if isinstance(e, P.PilotError) else "software exception"
        with open(os.path.join(OUT_DIR, "errors", f"{name}.json"), "w") as f:
            json.dump({"stage": name, "status": "ERROR", "kind": kind, "message": str(e),
                       "traceback": traceback.format_exc()}, f, indent=1)
        shutil.make_archive(f"/kaggle/working/validation_seed{SEED}_outputs", "zip", OUT_DIR)
        raise SystemExit(f"ERROR in stage '{name}' ({kind}): {e}")

pl = R.Pilot(REPO_DIR, ZIP_PATH, OUT_DIR, data_dir=DATA_DIR, csv_src=CSV_SRC,
             seed=SEED, variants=["clean", f"noise-{EPS_P}", f"AT-{EPS_P}"])
stage("setup", pl.setup)
stage("data", pl.data)
stage("projector_test", pl.projector_test)
stage("train", pl.train_all_known)           # clean, noise and AT from scratch; AT bug check -> ERROR if it fails
stage("thresholds", pl.thresholds)           # frozen on benign validation before any test score
stage("clean_eval", pl.clean_eval)
stage("attacks", pl.attacks)                 # A1-faithful, A1c, original A2, corrected A2, A3 on S; A2x2 on clean
G = stage("validation_gates", lambda: pl.validation_gates(eps_p=EPS_P))
""")
add("code", """
print("BINDING validation (Amendment 4, A4.6), seed", SEED)
for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"):
    print(g, G[g]["status"])
for g in ("G2", "G3", "G4", "G6"):
    print(g, json.dumps(G[g], default=str)[:1500], "\\n")
print("Blocking gates checked:", G["blocking_gates_checked"], "all PASS:", G["blocking_pass"])
shutil.make_archive(f"/kaggle/working/validation_seed{SEED}_outputs", "zip", OUT_DIR)
""")
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"},
                                   "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True}},
      "nbformat": 4, "nbformat_minor": 4}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "validation_seed10_kaggle.ipynb")
json.dump(nb, open(path, "w"), indent=1)
print("wrote", path)
