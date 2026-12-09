#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CMA-ES V3 — X0 = meilleur comportement 62° du CMA V2, fenêtre de co-activation
affinée (t=8s à t=10s selon Daniel), pénalités GEP complètes.

Objectif : converger vers 60° SANS co-activation résiduelle et SANS butée.
Hérite de ParallelCmaes (multiprocessing) pour tourner sur N coeurs.

Usage :
    python cmaes_python_V3.py [--sigma 0.04] [--nb-runs 120] [--workers 12]
"""

import argparse
import json
import os
import sys
import time

import numpy as np
from cma import CMAEvolutionStrategy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gep_python_backend as gpb
from gep_python_backend import movement_analysis
from cmaes_python_parallel import param_bounds, evaluate_worker

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "Architecture_GEP_python", "Scripts", "json", "V0.json")
X0_FILE = os.path.join(HERE, "x0_best62.json")


class ParallelCmaesV3:
    """CMA-ES parallèle avec fenêtre de co-activation 8-10s (via evaluate_worker
    de cmaes_python_parallel qui appelle gep_penalities mise à jour)."""

    def __init__(self, param_names, x0_real, coactP_weight=100.0, aim_amp=60.0,
                 workers=None):
        self.param_names = param_names
        self.coactP_weight = coactP_weight
        self.aim_amp = aim_amp
        self.workers = workers or max(1, (os.cpu_count() or 2))
        self.sim_nb = 0
        self.best = {"err": 1e12, "params": None, "x": None}
        self.valid_runs = []
        self.history = []

    def to_real(self, xnorm):
        real = {}
        for name, xi in zip(self.param_names, xnorm):
            rmin, rmax = param_bounds(name)
            real[name] = rmin + float(xi) * (rmax - rmin)
        return real

    def eval_population(self, xs):
        from multiprocessing import Pool
        jobs = []
        for x in xs:
            params = self.to_real(x)
            jobs.append((params, 5.0, 10.0, self.coactP_weight, self.aim_amp))
        with Pool(self.workers) as pool:
            results = pool.map(evaluate_worker, jobs)
        errs = []
        for x, r in zip(xs, results):
            self.sim_nb += 1
            r["x"] = list(x)
            r["params"] = self.to_real(x)
            r["sim_nb"] = self.sim_nb
            if r.get("valid"):
                self.valid_runs.append({"sim_nb": r["sim_nb"], "mse": r.get("mse", 1e6),
                                        "amplitude": r["bhv"].get("amplitude", 0.0),
                                        "max_speed": r["bhv"].get("max_speed", 0.0),
                                        "coactP": r.get("coactP", 0.0),
                                        "xnorm": list(x)})
            if r["err"] < self.best["err"]:
                self.best = dict(r)
            errs.append(r["err"])
        return errs

    def run(self, x0, sigma, nbevals, popsize=None):
        import pickle
        es = CMAEvolutionStrategy(x0, sigma,
                                  {"bounds": [0.0, 1.0], "seed": 1,
                                   "popsize": popsize or 12, "verbose": -9})
        while not es.stop() and self.sim_nb < nbevals:
            xs = es.ask()
            errs = self.eval_population(xs)
            es.tell(xs, errs)
            print(f"  gen {es.countiter:3d}: {self.sim_nb} sims | "
                  f"best err={self.best['err']:.3f} | valides={len(self.valid_runs)}",
                  flush=True)
            with open(os.path.join(HERE, "cmaes_v3_state.pkl"), "wb") as f:
                pickle.dump({"best": self.best, "valid_runs": self.valid_runs,
                             "sim_nb": self.sim_nb}, f)
        return es


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sigma", type=float, default=0.04)
    ap.add_argument("--nb-runs", type=int, default=120)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "cmaes_python_V3_result.json"))
    ap.add_argument("--x0", default=None,
                    help="json des params réels du X0 (défaut: best du CMA V2)")
    args = ap.parse_args()

    # X0 = json fourni (params réels) ou best du CMA V2
    if args.x0:
        d0 = json.load(open(args.x0))
        best_params = d0["best"]["params"] if "best" in d0 else d0
        param_names = list(best_params.keys())
    else:
        res2 = json.load(open(os.path.join(HERE, "cmaes_python_V2_result.json")))
        best_params = res2["best"]["params"]
        param_names = res2["param_names"]
    x0 = []
    for name in param_names:
        rmin, rmax = param_bounds(name)
        x0.append(min(max((best_params[name] - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    print(f"X0 = meilleur 62° du CMA V2 ({len(param_names)} params)")
    print(f"sigma={args.sigma}, pop={args.pop}, budget={args.nb_runs} sims, "
          f"workers={args.workers or os.cpu_count()}")

    opt = ParallelCmaesV3(param_names, x0, coactP_weight=100.0, aim_amp=60.0,
                          workers=args.workers)
    t0 = time.time()
    es = opt.run(x0, args.sigma, args.nb_runs, popsize=args.pop)
    dt = time.time() - t0

    print("\n================ RÉSULTAT V3 ================")
    print(f"{opt.sim_nb} simulations en {dt/60:.1f} min ({dt/opt.sim_nb:.1f} s/sim eff.)")
    b = opt.best
    print(f"meilleur err={b['err']:.3f} | mse(varmse)={b.get('mse', 0):.3f} "
          f"coactP={b.get('coactP', 0):.3f}")
    bhv = b.get("bhv", {})
    print(f"amplitude={bhv.get('amplitude', 0):.2f}° speed={bhv.get('max_speed', 0):.1f}°/s "
          f"durée={bhv.get('duration', 0):.2f}s")
    if "penalities" in b:
        print("pénalités:", {k: round(v, 3) for k, v in b["penalities"].items()})
    print(f"valides dans le run: {len(opt.valid_runs)}")
    print("paramètres réels:")
    for k, v in b["params"].items():
        print(f"  {k}: {v:.4g}")

    with open(args.out, "w") as f:
        json.dump({"best": {k: v for k, v in b.items() if k != "x"},
                   "param_names": param_names,
                   "valid_runs": opt.valid_runs,
                   "total_sims": opt.sim_nb, "duration_s": dt}, f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    main()
