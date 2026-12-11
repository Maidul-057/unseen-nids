"""Pilot implementation for the pre-registered study.

Governing documents (repository github.com/Maidul-057/unseen-nids, tag plan-v1.0-approved,
Zenodo DOI 10.5281/zenodo.24941650):
  ANALYSIS_PLAN.md (frozen v1.0) as modified by AMENDMENTS.md (Amendments 1-3).
Section references in comments (e.g. "A1.2") point to those documents.

What this pilot does (v1.0 s10.1, A2.8, A3.5):
  seed 0, 1D-CNN only;
  all-known fold: clean, noise-0.2, AT-0.2, noise-0.5, AT-0.5;
  held-out folds: the CLEAN model only (reproduction check G1).
What it never does: score a noise or AT model on a held-out family (v1.0 s6.3 item 5).

Status vocabulary (A1.8, A2.6): PASS, GATE-FAIL, UNINFORMATIVE, ERROR.
Any failed assertion raises PilotError, which the notebook records as ERROR.
"""
import hashlib, importlib.util, json, os, sys, time, zipfile
import numpy as np
import pandas as pd

PLAN_VERSION = ("v1.0 + Amendments 1-3 (approved, tag plan-v1.0-approved); Amendment 4 PROPOSED, NOT APPROVED "
                "(redefines A2 after the pilot G2 GATE-FAIL)")

# ---------------------------------------------------------------- frozen constants
SHA = {  # v1.0 s3.1, s11
    "zip": "97fdb91d339e2d8cf5627f981b831e5e7e400b981c58181c451a38fd03c48883",
    "friday.csv": "ebd499e6f23bd59f9cb81bec28178491b02b925fa5640a24215c9437d79482d0",
    "monday.csv": "51fe5dc962626efb4ae70dce0303072fb780da0932822b651202ee9c2fbc1aff",
    "thursday.csv": "78a4d11eaf473d099e30e71ddb01e0f38218e844c0a9cdd36602145d674af482",
    "tuesday.csv": "e2a0a5b631dfc6b455cc9f9a88b944110637d70a7f74171473925f76f38b6b0c",
    "wednesday.csv": "bf46c5f3c792e8817381f724511229569606918eaf07ac986d7a2592b6341bc2",
    "zaro_experiment.py": "8c4127b3c9601edc1662b3f44a63f798816e0fe15673b58676a20fffb32fc53d",
    "zaro_results_main.csv": "276169f01dc2955d09d73b785408e38de550496f69c37b56c7a64c24a2f127ed",
    "feature_order": "d86829b3b85c3e8f41f64a08533e238642259244af58b9efae36fcb67e660270",   # A1.5
    "modifiable_subset": "3432f78d85ba55fce8023bb71a64a3e540afb9ac595e1655ee9e39c43ecbb178",  # A1.5
}
EXPECTED_ROWS = {"raw": 2099976, "after_nan": 2099971, "kept": 1715197}   # v1.0 s3.2
EXPECTED_FAMILIES = {"BENIGN": 1432904, "DoS": 171634, "DDoS": 95144, "PortScan": 7695,
                     "BruteForce": 6933, "Botnet": 736, "WebAttack": 104, "Infiltration": 36, "Heartbleed": 11}
N_FEATURES, N_MODIFIABLE = 82, 42
FAMS = ["DoS", "DDoS", "PortScan", "BruteForce", "Botnet", "WebAttack"]   # trained / held out (v1.0 s3.5)
PRIMARY_FAMS = ["DoS", "DDoS", "PortScan", "BruteForce"]                    # primary mean (v1.0 s8.2)
SEED = 0
KIND = "cnn"                                                                # primary model (v1.0 s4)
VARIANTS = ["clean", "noise-0.2", "AT-0.2", "noise-0.5", "AT-0.5"]          # v1.0 s5, A1.1
EPS_EVAL = [0.05, 0.1, 0.2, 0.5, 1.0, 2.0]                                  # A2.8 item 9
EPS_GATE2 = [0.05, 0.1, 0.2, 0.5]                                           # A2.3 G2(i)
EPS_A3 = [0.2, 0.5]                                                         # A2.8 item 9
RHO, AT_STEPS = 0.5, 10                                                     # v1.0 s5
A2_STEPS, A2_RESTARTS = 50, 5                                               # v1.0 s7.3
S_PER_FAMILY, S_SEED_OFFSET = 500, 777                                      # A1.3
TOL_Z = 1e-9                                                                # A1.2 item 6
GPU_HOURS_BUDGET = 15.0                                                     # v1.0 s10.2 G6

# Zaro's published seed-0 values for the clean 1D-CNN (computed from zaro_results_main.csv, checked at runtime)
ZARO_SEED0 = {"in_dist_ALL": 0.9996, "loao": {"DoS": 0.0244, "DDoS": 1.0000, "PortScan": 0.0567, "BruteForce": 0.0000}}

# Feature-control audit classes (FEATURE_CONTROL_AUDIT.md), used only to label |dz| shares (A2.2, A3.5 item 10)
AUDIT_CLASS = {"Fwd Header Length": "direct"}
for _f in ["Total Fwd Packet", "Total Length of Fwd Packet", "Fwd Packet Length Max", "Fwd Packet Length Min",
           "Fwd Packet Length Mean", "Fwd Packet Length Std", "Fwd Segment Size Avg", "Fwd Act Data Pkts",
           "Fwd IAT Total", "Fwd IAT Mean", "Fwd IAT Std", "Fwd IAT Max", "Fwd IAT Min"]:
    AUDIT_CLASS[_f] = "costly"
