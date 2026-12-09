"""Builds diagnostic_g2_kaggle.ipynb (run: python pilot/make_diag_notebook.py)."""
import json, os

TAG = "pilot-v1.2"
cells = []
def add(kind, text):
    lines = text.strip("\n").split("\n")
    src = [l + "\n" for l in lines]; src[-1] = src[-1].rstrip("\n")
    c = {"cell_type": kind, "metadata": {}, "source": src}
    if kind == "code":
        c.update({"execution_count": None, "outputs": []})
    cells.append(c)

add("markdown", f"""
# Diagnostic for the pilot G2 GATE-FAIL (Kaggle, T4)

Protocol: `pilot/DIAGNOSTIC_G2.md`, fixed before this run. Code: tag `{TAG}`. **Descriptive only**: nothing here is a
gate or a study result, and no frozen value is changed. Inputs: the dataset **and** the output of the pilot notebook
(for its exact checkpoints). Accelerator **GPU T4 x2**, Internet **On**. Run with Save Version → Save & Run All.
""")
add("code", f"""
CODE_TAG = "{TAG}"
REPO_DIR = "/tmp/unseen-nids"
OUT_DIR  = "/kaggle/working/diag_g2"
DATA_DIR = "/tmp/data"

import os, subprocess, sys
if not os.path.exists(REPO_DIR):
    subprocess.run(["git", "clone", "--quiet", "--branch", CODE_TAG, "--depth", "1",
                    "https://github.com/Maidul-057/unseen-nids.git", REPO_DIR], check=True)
print(subprocess.run(["git", "-C", REPO_DIR, "log", "-1", "--format=%H %d"], capture_output=True, text=True).stdout)
sys.path.insert(0, os.path.join(REPO_DIR, "pilot"))
import pilot_lib as P

ZIP_PATH, CSV_SRC, CKPT = None, None, []
for root, _, files in os.walk("/kaggle/input"):
    for f in files:
        fp = os.path.join(root, f)
        if os.path.getsize(fp) == 343549013 and P.sha256_file(fp) == P.SHA["zip"]:
            ZIP_PATH = fp
        if f == "friday.csv":
            CSV_SRC = os.path.dirname(fp)
        if f.startswith("allknown_") and f.endswith(".pt"):
            CKPT.append(fp)
print("zip:", ZIP_PATH, "| csv folder:", CSV_SRC)
print("pilot checkpoints found:", CKPT or "NONE (models will be retrained; attach the pilot notebook output for exact models)")
assert ZIP_PATH or CSV_SRC, "Dataset not found: Add Input → Your Datasets → cicids2017-improved"

import torch
gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
print("GPU:", gpu)
assert gpu and "T4" in gpu, "Set Accelerator to 'GPU T4 x2', then run again"
""")
add("code", """
import json, time, traceback, shutil
import pilot_run as R, diagnostic_g2 as D

def stage(name, fn):
    t = time.time()
    try:
        out = fn(); print(f"[{name}] done in {time.time() - t:.0f}s"); return out
    except Exception as e:
        os.makedirs(os.path.join(OUT_DIR, "errors"), exist_ok=True)
        with open(os.path.join(OUT_DIR, "errors", f"{name}.json"), "w") as f:
            json.dump({"stage": name, "status": "ERROR", "message": str(e), "traceback": traceback.format_exc()}, f, indent=1)
        shutil.make_archive("/kaggle/working/diag_g2_outputs", "zip", OUT_DIR)
        raise SystemExit(f"ERROR in stage '{name}': {e}")

pl = R.Pilot(REPO_DIR, ZIP_PATH, OUT_DIR, data_dir=DATA_DIR, csv_src=CSV_SRC)
stage("setup", pl.setup); stage("data", pl.data); stage("projector_test", pl.projector_test)
res = stage("diagnostic", lambda: D.run(pl, OUT_DIR))
""")
add("code", """
print(json.dumps(res["models"], indent=1))
print("D1", json.dumps(res["D1_reproduction_pp"], indent=1))
print("D3", json.dumps(res["D3_stalling_A2"], indent=1))
for k in ("A2r", "A2r-best"):
    print(k, {e: round(v["DR_pp"], 3) for e, v in res["D4_clean"][k].items() if isinstance(v, dict) and "DR_pp" in v},
          "G2(i) all:", res["D4_clean"][k]["G2i_all"], "G2(iii):", res["D4_clean"][k]["G2iii_recomputed"])
print("AT-0.5 eps 2.0", res["D4_AT0.5_eps2.0_pp"])
shutil.make_archive("/kaggle/working/diag_g2_outputs", "zip", OUT_DIR)
""")
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"},
                                   "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True}},
      "nbformat": 4, "nbformat_minor": 4}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diagnostic_g2_kaggle.ipynb")
json.dump(nb, open(path, "w"), indent=1)
print("wrote", path)
