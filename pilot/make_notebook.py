"""Builds pilot_seed0.ipynb (run: python pilot/make_notebook.py)."""
import json, os

TAG = "pilot-v1.0"
cells = []
md = lambda s: cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})
code = lambda s: cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(f"""
# Pilot, seed 0 (1D-CNN): adversarial training and unseen attack families

Governing plan: `ANALYSIS_PLAN.md` v1.0 plus `AMENDMENTS.md` 1-3 (tag `plan-v1.0-approved`, DOI 10.5281/zenodo.24941650).
Code: tag `{TAG}` of github.com/Maidul-057/unseen-nids.

**This is only the pilot**, not the full experiment: seed 0; all five variants on the all-known fold; the clean model
on the six held-out folds (G1 only). No noise or AT model is ever scored on a held-out family here.

Statuses: **PASS**, **GATE-FAIL**, **UNINFORMATIVE** (gates), **ERROR** (software or data problem: the run is invalid,
nothing is interpreted). Run the cells in order. If Colab disconnects, run everything again from the top:
finished stages load from Drive and are not repeated.
""")
md("## 1. Settings, Drive and code")
code(f"""
ZIP_PATH = "/content/drive/MyDrive/at-unseen-nids/data/CICIDS2017_improved.zip"   # verified dataset zip
OUT_DIR  = "/content/drive/MyDrive/at-unseen-nids/pilot/seed0"                    # all outputs (resumable)
REPO_DIR = "/content/unseen-nids"
CODE_TAG = "{TAG}"

from google.colab import drive
drive.mount("/content/drive")
import os, subprocess, sys
if not os.path.exists(REPO_DIR):
    subprocess.run(["git", "clone", "--quiet", "--branch", CODE_TAG, "--depth", "1",
                    "https://github.com/Maidul-057/unseen-nids.git", REPO_DIR], check=True)
print(subprocess.run(["git", "-C", REPO_DIR, "log", "-1", "--format=%H %d"], capture_output=True, text=True).stdout)
sys.path.insert(0, os.path.join(REPO_DIR, "pilot"))
""")
code("""
import json, time, traceback
import pilot_lib as P, pilot_run as R

def stage(name, fn):
    \"\"\"Runs one stage. Any exception = ERROR: recorded in OUT_DIR/errors/ and the notebook stops.\"\"\"
    t = time.time()
    try:
        out = fn()
        print(f"[{name}] done in {time.time() - t:.0f}s")
        return out
    except Exception as e:
        os.makedirs(os.path.join(OUT_DIR, "errors"), exist_ok=True)
        kind = "integrity/assertion (PilotError)" if isinstance(e, P.PilotError) else "software exception"
        rec = {"stage": name, "status": "ERROR", "kind": kind, "message": str(e), "traceback": traceback.format_exc(),
               "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        with open(os.path.join(OUT_DIR, "errors", f"{time.strftime('%Y%m%d-%H%M%S')}_{name}.json"), "w") as f:
            json.dump(rec, f, indent=1)
        raise SystemExit(f"ERROR in stage '{name}' ({kind}): {e}\\nThis is not a gate result. Nothing is interpreted.")

pilot = R.Pilot(REPO_DIR, ZIP_PATH, OUT_DIR)
cfg, env = stage("setup", pilot.setup)
env
""")
md("## 2. Dataset: checksums, Zaro's loader, counts, hashes, split (G0)")
code('stage("data", pilot.data); pilot.split["sizes"]')
md("## 3. Projection unit test (Amendment 1)")
code('stage("projector_test", pilot.projector_test)')
md("## 4. Train the five all-known variants (checkpoints saved; AT bug check)")
code('stage("train_all_known", pilot.train_all_known)')
md("## 5. Freeze thresholds on benign validation (before any test score), then clean detection and test FPR")
code("""
stage("thresholds", pilot.thresholds)
ce = stage("clean_eval", pilot.clean_eval)
import pandas as pd
pd.DataFrame({v: {"known 4-family mean (pp)": ce[v]["known_pp"], "test FPR": ce[v]["test_fpr"], "AUROC": ce[v]["auroc"]}
              for v in P.VARIANTS}).T
""")
md("## 6. Clean model on the six held-out folds (for G1 only)")
code('lo = stage("loao_clean", pilot.loao_clean); pd.DataFrame(lo["folds"]).T')
md("## 7. Attacks: A1-faithful, A1-compliant, A2, A2x2, A3 on S (longest stage, resumable per variant)")
code('_ = stage("attacks", pilot.attacks)')
md("## 8. Gates")
code("""
G, T = stage("gates", pilot.gates)
stage("figures", pilot.figures)
pd.DataFrame([{"gate": g, "status": G[g]["status"]} for g in ("G0", "G1", "G2", "G3", "G4", "G5", "G6")])
""")
code("""
for g in ("G1", "G2", "G3", "G4", "G5", "G6"):
    print(g, json.dumps(G[g], indent=1, default=str)[:1500], "\\n")
print("Blocking gates (G0-G2) all PASS:", G["blocking_pass"])
""")
code("""
from IPython.display import Image, display
display(Image(os.path.join(OUT_DIR, "figures", "G1_reproduction.png")))
display(Image(os.path.join(OUT_DIR, "figures", "robustness_R2_E.png")))
pd.DataFrame(T["R2_E_pp"])
""")
md("""
## What to do next
Send `gates.json`, `log.txt` and the `tables/` folder from the output folder. Nothing in the plan is changed because
of these numbers: a GATE-FAIL goes to the go/no-go decision of the plan; a methodological flaw would need a written
amendment before anything else is run.
""")

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
for c in nb["cells"]:
    c["source"] = [l + "\n" for l in c["source"].split("\n")]
    c["source"][-1] = c["source"][-1].rstrip("\n")
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pilot_seed0.ipynb")
json.dump(nb, open(path, "w"), indent=1)
print("wrote", path)