for _f in ["Fwd Packets/s", "Subflow Fwd Packets", "Subflow Fwd Bytes", "Flow Duration", "Flow Bytes/s", "Flow Packets/s",
           "Flow IAT Mean", "Flow IAT Max", "Flow IAT Std", "Flow IAT Min", "Packet Length Max", "Packet Length Min",
           "Packet Length Mean", "Packet Length Std", "Packet Length Variance", "Average Packet Size"]:
    AUDIT_CLASS[_f] = "victim-dependent"
for _f in ["Fwd Bytes/Bulk Avg", "Fwd Packet/Bulk Avg", "Fwd Bulk Rate Avg", "Active Mean", "Active Std", "Active Max",
           "Active Min", "Idle Mean", "Idle Std", "Idle Max", "Idle Min", "Total TCP Flow Time"]:
    AUDIT_CLASS[_f] = "unresolved"


class PilotError(Exception):
    """A software, data or integrity failure: the run is invalid (status ERROR, A1.8)."""


def require(cond, msg):
    if not bool(cond):
        raise PilotError(msg)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def sha256_text(lines):
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


class Logger:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)

    def __call__(self, *a):
        s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
        print(s, flush=True)
        with open(self.path, "a") as f:
            f.write(s + "\n")


# ---------------------------------------------------------------- data (v1.0 s3, A1.5)
def prepare_dataset(zip_path, data_dir, log):
    """Verify the zip and the five CSVs by SHA-256, extracting only if needed (A2.8 item 1)."""
    require(os.path.exists(zip_path), f"dataset zip not found: {zip_path}")
    got = sha256_file(zip_path)
    require(got == SHA["zip"], f"zip checksum mismatch: {got}")
    log("zip checksum OK")
    os.makedirs(data_dir, exist_ok=True)
    names = ["friday.csv", "monday.csv", "thursday.csv", "tuesday.csv", "wednesday.csv"]
    if not all(os.path.exists(os.path.join(data_dir, n)) for n in names):
        with zipfile.ZipFile(zip_path) as z:
            for n in z.namelist():
                base = os.path.basename(n)
                if base in names:
                    with z.open(n) as src, open(os.path.join(data_dir, base), "wb") as dst:
                        while True:
                            b = src.read(1 << 24)
                            if not b:
                                break
                            dst.write(b)
    for n in names:
        p = os.path.join(data_dir, n)
        require(os.path.exists(p), f"missing {n} after extraction")
        g = sha256_file(p)
        require(g == SHA[n], f"checksum mismatch for {n}: {g}")
    extra = [f for f in os.listdir(data_dir) if f.endswith(".csv") and f not in names]
    require(not extra, f"unexpected CSV files in {data_dir}: {extra} (Zaro's loader reads every CSV)")
    log("all five CSV checksums OK")


def prepare_dataset_from_csvs(src_dir, data_dir, log):
    """For platforms that unpack the zip on upload (Kaggle datasets): the zip itself is then not available, so
    its container checksum cannot be checked. The five CSVs, which are the data actually loaded, are verified by
    the same SHA-256 values as in prepare_dataset() and linked (not copied or changed) into data_dir."""
    names = ["friday.csv", "monday.csv", "thursday.csv", "tuesday.csv", "wednesday.csv"]
    found = {}
    for root, _, files in os.walk(src_dir):
        for f in files:
            if f in names:
                require(f not in found, f"{f} found twice under {src_dir}")
                found[f] = os.path.join(root, f)
    require(set(found) == set(names), f"CSV files missing under {src_dir}: {sorted(set(names) - set(found))}")
    os.makedirs(data_dir, exist_ok=True)
    extra = [f for f in os.listdir(data_dir) if f.endswith(".csv") and f not in names]
    require(not extra, f"unexpected CSV files in {data_dir}: {extra} (Zaro's loader reads every CSV)")
    for n in names:
        g = sha256_file(found[n])
        require(g == SHA[n], f"checksum mismatch for {n}: {g}")
        dst = os.path.join(data_dir, n)
        if not os.path.exists(dst):
            os.symlink(found[n], dst)
        require(sha256_file(dst) == SHA[n], f"linked {n} does not match")
    log("zip not available (platform unpacked it on upload): zip container checksum not checked; "
        "all five CSV checksums OK")


def import_zaro(repo_dir, data_dir, out_dir, log):
    """Import the vendored, hash-pinned copy of Zaro's experiment.py as a module (MIT licence)."""
    path = os.path.join(repo_dir, "third_party", "zaro", "experiment.py")
    got = sha256_file(path)
    require(got == SHA["zaro_experiment.py"], f"Zaro experiment.py hash mismatch: {got}")
    saved = sys.argv
    sys.argv = ["experiment.py", "--data", data_dir, "--out", out_dir, "--models", KIND, "--seeds", str(SEED)]
    try:
        spec = importlib.util.spec_from_file_location("zaro_experiment", path)
        Z = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(Z)
    finally:
        sys.argv = saved
    require(Z.args.epochs == 10 and Z.args.fpr == 0.01 and Z.args.split == "random" and not Z.args.repair,
            "Zaro defaults differ from the frozen plan")
    log("Zaro module imported; device", Z.DEV)
    return Z


