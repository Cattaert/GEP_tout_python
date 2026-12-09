#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CMA-ES V6 — minimise err = varmse + coactP + otherP (métrique GEP complète,
getbehavElts → testquality via gep_metrics), selon la convention de Daniel :
    - varmse = mse du mouvement vs SON PROPRE template adapté (hors pénalités)
    - err    = varmse + toutes les pénalités ; un comportement est VALIDE si err<1
Ce n'est plus le mse template-cible du CMA AnimatLab : ici on vise directement
des mouvements « minimum jerk adapté » irréprochables, prêts pour le rGEP.

Usage VM :
    python cmaes_python_V6.py --x0 x0_v5sim33.json --sigma 0.04 --nb-runs 500
        --pop 12 --workers 12
"""

import argparse
import json
import os
import sys
import time

import numpy as np
from cma import CMAEvolutionStrategy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cmaes_python_parallel import param_bounds
from rgep_python_V2 import evaluate_full, make_optset

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--x0", required=True, help="json params réels ou résultat CMA")
    ap.add_argument("--sigma", type=float, default=0.04)
    ap.add_argument("--nb-runs", type=int, default=500)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out", default=os.path.join(HERE, "cmaes_python_V6_result.json"))
    args = ap.parse_args()
    workers = args.workers or max(1, (os.cpu_count() or 2))

    optSet = make_optset(coactP_weight=100.0)

    d0 = json.load(open(args.x0))
    if "best" in d0 and "params" in d0["best"]:
        params_x0 = d0["best"]["params"]
        names = list(d0["param_names"])
    elif "params" in d0:
        params_x0 = d0["params"]
        names = list(params_x0.keys())
    else:
        params_x0 = d0
        names = list(params_x0.keys())

    x0 = []
    for name in names:
        rmin, rmax = param_bounds(name)
        x0.append(min(max((params_x0[name] - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    print(f"CMA V6 (coût = varmse + coactP + otherP, err) — X0={args.x0}")
    print(f"sigma={args.sigma}, pop={args.pop}, budget={args.nb_runs}, workers={workers}",
          flush=True)

    es = CMAEvolutionStrategy(x0, args.sigma,
                              {"bounds": [0.0, 1.0], "seed": 2,
                               "popsize": args.pop, "verbose": -9})
    sim_nb = 0
    best = {"err": 1e12}
    valid_runs = []
    t0 = time.time()
    import pickle

    while not es.stop() and sim_nb < args.nb_runs:
        xs = es.ask()
        jobs = []
        for x in xs:
            params = {}
            for name, xi in zip(names, x):
                rmin, rmax = param_bounds(name)
                params[name] = rmin + float(xi) * (rmax - rmin)
            jobs.append((params, optSet))
        from multiprocessing import Pool
        with Pool(workers) as pool:
            results = pool.map(evaluate_full, jobs)
        errs = []
        for x, r in zip(xs, results):
            sim_nb += 1
            r["sim_nb"] = sim_nb
            r["xnorm"] = list(x)
            errs.append(r["err"])
            if r.get("ok") and r["err"] < 1.0:
                valid_runs.append({"sim_nb": sim_nb, "err": r["err"],
                                   "varmse": r["varmse"], "coactP": r["coactP"],
                                   "amplitude": r["bhv"]["amplitude"],
                                   "max_speed": r["bhv"]["max_speed"],
                                   "xnorm": list(x)})
            if r["err"] < best["err"]:
                best = dict(r)
                # repartir des params ÉVALUÉS (jobs), pas d'une reconstruction
                best["params"] = dict(jobs[(sim_nb - 1) % len(jobs)][0])
        es.tell(xs, errs)
        print(f"  gen {es.countiter:3d}: {sim_nb} sims | best err={best['err']:.4f} "
              f"| valides(err<1)={len(valid_runs)}", flush=True)
        with open(os.path.join(HERE, "cmaes_v6_state.pkl"), "wb") as f:
            pickle.dump({"best": best, "valid_runs": valid_runs,
                         "sim_nb": sim_nb}, f)

    dt = time.time() - t0
    print("\n================ RÉSULTAT V6 ================")
    print(f"{sim_nb} simulations en {dt/60:.1f} min ({dt/max(sim_nb,1):.1f} s/sim eff.)")
    b = best
    print(f"meilleur err={b['err']:.4f} | varmse={b.get('varmse', 0):.4f} "
          f"coactP={b.get('coactP', 0):.3f} otherP={b.get('otherP', 0):.3f}")
    bhv = b.get("bhv", {})
    print(f"amplitude={bhv.get('amplitude', 0):.2f}° speed={bhv.get('max_speed', 0):.1f}°/s "
          f"durée={bhv.get('duration', 0):.2f}s endMvt2T={bhv.get('endMvt2T', 0):.2f}s")
    print(f"comportements valides (err<1) : {len(valid_runs)}")
    with open(args.out, "w") as f:
        json.dump({"best": {k: v for k, v in b.items() if k != "xnorm"},
                   "param_names": names, "valid_runs": valid_runs,
                   "total_sims": sim_nb, "duration_s": dt,
                   "convention": "err = varmse + coactP + otherP ; valide si err<1"},
                  f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    main()
