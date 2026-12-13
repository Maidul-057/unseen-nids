"""Builds main_study_kaggle.ipynb: the main study, resumable across Kaggle sessions (run: python study/make_main_notebook.py).
Session 1 inputs: the dataset + the seed-10 validation output. Session k > 1: also the previous session's output."""
import json, os

TAG = "main-v1.0"            # created when the main-study code and config are frozen, before any main run
cells = []
def add(kind, text):
    lines = text.strip("\n").split("\n")
    src = [l + "\n" for l in lines]; src[-1] = src[-1].rstrip("\n")
    c = {"cell_type": kind, "metadata": {}, "source": src}
    if kind == "code":
        c.update({"execution_count": None, "outputs": []})
    cells.append(c)

add("markdown", f"""
# Main study (plan v1.0 + Amendments 1-4), Kaggle T4, resumable

Code and config: tag `{TAG}`. Runs only if the binding seed-10 G0 and G2 are PASS (A4.6).
Each Kaggle session runs jobs for at most ~10.5 hours, saves every finished job, and zips the output.
**Next session:** add the previous session's output as an input and run again; finished jobs are skipped.
When the log says `ALL JOBS DONE`, run `study/analysis.py` once (last cell runs it automatically).
Inputs: dataset `cicids2017-improved`; the seed-10 validation notebook's output; from session 2 on, this notebook's
previous output. Accelerator **GPU T4 x2**, Internet **On**. Run with Save Version → Save & Run All.
""")
add("code", f"""
CODE_TAG = "{TAG}"
REPO_DIR = "/tmp/unseen-nids"
OUT_DIR  = "/kaggle/working/main"
DATA_DIR = "/tmp/data"
STOP_AFTER_HOURS = 10.5

import os, subprocess, sys, shutil, json, glob
if not os.path.exists(REPO_DIR):
    subprocess.run(["git", "clone", "--quiet", "--branch", CODE_TAG, "--depth", "1",
                    "https://github.com/Maidul-057/unseen-nids.git", REPO_DIR], check=True)
print(subprocess.run(["git", "-C", REPO_DIR, "log", "-1", "--format=%H %d"], capture_output=True, text=True).stdout)
sys.path.insert(0, os.path.join(REPO_DIR, "pilot")); sys.path.insert(0, os.path.join(REPO_DIR, "study"))
import pilot_lib as P, main_lib as M

ZIP_PATH, CSV_SRC, VAL, PREV = None, None, None, []
for root, dirs, files in os.walk("/kaggle/input"):
    for f in files:
        fp = os.path.join(root, f)
        if os.path.getsize(fp) == 343549013 and P.sha256_file(fp) == P.SHA["zip"]:
            ZIP_PATH = fp
        if f == "friday.csv":
            CSV_SRC = os.path.dirname(fp)
        if f == "validation_gates.json":
            VAL = fp
    if os.path.basename(root) == "jobs" and os.path.basename(os.path.dirname(root)) == "main":
        PREV.append(os.path.dirname(root))
print("zip:", ZIP_PATH, "| csv:", CSV_SRC, "| seed-10 gates:", VAL, "| previous sessions:", PREV)
assert ZIP_PATH or CSV_SRC, "Dataset not found"
assert VAL, "Seed-10 validation output not found: Add Input → the validation notebook's output"

G = json.load(open(VAL))["gates"]
cfg = M.config_from_validation(G)                 # refuses unless seed-10 G0 and G2 are PASS
frozen = json.load(open(os.path.join(REPO_DIR, "study", "main_config.json")))
assert {{k: frozen[k] for k in cfg}} == cfg, f"frozen main_config.json differs from the seed-10 result: {{frozen}} vs {{cfg}}"
print("config:", cfg)

os.makedirs(OUT_DIR, exist_ok=True)
for prev in PREV:                                   # resume: bring finished jobs from earlier sessions
    for sub in ("jobs", "attacks", "checkpoints"):
        if os.path.isdir(os.path.join(prev, sub)):
            shutil.copytree(os.path.join(prev, sub), os.path.join(OUT_DIR, sub), dirs_exist_ok=True)
shutil.copy(VAL, os.path.join(OUT_DIR, "validation_gates_seed10.json"))

import torch
gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
print("GPU:", gpu); assert gpu and "T4" in gpu, "Set Accelerator to 'GPU T4 x2'"
torch.backends.cudnn.deterministic, torch.backends.cudnn.benchmark = True, False
""")
add("code", """
import time, traceback
log = P.Logger(os.path.join(OUT_DIR, "log.txt"))
try:
    ctx = M.load_context(REPO_DIR, ZIP_PATH, CSV_SRC, DATA_DIR, OUT_DIR, log)
    jobs = M.build_jobs(**cfg)
    log(f"{len(jobs)} jobs in the plan")
    finished = M.run_all(ctx, jobs, OUT_DIR, log, stop_after_hours=STOP_AFTER_HOURS)
except Exception as e:
    os.makedirs(os.path.join(OUT_DIR, "errors"), exist_ok=True)
    with open(os.path.join(OUT_DIR, "errors", time.strftime("%Y%m%d-%H%M%S") + ".json"), "w") as f:
        json.dump({"status": "ERROR", "kind": type(e).__name__, "message": str(e), "traceback": traceback.format_exc()}, f, indent=1)
    shutil.make_archive("/kaggle/working/main_outputs", "zip", OUT_DIR)
    raise SystemExit(f"ERROR: {e}")
""")
add("code", """
if finished:
    sys.path.insert(0, os.path.join(REPO_DIR, "study"))
    import analysis
    R = analysis.main(OUT_DIR, os.path.join(OUT_DIR, "validation_gates_seed10.json"), os.path.join(OUT_DIR, "analysis"),
                      eps_p=cfg["eps_p"])
    print(open(os.path.join(OUT_DIR, "analysis", "RESULTS.md")).read())
else:
    print("Not finished: start the next session with this output as an input.")
shutil.make_archive("/kaggle/working/main_outputs", "zip", OUT_DIR)
""")
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"},
                                   "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True}},
      "nbformat": 4, "nbformat_minor": 4}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main_study_kaggle.ipynb")
json.dump(nb, open(path, "w"), indent=1)
print("wrote", path)