def load_data(Z, data_dir, log):
    """Zaro's own loader (identical rows and order), plus raw labels as metadata only (A2.8 item 1)."""
    df, feats = Z.load()
    require(len(df) == EXPECTED_ROWS["kept"], f"kept rows {len(df)} != {EXPECTED_ROWS['kept']}")
    counts = df.family.value_counts().to_dict()
    require(counts == EXPECTED_FAMILIES, f"family counts differ: {counts}")
    require(len(feats) == N_FEATURES, f"{len(feats)} features")
    mod = [c for c in feats if Z.modifiable(c)]
    require(len(mod) == N_MODIFIABLE, f"{len(mod)} modifiable features")
    require(sha256_text(feats) == SHA["feature_order"], "feature order hash mismatch (A1.5)")
    require(sha256_text(mod) == SHA["modifiable_subset"], "modifiable-subset hash mismatch (A1.5)")
    # raw labels: same file order and concatenation as Z.load(), so the original row index aligns
    labs = [pd.read_csv(os.path.join(data_dir, f), usecols=["Label"])["Label"]
            for f in sorted(os.listdir(data_dir)) if f.endswith(".csv")]
    labs = pd.concat(labs, ignore_index=True)
    require(len(labs) == EXPECTED_ROWS["raw"], f"raw rows {len(labs)} != {EXPECTED_ROWS['raw']}")
    raw_label = labs.loc[df.index].astype(str)
    require(len(raw_label) == len(df) and bool((raw_label.map(Z.family).to_numpy() == df.family.to_numpy()).all()),
            "raw-label alignment check failed")
    df = df.assign(raw_label=raw_label.values)
    log(f"data OK: {len(df)} rows, {len(feats)} features, {len(mod)} in the Zaro-defined modifiable subset")
    return df, feats


