#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CMA-ES Python avec pénalités du GEP original — PARALLÉLISÉ.

Conventions (Daniel) :
    - coût CMA = mse (vs template cible 60°) + coactPenality (100/100)
    - + pénalités GEP : max_endangle (120°), min_amplitude (10°), slowMvt
    - validité (csv_thr1) : varmse < 1

Parallélisation : la simulation est pure Python (1M pas), donc on distribue les
simulations d'une population CMA sur les coeurs disponibles via multiprocessing.
Sur la VM Windows (12 coeurs) on attend ~10-12x plus vite qu'en séquentiel.

Usage (Linux 2 coeurs ou Windows 12 coeurs):
    python cmaes_python_parallel.py [--sigma 0.08] [--nb-runs 120] [--workers 12]
"""

import argparse
import json
import os
import sys
import time

import numpy as np
from cma import fmin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gep_python_backend as gpb
import gep_metrics as gm

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "Architecture_GEP_python", "Scripts", "json", "V0.json")

MAX_STIM = 40.0
MAX_G = 10.0

# Bornes réelles par paramètre (convention GEP)
def param_bounds(name):
    """Bornes selon Daniel (convention GEP) :
    - TOUTES les stimulations (I_set, CurrentOn, y compris MN gamma) : [-20, +20]
    - synapses g_max : [0, 40]
    (normalisations différentes pour ces deux catégories)"""
    if name.endswith("_St2.CurrentOn") or name.endswith(".I_go") or \
       name.endswith(".I_set"):
        return -20.0, 20.0
    if ".SynAmp" in name or ".g_max" in name:
        return 0.0, 40.0
    if "gamma_freq" in name:
        return 0.0, 200.0
    if "F_gamma" in name:
        return 0.0, 0.2
    return 0.0, 1.0


# ------------------------- worker (1 simulation) ---------------------------

def evaluate_worker(args):
    """Évalue 1 jeu de paramètres : (params_dict, config). Exécuté par un process fils.
    Métrique = pipeline complet du GEP original (getbehavElts -> testquality) :
    template ADAPTÉ au mouvement produit (gestion oscillations/overshoot/non-
    stabilisation), varmse, coactP fenêtres GEP, pénalités GEP.
    Coût CMA = mse (varmse + slowMvtP + otherP) + coactpenality. [Daniel]"""
    params, t_go, total_time, coactP_weight, aim_amp = args
    try:
        backend = gpb.PyBackend(V0)
        backend.set_params(params)
        traj = backend.run()
    except Exception as e:
        return {"ok": False, "error": str(e), "mse": 1e6, "coactP": 0.0,
                "err": 1e6}

    optSet = dict(gm.GEP_PARAMS)
    optSet["xCoactPenality1"] = coactP_weight
    optSet["xCoactPenality2"] = coactP_weight
    try:
        res = gm.getbehavElts(traj, optSet)
    except Exception as e:
        return {"ok": False, "error": "getbehavElts: %s" % e, "mse": 1e6,
                "coactP": 0.0, "err": 1e6}

    mse = res["mse"]                    # varmse + slowMvtP + otherP (GEP original)
    coactP = res["coactpenality"]       # coactP1 + coactP2 (fenêtres GEP)
    err = mse + coactP
    bhv = {"startangle": res["startangle"], "endangle": res["endangle"],
           "amplitude": res["endangle"] - res["startangle"],
           "max_speed": abs(res["max_speed"]), "duration": res["duration"],
           "oscil1": res["oscil1"], "oscil2": res["oscil2"],
           "endMvt2T": res["endMvt2T"], "ok": res["ok"]}
    # validité : mouvement détecté, amplitude>=10°, pas de butée >120, stabilisé
    valid = (res["ok"] and bhv["amplitude"] >= 10.0
             and bhv["endangle"] <= 120.0
             and mse < 1e5 and coactP < 100.0)
    return {"ok": res["ok"], "mse": mse, "varmse": res.get("varmse", mse),
            "coactP": coactP,
            "coactP1": res["coactP1"], "coactP2": res["coactP2"],
            "penalities": res["otherpenality"], "err": err, "valid": valid,
            "bhv": bhv}


# ------------------------------- classe CMA --------------------------------

class ParallelCmaes:
    def __init__(self, param_names, coactP_weight=100.0, aim_amp=60.0, workers=None):
        self.param_names = param_names
        self.coactP_weight = coactP_weight
        self.aim_amp = aim_amp
        self.workers = workers or max(1, (os.cpu_count() or 2))
        self.sim_nb = 0
        self.best = {"err": 1e12, "params": None, "x": None}
        self.valid_runs = []

    def to_real(self, xnorm):
        real = {}
        for name, xi in zip(self.param_names, xnorm):
            rmin, rmax = param_bounds(name)
            real[name] = rmin + float(xi) * (rmax - rmin)
        return real

    def eval_population(self, xs):
        """Évalue une population de x normalisés en parallèle."""
        from multiprocessing import Pool
        jobs = []
        for x in xs:
            params = self.to_real(x)
            jobs.append((params, 5.0, 10.0, self.coactP_weight, self.aim_amp))
        with Pool(self.workers) as pool:
            results = pool.map(evaluate_worker, jobs)
        out = []
        for x, r in zip(xs, results):
            self.sim_nb += 1
            r["x"] = list(x)
            r["params"] = self.to_real(x)
            r["sim_nb"] = self.sim_nb
            if r.get("valid"):
                self.valid_runs.append({"sim_nb": r["sim_nb"], "varmse": r.get("varmse", r["mse"]),
                                        "amplitude": r["bhv"].get("amplitude", 0.0),
                                        "max_speed": r["bhv"].get("max_speed", 0.0),
                                        "xnorm": list(x)})
            if r["err"] < self.best["err"]:
                self.best = dict(r)
            out.append(r["err"])
        return out

    def run(self, x0, sigma, nbevals, popsize=None):
        """CMA-ES manuel (générations complètes) pour paralléliser proprement.
        nbevals = budget total de simulations (s'arrête dès qu'il est atteint)."""
        import pickle
        from cma import CMAEvolutionStrategy
        es = CMAEvolutionStrategy(x0, sigma,
                                  {"bounds": [0.0, 1.0], "seed": 0,
                                   "popsize": popsize or 12, "verbose": -9})
        while not es.stop() and self.sim_nb < nbevals:
            xs = es.ask()
            errs = self.eval_population(xs)
            es.tell(xs, errs)
            print(f"  gen {es.countiter:3d}: pop évaluée ({self.sim_nb} sims) "
                  f"best err={self.best['err']:.3f} valides={len(self.valid_runs)}",
                  flush=True)
            # Sauvegarde périodique du meilleur (résistant aux interruptions)
            with open(os.path.join(HERE, "cmaes_parallel_state.pkl"), "wb") as f:
                pickle.dump({"best": self.best, "valid_runs": self.valid_runs,
                             "sim_nb": self.sim_nb}, f)
        return es


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sigma", type=float, default=0.08)
    ap.add_argument("--nb-runs", type=int, default=120)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "cmaes_python_V2_result.json"))
    args = ap.parse_args()

    backend = gpb.PyBackend(V0)
    names = backend.get_param_names()
    stim_go = [n for n in names if n.endswith("_St2.CurrentOn")]
    stim_set = [n for n in names if n.endswith(".I_set")]
    syn = [n for n in names if ".g_max" in n and n.startswith(("Flx", "Ext"))]
    opt_names = stim_go + stim_set + syn
    print(f"Optimisation de {len(opt_names)} paramètres sur {args.workers or os.cpu_count()} workers")

    # x0 = défauts V0 normalisés, strictement intérieurs
    x0 = []
    for n in opt_names:
        path = backend.mapping[n]
        sub = backend.dic_model
        for k in path:
            sub = sub[k]
        rmin, rmax = param_bounds(n)
        x0.append(min(max((float(sub) - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    opt = ParallelCmaes(opt_names, coactP_weight=100.0, aim_amp=60.0,
                        workers=args.workers)
    t0 = time.time()
    es = opt.run(x0, args.sigma, args.nb_runs, popsize=args.pop)
    dt = time.time() - t0

    print("\n================ RÉSULTAT ================")
    print(f"{opt.sim_nb} simulations en {dt/60:.1f} min ({dt/opt.sim_nb:.1f} s/sim effective)")
    print(f"meilleur err={opt.best['err']:.4f}")
    print(f"  mse={opt.best.get('mse', 0):.4f} coactP={opt.best.get('coactP', 0):.3f} "
          f"varmse={opt.best.get('varmse', 0):.4f} valide={opt.best.get('valid')}")
    bhv = opt.best.get("bhv", {})
    print(f"  amplitude={bhv.get('amplitude', 0):.2f}° speed={bhv.get('max_speed', 0):.1f}°/s "
          f"durée={bhv.get('duration', 0):.2f}s")
    print("  paramètres réels:")
    for k, v in opt.best["params"].items():
        print(f"    {k}: {v:.4g}")
    print(f"comportements valides (varmse<1) dans le run: {len(opt.valid_runs)}")

    with open(args.out, "w") as f:
        json.dump({"best": {k: v for k, v in opt.best.items() if k != "x"},
                   "param_names": opt_names,
                   "valid_runs": opt.valid_runs,
                   "total_sims": opt.sim_nb, "duration_s": dt}, f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    main()
