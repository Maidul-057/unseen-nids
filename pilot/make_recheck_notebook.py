"""Builds pilot_recheck_A4_kaggle.ipynb: a NON-BINDING implementation check of the Amendment-4 code on seed 0
(Amendment 4, A4.6). Binding gates come only from the validation seed (make_validation_notebook.py).
(run: python pilot/make_recheck_notebook.py)."""
import json, os

TAG = "pilot-v1.3"
cells = []
def add(kind, text):
    lines = text.strip("\n").split("\n")
    src = [l + "\n" for l in lines]; src[-1] = src[-1].rstrip("\n")
    c = {"cell_type": kind, "metadata": {}, "source": src}
    if kind == "code":
        c.update({"execution_count": None, "outputs": []})
    cells.append(c)

add("markdown", f"""
# NON-BINDING implementation check of the Amendment-4 code on seed 0 (Kaggle T4)

**Amendment 4 is PROPOSED, NOT APPROVED. Do not run this before approval.**
Code: tag `{TAG}` (created only after approval). This notebook re-runs every attack on the pilot's own seed-0
checkpoints. Because seed 0 is the data on which the corrected A2 was chosen, its gate values are **not binding**
(Amendment 4, A4.6): they only show that the code runs and reproduces the diagnostic. The binding G2, G3, G4 and G6
come from the validation seed 10 (`validation_seed10_kaggle.ipynb`). The pilot's G2 stays GATE-FAIL on record.
Inputs: the dataset **and** the pilot notebook's output. Accelerator **GPU T4 x2**, Internet **On**.
""")
add("code", f"""
CODE_TAG = "{TAG}"
REPO_DIR = "/tmp/unseen-nids"
OUT_DIR  = "/kaggle/working/implcheck_seed0_A4_NONBINDING"
DATA_DIR = "/tmp/data"

import os, subprocess, sys, shutil
if not os.path.exists(REPO_DIR):
    subprocess.run(["git", "clone", "--quiet", "--branch", CODE_TAG, "--depth", "1",
                    "https://github.com/Maidul-057/unseen-nids.git", REPO_DIR], check=True)
print(subprocess.run(["git", "-C", REPO_DIR, "log", "-1", "--format=%H %d"], capture_output=True, text=True).stdout)
sys.path.insert(0, os.path.join(REPO_DIR, "pilot"))
import pilot_lib as P
print(P.PLAN_VERSION)

ZIP_PATH, CSV_SRC, PILOT_IN = None, None, None
for root, dirs, files in os.walk("/kaggle/input"):
    for f in files:
        fp = os.path.join(root, f)
        if os.path.getsize(fp) == 343549013 and P.sha256_file(fp) == P.SHA["zip"]:
            ZIP_PATH = fp
        if f == "friday.csv":
            CSV_SRC = os.path.dirname(fp)
        if f == "allknown_clean.pt" and os.path.basename(root) == "checkpoints":
            PILOT_IN = os.path.dirname(root)
print("zip:", ZIP_PATH, "| csv folder:", CSV_SRC, "| pilot output:", PILOT_IN)
assert ZIP_PATH or CSV_SRC, "Dataset not found: Add Input → Your Datasets → cicids2017-improved"
assert PILOT_IN, "Pilot output not found: Add Input → Your Work → Notebooks → the pilot notebook (notebook7b9935f36a)"

import torch
gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
print("GPU:", gpu)
assert gpu and "T4" in gpu, "Set Accelerator to 'GPU T4 x2', then run again"
""")
add("code", """
# Reuse the pilot's models and A2-free results; everything that involves A2 is recomputed.
assert not os.path.exists(os.path.join(OUT_DIR, "gates.json")), "this re-check has already produced gates in OUT_DIR"
os.makedirs(OUT_DIR, exist_ok=True)
for d in ("checkpoints", "train_logs"):
    shutil.copytree(os.path.join(PILOT_IN, d), os.path.join(OUT_DIR, d), dirs_exist_ok=True)
for f in ("thresholds.json", "clean_eval.json", "loao_clean.json", "split_indices.json"):
    shutil.copy(os.path.join(PILOT_IN, f), OUT_DIR)
print(sorted(os.listdir(OUT_DIR)))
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
        shutil.make_archive("/kaggle/working/implcheck_seed0_A4_NONBINDING_outputs", "zip", OUT_DIR)
        raise SystemExit(f"ERROR in stage '{name}' ({kind}): {e}")

pl = R.Pilot(REPO_DIR, ZIP_PATH, OUT_DIR, data_dir=DATA_DIR, csv_src=CSV_SRC)
stage("setup", pl.setup)
stage("data", pl.data)                       # also checks that the split equals the pilot's split_indices.json
stage("projector_test", pl.projector_test)
stage("load_models", pl.train_all_known)     # loads the pilot checkpoints (no training)
thr = stage("thresholds", pl.thresholds)     # the pilot's frozen thresholds

def check_models():
    for v in P.VARIANTS:
        t = P.threshold(P.logits(pl.models[v], pl.sp.to_z(pl.Xval), pl.Z.DEV))
        P.require(t == thr[v], f"loaded model {v} does not reproduce its frozen threshold ({t} vs {thr[v]})")
    return "all five checkpoints reproduce their frozen thresholds exactly"
print(stage("check_models", check_models))
stage("clean_eval", pl.clean_eval); stage("loao_clean", pl.loao_clean)
stage("attacks", pl.attacks)
G, T = stage("gates", pl.gates)
stage("figures", pl.figures)
""")
add("code", """
print("NON-BINDING implementation check (Amendment 4, A4.6): these statuses decide nothing.")
with open(os.path.join(OUT_DIR, "NON_BINDING.txt"), "w") as f:
    f.write("Seed-0 implementation check under Amendment 4. Not binding (A4.6). Binding gates: validation seed 10.\n")
for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6"):
    print(g, G[g]["status"], "(non-binding)")
print()
for g in ("G2", "G3", "G4", "G6"):
    print(g, json.dumps(G[g], default=str)[:1500], "\\n")
print("(non-binding) blocking gates all PASS:", G["blocking_pass"])
shutil.make_archive("/kaggle/working/implcheck_seed0_A4_NONBINDING_outputs", "zip", OUT_DIR)
""")
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"},
                                   "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True}},
      "nbformat": 4, "nbformat_minor": 4}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pilot_recheck_A4_kaggle.ipynb")
json.dump(nb, open(path, "w"), indent=1)
print("wrote", path)