def make_split(Z, df, feats, seed, log):
    """Exact replica of Zaro main()'s sampling sequence for one seed (v1.0 s6.1)."""
    rng = np.random.default_rng(seed)
    TR, TE = Z.split_pools(df, seed)
    require(len(set(TR.index) & set(TE.index)) == 0, "train and test pools overlap")
    btr = Z.sample(TR, "BENIGN", Z.args.benign_train, rng)
    bva, btr = btr.iloc[: len(btr) // 5], btr.iloc[len(btr) // 5:]
    bte = Z.sample(TE, "BENIGN", Z.args.benign_test, rng)
    atr = {f: Z.sample(TR, f, Z.args.fam_train, rng) for f in FAMS}
    ate = {f: Z.sample(TE, f, Z.args.fam_test, rng) for f in FAMS}
    sets = [set(btr.index), set(bva.index), set(bte.index)]
    require(not (sets[0] & sets[1]) and not (sets[0] & sets[2]) and not (sets[1] & sets[2]),
            "benign train/validation/test overlap")
    for f in FAMS:
        require(not (set(atr[f].index) & set(ate[f].index)), f"{f} train/test overlap")
    sizes = {"benign_train": len(btr), "benign_val": len(bva), "benign_test": len(bte),
             **{f"train_{f}": len(atr[f]) for f in FAMS}, **{f"test_{f}": len(ate[f]) for f in FAMS}}
    log("split sizes", sizes)
    return {"btr": btr, "bva": bva, "bte": bte, "atr": atr, "ate": ate, "feats": feats, "sizes": sizes}


def fold_training(split, train_fams, held=None):
    dtr = pd.concat([split["btr"]] + [split["atr"][f] for f in train_fams])
    if held is not None:   # v1.0 s6.3 item 1
        require(held not in set(dtr.family), f"LEAKAGE: held-out family {held} in training data")
    X = dtr[split["feats"]].to_numpy(np.float64)
    y = (dtr.family != "BENIGN").to_numpy(int)
    return X, y


# ---------------------------------------------------------------- amended projection (A1.2)
class Projector:
    """Maps any proposed z into the feasible set of A1.2, in float64:
    L-inf ball (controllable features only), training range extended to include x0, integrality and
    triplet order (both only where x0 itself satisfies them, so x0 is always feasible)."""

    def __init__(self, sp, device):
        import torch
        self.t = torch
        f = lambda a: torch.tensor(np.asarray(a, dtype=np.float64), device=device)
        self.mu, self.sd, self.lo, self.hi = f(sp.mu), f(sp.sd), f(sp.lo), f(sp.hi)
        self.mask = torch.tensor(np.asarray(sp.mask, bool), device=device)
        self.isint = torch.tensor(np.asarray(sp.isint, bool), device=device)
        self.trip = list(sp.trip)
        self.device = device
        self.fallbacks = 0

    def toz(self, X):
        T = self.t
        return (T.sign(X) * T.log1p(T.abs(X)) - self.mu) / self.sd

    def toraw(self, Zz):
        T = self.t
        L = Zz * self.sd + self.mu
        return T.sign(L) * T.expm1(T.abs(L))

    def feasibility(self, x0):
        T = self.t
        int_ok = self.isint & self.mask & (x0 == T.round(x0))
        ord_ok = [(x0[:, a] <= x0[:, b]) & (x0[:, b] <= x0[:, c]) for a, b, c in self.trip]
        return int_ok, ord_ok

    def project(self, z, x0, z0, eps):
        T = self.t
        mask = self.mask
        D = T.clamp(z - z0, -eps, eps) * mask
        lo_e, hi_e = T.minimum(self.lo, x0), T.maximum(self.hi, x0)
        Lr = T.where(mask, T.maximum(self.toraw(z0 - eps), lo_e), x0)
        Ur = T.where(mask, T.minimum(self.toraw(z0 + eps), hi_e), x0)
        xi, ordok = self.feasibility(x0)
        Lr = T.where(xi, T.minimum(T.ceil(Lr), x0), Lr)
        Ur = T.where(xi, T.maximum(T.floor(Ur), x0), Ur)
        X = T.where(mask, T.minimum(T.maximum(self.toraw(z0 + D), Lr), Ur), x0)
        X = T.where(xi, T.minimum(T.maximum(T.round(X), Lr), Ur), X)
        for k, (a, b, c) in enumerate(self.trip):
            ok = ordok[k]
            Lb = T.maximum(Lr[:, a], Lr[:, b]); Ub = T.minimum(Ur[:, b], Ur[:, c])
            Lb = T.where(xi[:, b], T.ceil(Lb), Lb); Ub = T.where(xi[:, b], T.floor(Ub), Ub)
            xb = T.minimum(T.maximum(X[:, b], Lb), Ub)
            Ua = T.minimum(Ur[:, a], T.where(xi[:, a], T.floor(xb), xb))
            xa = T.minimum(T.maximum(X[:, a], Lr[:, a]), Ua)
            Lc = T.maximum(Lr[:, c], T.where(xi[:, c], T.ceil(xb), xb))
            xc = T.minimum(T.maximum(X[:, c], Lc), Ur[:, c])
            X[:, a] = T.where(ok, xa, X[:, a]); X[:, b] = T.where(ok, xb, X[:, b]); X[:, c] = T.where(ok, xc, X[:, c])
        for k, (a, b, c) in enumerate(self.trip):   # safety fallback (expected never used)
            bad = ordok[k] & ~((X[:, a] <= X[:, b] + 1e-9) & (X[:, b] <= X[:, c] + 1e-9))
            if bool(bad.any()):
                self.fallbacks += int(bad.sum())
                for j in (a, b, c):
                    X[:, j] = T.where(bad, x0[:, j], X[:, j])
        return X

    def check(self, X, x0, eps, where="projection"):
        """A1.2 item 6: every assertion; a failure is an ERROR."""
        T = self.t
        dz = T.abs(self.toz(X) - self.toz(x0))
        m = self.mask
        excess = float((dz[:, m] - eps).max()) if X.shape[0] else -1.0
        require(excess <= TOL_Z, f"{where}: outside the eps-ball by {excess:.3e} (eps={eps})")
        require(bool((X[:, ~m] == x0[:, ~m]).all()), f"{where}: a non-modifiable feature changed")
        xi, ordok = self.feasibility(x0)
        require(bool(((X == T.round(X)) | ~xi).all()), f"{where}: integrality violated")
        for k, (a, b, c) in enumerate(self.trip):
            okk = (X[:, a] <= X[:, b] + 1e-9) & (X[:, b] <= X[:, c] + 1e-9)
            require(bool((okk | ~ordok[k]).all()), f"{where}: triplet order violated")
        require(bool(T.isfinite(X).all()), f"{where}: non-finite values")


# ---------------------------------------------------------------- models and scores (v1.0 s4, s5, s8.1)
def logits(model, Zf32, device, bs=4096):
    import torch
    out = []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(Zf32), bs):
            out.append(model(torch.as_tensor(Zf32[i:i + bs], device=device)).double().cpu().numpy())
    return np.concatenate(out) if out else np.zeros(0)


def threshold(val_scores):
    """1% validation-FPR threshold (A1.4): validation scores only."""
    return float(np.quantile(np.asarray(val_scores, dtype=np.float64), 0.99))


