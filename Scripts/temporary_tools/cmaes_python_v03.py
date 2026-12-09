#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CMA-ES V13 : optimisation des 52 paramètres ajustables du réseau spinal complet.

52 ajustables (get_adjustable_params du backend, marqueurs <param>_status dans
V0.json descending_commands) :
    - 14 I_set  (stimulations SET de tous les neurones)  : bornes [-20, +20]
    - 8  GO     (CurrentOn des interneurones)            : bornes [-20, +20]
    - 30 g_max  (synapses g_max)                         : bornes [0, 40]

Conventions Daniel (inchangées) :
    - coût CMA = mse (varmse + slowMvtP + otherP) + coactP (100/100)
    - validité : varmse < 1, amplitude >= 10°, endangle <= 120°, stabilisé
    - span CMA = 1.0 (VOLONTAIRE : CMA restreint lui-même l'exploration via sa
      covariance ; un span réduit est réservé au rGEP)
    - bornes par catégorie (param_bounds de cmaes_python_parallel.py)

x0 = défauts V0 (bassin profond d'origine du V0), strictement intérieurs.
Usage : python cmaes_python_V13.py [--sigma 0.08] [--nb-runs N] [--pop P] [--workers W]
"""

import argparse
import json
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gep_python_backend as gpb
from cmaes_python_parallel import ParallelCmaes, param_bounds

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "Architecture_GEP_python", "Scripts", "json", "V0.json")
STATE = os.path.join(HERE, "cmaes_V13_state.pkl")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sigma", type=float, default=0.08)
    ap.add_argument("--nb-runs", type=int, default=2000,
                    help="budget total de simulations")
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--x0", default=None,
                    help="json {param: valeur réelle} ; défaut = défauts V0")
    ap.add_argument("--out", default=os.path.join(HERE, "cmaes_V13_result.json"))
    args = ap.parse_args()

    backend = gpb.PyBackend(V0)
    names = list(backend.get_adjustable_params())   # 52 ajustables
    assert len(names) == 52, f"attendu 52 ajustables, trouvé {len(names)}"
    stim_go = [n for n in names if n.endswith("_St2.CurrentOn")]
    stim_set = [n for n in names if n.endswith(".I_set")]
    syn = [n for n in names if ".g_max" in n]
    print(f"CMA V13 : {len(names)} ajustables "
          f"({len(stim_set)} I_set + {len(stim_go)} GO + {len(syn)} g_max) "
          f"sur {args.workers or os.cpu_count()} workers", flush=True)

    # ---- x0 : dAcfauts V0 normalisAcs, strictement intAcrieurs, bornAcs ----
    if not args.x0 and os.path.exists(os.path.join(HERE, "cmaes_V13_best_params.json")):
        args.x0 = os.path.join(HERE, "cmaes_V13_best_params.json")
        print("x0 = warm restart from previous best:", args.x0, flush=True)
    if args.x0:
        with open(args.x0) as f:
            real0 = json.load(f)
        missing = [n for n in names if n not in real0]
        assert not missing, f"x0 incomplet, manque: {missing}"
    else:
        real0 = {}
        for n in names:
            path = backend.mapping[n]
            sub = backend.dic_model
            for k in path:
                sub = sub[k]
            real0[n] = float(sub)
    x0 = []
    for n in names:
        rmin, rmax = param_bounds(n)
        v = min(max(float(real0[n]), rmin), rmax)   # clamp aux bornes Daniel
        x0.append(min(max((v - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    opt = ParallelCmaes(names, coactP_weight=100.0, aim_amp=60.0,
                        workers=args.workers)
    t0 = time.time()
    # ---- CMA-ES manuel (générations complètes) + état périodique ----
    from cma import CMAEvolutionStrategy
    es = CMAEvolutionStrategy(x0, args.sigma,
                              {"bounds": [0.0, 1.0], "seed": 0,
                               "popsize": args.pop, "verbose": -9})
    while not es.stop() and opt.sim_nb < args.nb_runs:
        xs = es.ask()
        errs = opt.eval_population(xs)
        es.tell(xs, errs)
        dtm = (time.time() - t0) / 60.0
        eta = dtm / max(opt.sim_nb, 1) * (args.nb_runs - opt.sim_nb)
        print(f"  gen {es.countiter:3d}: pop évaluée ({opt.sim_nb}/{args.nb_runs} sims, "
              f"{dtm:.1f} min, ETA {eta:.0f} min) best err={opt.best['err']:.4f} "
              f"valides={len(opt.valid_runs)}", flush=True)
        with open(STATE, "wb") as f:
            pickle.dump({"best": opt.best, "valid_runs": opt.valid_runs,
                         "sim_nb": opt.sim_nb, "nb_runs": args.nb_runs,
                         "t0": t0}, f)
    dt = time.time() - t0

    print("\n================ RÉSULTAT CMA V13 ================")
    print(f"{opt.sim_nb} simulations en {dt/60:.1f} min "
          f"({dt/max(opt.sim_nb,1):.1f} s/sim effective)")
    print(f"meilleur err={opt.best['err']:.4f}")
    print(f"  mse={opt.best.get('mse', 0):.4f} coactP={opt.best.get('coactP', 0):.3f} "
          f"valide={opt.best.get('valid')}")
    bhv = opt.best.get("bhv", {})
    print(f"  amplitude={bhv.get('amplitude', 0):.2f}° "
          f"speed={bhv.get('max_speed', 0):.1f}°/s durée={bhv.get('duration', 0):.2f}s")
    print("  paramètres réels du meilleur:")
    for k in sorted(opt.best["params"]):
        print(f"    {k}: {opt.best['params'][k]:.4g}")
    print(f"comportements valides (varmse<1) dans le run: {len(opt.valid_runs)}")

    with open(args.out, "w") as f:
        json.dump({"best": {k: v for k, v in opt.best.items() if k != "x"},
                   "param_names": names,
                   "valid_runs": opt.valid_runs,
                   "total_sims": opt.sim_nb, "duration_s": dt,
                   "sigma": args.sigma, "popsize": args.pop,
                   "x0_source": args.x0 or "defaults_V0"}, f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    main()