def train_variant(Z, sp, proj, Xtr, ytr, seed, variant, log, kind=KIND, at_steps=AT_STEPS):
    """Zaro's train_net loop (same init, optimizer, loss, batch order) plus the per-batch perturbation of
    v1.0 s5 for noise-eps and AT-eps. Returns (model, training log)."""
    import torch, torch.nn as nn
    dev = Z.DEV
    eps = 0.0 if variant == "clean" else float(variant.split("-")[1])
    torch.manual_seed(seed)
    m = Z.NETS[kind](Xtr.shape[1]).to(dev)
    opt = torch.optim.Adam(m.parameters(), lr=1e-3)
    pw = torch.tensor((ytr == 0).sum() / max(1, (ytr == 1).sum()), dtype=torch.float32, device=dev)
    lossf = nn.BCEWithLogitsLoss(pos_weight=pw)
    lossr = nn.BCEWithLogitsLoss(reduction="none")
    Zt = torch.tensor(sp.to_z(Xtr), device=dev)
    yt = torch.tensor(ytr, dtype=torch.float32, device=dev)
    X64 = torch.tensor(Xtr, dtype=torch.float64, device=dev)
    Z64 = proj.toz(X64)
    g = torch.Generator(device="cpu").manual_seed(seed)                 # batch order (Zaro)
    gsel = torch.Generator(device="cpu").manual_seed(seed + 5000)       # row selection, same for noise and AT
    gpert = torch.Generator(device="cpu").manual_seed(seed + 6000)      # noise signs / AT random start
    mask = proj.mask
    tlog = {"variant": variant, "eps": eps, "epochs": [], "n_perturbed": 0, "checks": 0}
    t0 = time.time()
    m.train()
    for ep in range(Z.args.epochs):
        perm = torch.randperm(len(Zt), generator=g)
        adv_l, cln_l, nb = 0.0, 0.0, 0
        for i in range(0, len(Zt), 512):
            b = perm[i:i + 512]
            zb, yb = Zt[b], yt[b]
            if variant != "clean":
                u = torch.rand(len(b), generator=gsel).to(dev)
                sel = (yb == 1) & (u < RHO)
                if bool(sel.any()):
                    bi = b.to(dev)[sel]
                    x0, z0 = X64[bi], Z64[bi]
                    if variant.startswith("noise"):
                        s = (torch.randint(0, 2, x0.shape, generator=gpert) * 2 - 1).to(dev, torch.float64)
                        Xp = proj.project(z0 + eps * s * mask, x0, z0, eps)
                    else:
                        r = (torch.rand(x0.shape, generator=gpert, dtype=torch.float64) * 2 - 1).to(dev)
                        Xp = proj.project(z0 + eps * r * mask, x0, z0, eps)
                        alpha = 2.5 * eps / at_steps
                        m.eval()
                        for _ in range(at_steps):
                            z = proj.toz(Xp).detach().requires_grad_(True)
                            gz, = torch.autograd.grad(m(z.float()).sum(), z)
                            Xp = proj.project(z.detach() - alpha * gz.sign() * mask, x0, z0, eps)
                        m.train()
                        with torch.no_grad():
                            adv_l += float(lossr(m(proj.toz(Xp).float()), yb[sel]).mean())
                            cln_l += float(lossr(m(z0.float()), yb[sel]).mean())
                            nb += 1
                    proj.check(Xp, x0, eps, f"train {variant}")
                    tlog["checks"] += 1
                    tlog["n_perturbed"] += int(sel.sum())
                    zb = zb.clone()
                    zb[sel] = proj.toz(Xp).float()
            opt.zero_grad()
            lossf(m(zb), yb).backward()
            opt.step()
        tlog["epochs"].append({"epoch": ep, "adv_loss": adv_l / max(nb, 1) if nb else None,
                               "clean_loss_same_rows": cln_l / max(nb, 1) if nb else None})
    m.eval()
    tlog["seconds"] = time.time() - t0
    log(f"trained {kind} {variant} in {tlog['seconds']:.0f}s; perturbed rows {tlog['n_perturbed']}; "
        f"projection fallbacks so far {proj.fallbacks}")
    return m, tlog


def at_bug_check(tlog):
    """A1.1 bug check, operationalised: the AT adversarial loss falls from the first to the last epoch."""
    e = [x["adv_loss"] for x in tlog["epochs"] if x["adv_loss"] is not None]
    return len(e) >= 2 and e[-1] < e[0]


# ---------------------------------------------------------------- attacks (A2.3, v1.0 s7.3)
def _batches(n, bs):
    return [(i, min(i + bs, n)) for i in range(0, n, bs)]


def attack_a1_faithful(Z, m, sp, X):
    """Zaro's craft(), unchanged: 10 steps of eps/4, no random start, his projection (comparability only)."""
    return {eps: Z.craft(m, sp, X, eps, 10) for eps in EPS_EVAL}


def pgd(m, proj, X, eps, steps, alpha, random_start, restarts, every_step, gen, dev, bs=4096):
    """Compliant PGD in z-space on the modifiable subset; returns raw adversarial X (min logit over restarts)."""
    import torch
    mask = proj.mask
    out = np.empty_like(X)
    for i, j in _batches(len(X), bs):
        x0 = torch.tensor(X[i:j], dtype=torch.float64, device=dev)
        z0 = proj.toz(x0)
        best_x, best_s = x0.clone(), None
        for r in range(restarts):
            if random_start:
                z = z0 + (torch.rand(x0.shape, generator=gen, dtype=torch.float64).to(dev) * 2 - 1) * eps * mask
                Xp = proj.project(z, x0, z0, eps); z = proj.toz(Xp)
            else:
                z = z0.clone()
            for _ in range(steps):
                z = z.detach().requires_grad_(True)
                gz, = torch.autograd.grad(m(z.float()).sum(), z)
                z = z.detach() - alpha * gz.sign() * mask
                if every_step:
                    Xp = proj.project(z, x0, z0, eps); z = proj.toz(Xp)
                else:
                    z = z0 + torch.clamp(z - z0, -eps, eps)
            Xp = proj.project(z, x0, z0, eps)
            proj.check(Xp, x0, eps, "pgd output")
            with torch.no_grad():
                s = m(proj.toz(Xp).float()).double()
            if best_s is None:
                best_x, best_s = Xp, s
            else:
                better = s < best_s
                best_x = torch.where(better[:, None], Xp, best_x); best_s = torch.where(better, s, best_s)
        out[i:j] = best_x.cpu().numpy()
    return out


def attack_a1_compliant(m, proj, X, eps, dev):
    return pgd(m, proj, X, eps, steps=10, alpha=eps / 4, random_start=False, restarts=1, every_step=False, gen=None, dev=dev)


def attack_a2_v1(m, proj, X, eps, dev, gen, steps=A2_STEPS, restarts=A2_RESTARTS):
    """A2 as defined up to Amendment 3 (full projection every step). Superseded by Amendment 4; kept for the record."""
    return pgd(m, proj, X, eps, steps=steps, alpha=2.5 * eps / steps, random_start=True, restarts=restarts,
               every_step=True, gen=gen, dev=dev)


def attack_a2(m, proj, X, eps, dev, gen, steps=A2_STEPS, restarts=A2_RESTARTS, bs=4096):
    """A2 as defined by Amendment 4 (= A2r-best of pilot/DIAGNOSTIC_G2.md): random start; each step moves in z
    and is kept inside the eps-box and the continuous range [min(lo, x0), max(hi, x0)] on the modifiable subset;
    after every step the iterate is fully projected (Amendment 1), scored, and the lowest-logit feasible point over
    all steps and restarts is returned."""
    import torch as T
    mask = proj.mask
    out = np.empty_like(X)
    alpha = 2.5 * eps / steps
    for i, j in _batches(len(X), bs):
        x0 = T.tensor(X[i:j], dtype=T.float64, device=dev)
        z0 = proj.toz(x0)
        zL = T.where(mask, T.maximum(z0 - eps, proj.toz(T.minimum(proj.lo, x0))), z0)
        zU = T.where(mask, T.minimum(z0 + eps, proj.toz(T.maximum(proj.hi, x0))), z0)
        best_x, best_s = None, None
        for _ in range(restarts):
            u = (T.rand(x0.shape, generator=gen, dtype=T.float64).to(dev) * 2 - 1) * eps * mask
            z = T.minimum(T.maximum(z0 + u, zL), zU)
            for _ in range(steps):
                z = z.detach().requires_grad_(True)
                gz, = T.autograd.grad(m(z.float()).sum(), z)
                z = T.minimum(T.maximum(z.detach() - alpha * gz.sign() * mask, zL), zU)
                Xn = proj.project(z, x0, z0, eps)
                with T.no_grad():
                    s = m(proj.toz(Xn).float()).double()
                if best_s is None:
                    best_x, best_s = Xn.clone(), s
                else:
                    b = s < best_s
                    best_x = T.where(b[:, None], Xn, best_x); best_s = T.where(b, s, best_s)
        proj.check(best_x, x0, eps, "A2 output")
        out[i:j] = best_x.cpu().numpy()
    return out


def attack_a3(m, proj, X, eps, dev, rng, passes=2):
    """SimBA-style coordinate search (Zaro's design) with the amended projection after every candidate."""
    import torch
    x0 = torch.tensor(X, dtype=torch.float64, device=dev)
    z0 = proj.toz(x0)
    zc = z0.clone()
    score = lambda zz: m(proj.toz(proj.project(zz, x0, z0, eps)).float()).double()
    with torch.no_grad():
        best = score(zc)
        idx = np.flatnonzero(proj.mask.cpu().numpy())
        for _ in range(passes):
            for jj in rng.permutation(idx):
                for d in (eps, -eps):
                    cand = zc.clone(); cand[:, jj] = z0[:, jj] + d
                    s = score(cand)
                    better = s < best
                    zc[better, jj] = cand[better, jj]; best = torch.where(better, s, best)
    Xp = proj.project(zc, x0, z0, eps)
    proj.check(Xp, x0, eps, "A3 output")
    return Xp.cpu().numpy()


def realised_norms(sp, X0, Xa):
    """Per-flow realised L-inf |dz| on the modifiable subset, in float64 (A2.3)."""
    L = lambda X: (np.sign(X) * np.log1p(np.abs(X)) - sp.mu) / sp.sd
    dz = np.abs(L(Xa) - L(X0))
    # 1e-5 in z: ignores float32 round-trip error inside Zaro's craft(); counts real changes only
    return dz[:, sp.mask].max(1), (dz[:, ~sp.mask] > 1e-5).any(1)


def dz_shares_by_class(sp, feats, X0, Xa):
    """Share of total |dz| per audit class (A2.2 diagnostic; feature-space only, not attacker control)."""
    L = lambda X: (np.sign(X) * np.log1p(np.abs(X)) - sp.mu) / sp.sd
    dz = np.abs(L(Xa) - L(X0))
    tot = dz[:, sp.mask].sum()
    out = {}
    for j, c in enumerate(feats):
        if sp.mask[j]:
            out[AUDIT_CLASS.get(c, "unlisted")] = out.get(AUDIT_CLASS.get(c, "unlisted"), 0.0) + float(dz[:, j].sum())
    return {k: (v / tot if tot > 0 else float("nan")) for k, v in out.items()}


# ---------------------------------------------------------------- metrics (v1.0 s8, A1.3, A2.6)
def family_rates(detected, fam_of, fams=FAMS):
    return {f: float(detected[fam_of == f].mean()) for f in fams if (fam_of == f).any()}


def primary_mean_pp(rates):
    return 100.0 * float(np.mean([rates[f] for f in PRIMARY_FAMS]))


def draw_subset_S(fam_of, seed):
    """A1.3: common subset S, min(500, n_f) per family, drawn before any attack."""
    rng = np.random.default_rng(seed + S_SEED_OFFSET)
    idx = []
    for f in FAMS:
        pos = np.flatnonzero(fam_of == f)
        idx.append(np.sort(rng.choice(pos, size=min(S_PER_FAMILY, len(pos)), replace=False)))
    return np.concatenate(idx)


# ---------------------------------------------------------------- gates (v1.0 s10, A1.7, A2.3, A2.6, A3.3-A3.4)
def gate(status, **detail):
    return {"status": status, **detail}


def evaluate_gates(res, mode="pilot", eps_p=None):
    """res: dict assembled by the notebook from saved stage outputs. Returns {gate: {status, numbers...}}.
    mode "pilot": all gates (v1.0 s10.2 as amended). mode "validation" (Amendment 4, A4.6): G2, G3, G4 and G6 on the
    validation seed, with eps_p fixed by the seed-0 G5; G1 and G5 are not evaluated (their seed-0 values stand)."""
    G = {}
    G["G0"] = gate("PASS", note="all checksums, counts, hashes, disjointness, leakage and projection assertions held "
                                "(any failure would have stopped the run as ERROR)",
                   projection_fallbacks=res["projection_fallbacks"])
    if mode == "validation":
        require(eps_p in (0.2, 0.5), "validation mode needs eps_p from the seed-0 G5")
        G["G1"] = gate("NOT EVALUATED", note="seed-0 pilot value stands (PASS)")
        G["G5"] = gate("NOT EVALUATED", note="seed-0 pilot value stands (PASS; primary eps 0.5)")
        return _gates_attack(G, res, eps_p, blocking=("G0", "G2"))

    # G1 reproduction (v1.0 s10.2)
    ind = res["clean_in_dist_ALL"]
    lo = res["clean_loao"]
    d_ind = abs(ind - ZARO_SEED0["in_dist_ALL"]) * 100
    d_fam = {f: abs(lo[f] - ZARO_SEED0["loao"][f]) * 100 for f in PRIMARY_FAMS}
    ok1 = d_ind <= 1.0 and all(v <= 5.0 for v in d_fam.values())
    G["G1"] = gate("PASS" if ok1 else "GATE-FAIL", in_dist_ALL=ind, diff_pp=round(d_ind, 3),
                   loao=lo, diff_loao_pp={k: round(v, 3) for k, v in d_fam.items()},
                   criteria="in-dist within 1 pp; held-out per primary family within 5 pp of Zaro seed 0")

    # G5 first: it can switch the primary budget (A1.7, A3.4)
    K = res["known_detection_pp"]          # variant -> equal-weight 4-family mean, pp
    fpr = res["test_fpr"]                  # variant -> measured test FPR (fraction)
    drop = K["clean"] - K["AT-0.5"]
    fpr_ok = all(0.005 <= v <= 0.02 for v in fpr.values())
    g5_pass = drop <= 5.0 and fpr_ok
    eps_p = 0.2 if drop > 15.0 else 0.5
    G["G5"] = gate("PASS" if g5_pass else "GATE-FAIL", known_pp=K, AT05_drop_pp=round(drop, 3), test_fpr=fpr,
                   fpr_window_ok=fpr_ok, primary_eps=eps_p,
                   note="test-FPR window is a diagnostic; thresholds are never recalibrated (A1.4)")
    return _gates_attack(G, res, eps_p, blocking=("G0", "G1", "G2"))


def _gates_attack(G, res, eps_p, blocking):
    at, nz = f"AT-{eps_p}", f"noise-{eps_p}"

    # G2 (A2.3), clean model, equal-weight 4-family mean on E, pp
    a1c, a2, a2x2 = res["DR_A1c"], res["DR_A2"], res["DR_A2x2_0.5"]
    i_ok = {e: a2[e] <= a1c[e] + 0.5 for e in EPS_GATE2}
    ii = abs(a2x2 - a2[0.5])
    iii = a2[2.0]
    ok2 = all(i_ok.values()) and ii < 2.0 and iii < 10.0
    G["G2"] = gate("PASS" if ok2 else "GATE-FAIL", i_A2_le_A1c_plus_0_5=i_ok, A2=a2, A1c=a1c,
                   ii_abs_diff_A2x2_vs_A2_at_0_5=round(ii, 3), iii_A2_at_2_0=round(iii, 3))

    # G3 (A2.6 with eps_p, A3.4): three-attack metric on S
    R3 = res["R3_S"]                        # variant -> eps -> pp
    H = 100.0 - R3["clean"][eps_p]
    if H < 10.0:
        G["G3"] = gate("UNINFORMATIVE", H=round(H, 3), primary_eps=eps_p, R3_S={v: R3[v][eps_p] for v in R3})
    else:
        gstar = min(20.0, 0.5 * H)
        dc, dn = R3[at][eps_p] - R3["clean"][eps_p], R3[at][eps_p] - R3[nz][eps_p]
        G["G3"] = gate("PASS" if (dc >= gstar and dn >= gstar) else "GATE-FAIL", H=round(H, 3), g_star=round(gstar, 3),
                       gain_vs_clean=round(dc, 3), gain_vs_noise=round(dn, 3), primary_eps=eps_p)
    G["G3"]["AT_bug_check_passed"] = res["at_bug_check"][at]

    # G4 (A2.6 with eps_p, A3.4) on the primary AT variant
    R2S = res["R2_S"]
    parts, any_fail, all_uninf = {}, False, True
    for e in sorted({0.2, eps_p}):
        room = R2S[at][e]
        gap = R2S[at][e] - R3[at][e]
        if room < 10.0:
            parts[e] = {"status": "UNINFORMATIVE", "room": round(room, 3), "gap": round(gap, 3)}
        else:
            all_uninf = False
            st = "PASS" if gap <= 5.0 else "GATE-FAIL"
            any_fail |= st == "GATE-FAIL"
            parts[e] = {"status": st, "room": round(room, 3), "gap": round(gap, 3)}
    b = res["DR_A2_E_eps2"][at]
    b_ok = b < 10.0
    st4 = "GATE-FAIL" if (not b_ok or any_fail) else ("UNINFORMATIVE" if all_uninf else "PASS")
    G["G4"] = gate(st4, part_a=parts, part_b_A2_eps2_pp=round(b, 3), part_b_ok=b_ok,
                   primary_robustness_metric="R2 on E" if st4 == "PASS" else "R3 on S")

    # G6 (A3.3, A3.4): depends on G3 (AT-1.0 is only added if G3 is GATE-FAIL)
    G["G6"] = extrapolate_compute(res["times"], G["G3"]["status"], eps_p)
    G["blocking_pass"] = all(G[g]["status"] == "PASS" for g in blocking)
    G["blocking_gates_checked"] = list(blocking)
    return G


def extrapolate_compute(times, g3_status, eps_p):
    """A3.3/A3.4: full-plan GPU-hour estimate from measured pilot times (seconds).
    times: t_clean, t_noise, t_at (per training, 1D-CNN), t_eval (all attacks for one all-known model).
    Assumptions (stated in the output): MLP costs <= 1D-CNN; RF runs on CPU and is excluded from GPU hours."""
    tc, tn, ta, te = times["t_clean"], times["t_noise"], times["t_at"], times["t_eval"]
    plan = {
        "CNN primary (10 seeds x 5 folds x clean/noise/AT at eps_p)": 50 * tc + 50 * tn + 50 * ta + 30 * te,
        "CNN secondary variants (5 seeds x 7 folds x noise/AT at other eps)": 35 * tn + 35 * ta + 10 * te,
        "CNN Botnet/WebAttack folds, primary variants (5 seeds)": 10 * tc + 10 * tn + 10 * ta,
        "MLP (5 seeds x 7 folds x 5 variants)": 35 * tc + 70 * tn + 70 * ta + 25 * te,
        "Temporal check (1 seed, clean + AT-eps_p, 5 folds)": 5 * tc + 5 * ta,
        "30-feature sensitivity (A2 only, clean + AT, 10 seeds)": 20 * 0.5 * te,
    }
    if g3_status == "GATE-FAIL":
        plan["AT-1.0 + noise-1.0 (5 seeds x 7 folds)"] = 35 * tn + 35 * ta + 10 * te
    at_trainings = {"CNN primary": 50, "CNN secondary": 35, "CNN Botnet": 10, "MLP": 70, "Temporal": 5, "AT-1.0": 35}
    hours = {k: v / 3600 for k, v in plan.items()}
    total = sum(hours.values())

    def cut_k(h):   # AT steps K 10 -> 5: an AT training costs about (1 + K) clean-equivalent passes
        saving_per_at = ta * (1 - (1 + 5) / (1 + AT_STEPS)) / 3600
        out = dict(h)
        for k in out:
            for p, n in at_trainings.items():
                if k.startswith(p):
                    out[k] -= n * saving_per_at
        return out

    order = [("drop AT-1.0", lambda h: {k: v for k, v in h.items() if not k.startswith("AT-1.0")}),
             ("drop 30-feature sensitivity", lambda h: {k: v for k, v in h.items() if not k.startswith("30-feature")}),
             ("drop temporal check", lambda h: {k: v for k, v in h.items() if not k.startswith("Temporal")}),
             ("MLP to 3 seeds", lambda h: {k: (v * 3 / 5 if k.startswith("MLP") else v) for k, v in h.items()}),
             ("primary to the A3.3 fallback (planning value 5 seeds)",
              lambda h: {k: (v / 2 if k.startswith("CNN primary") else v) for k, v in h.items()}),
             ("AT steps K 10 -> 5 (all AT variants)", cut_k)]
    cuts, cur = [], dict(hours)
    for name, fn in order:
        if sum(cur.values()) <= GPU_HOURS_BUDGET:
            break
        cur = fn(cur)
        cuts.append(name)
    final = sum(cur.values())
    status = "PASS" if total <= GPU_HOURS_BUDGET else "GATE-FAIL"
    return {"status": status, "estimated_T4_hours_full_plan": round(total, 2), "budget": GPU_HOURS_BUDGET,
            "by_block_hours": {k: round(v, 2) for k, v in hours.items()},
            "cuts_needed_in_order": cuts if status == "GATE-FAIL" else [],
            "hours_after_cuts": round(final, 2), "fits_after_cuts": final <= GPU_HOURS_BUDGET,
            "measured_seconds": times, "primary_eps": eps_p,
            "assumptions": "MLP training/eval time <= 1D-CNN; RF on CPU, not counted; attack-eval time from the pilot"}
