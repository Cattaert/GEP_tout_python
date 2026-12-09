#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cmaes_err_cma.py — CMA-ES avec CMA_err comme fonction objectif
(demande Daniel, 27 oct).

CMA_err = mse_cible + coactP + otherP + slowMvtP
        = écart au MOUVEMENT CIBLE INVARIABLE (0° -> 60°, fenêtre fixe)
        + toutes les pénalités. C'est le vrai objectif du CMA (l'ancien code
        minimisait l'écart au template adapté = objectif mobile).

x0 = la graine 305 (meilleur point de départ connu: err 27.31,
dynamique minimum jerk correcte).

Usage :
  python cmaes_err_cma.py [--nb-runs 100] [--sigma 0.05] [--workers 12]
"""
import sys, os, json, copy, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'
MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nb-runs", type=int, default=100)
    ap.add_argument("--sigma", type=float, default=0.05)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--x0", default=None,
                    help="json params réels (défaut: graine 305)")
    ap.add_argument("--out", default="../Simulations/mod52par_with_Ia_Ib/"
                                      "GEP/CMAes_errcma/cmaes_err_cma_result.json")
    args = ap.parse_args()

    import cmaes_python
    cmaes_python.MODEL_PATH = os.path.abspath(args.model)  # workers du Pool
    from cmaes_python import ParallelCmaes, param_bounds
    from cma import CMAEvolutionStrategy

    if args.x0:
        p0 = json.load(open(args.x0))
        print(f"x0 = {args.x0}")
    else:
        d = json.load(open(RESULT))
        entry = d['family'][305]
        p0 = copy.deepcopy(entry['params'])
        print(f"x0 = graine 305 (l'ancienne err = varr_err; la nouvelle "
              f"err_cma sera calculée par les sims)")

    names = list(p0.keys())
    x0 = []
    for n in names:
        rmin, rmax = param_bounds(n)
        v = min(max(float(p0[n]), rmin), rmax)
        x0.append(min(max((v - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    opt = ParallelCmaes(names, coactP_weight=100.0, aim_amp=60.0,
                        workers=args.workers)
    t0 = time.time()
    es = CMAEvolutionStrategy(x0, args.sigma,
                              {"bounds": [0.0, 1.0], "seed": 305,
                               "popsize": args.pop, "verbose": -9})
    HERE = os.path.dirname(os.path.abspath(__file__))
    while not es.stop() and opt.sim_nb < args.nb_runs:
        xs = es.ask()
        errs = opt.eval_population(xs)
        es.tell(xs, errs)
        dtm = (time.time() - t0) / 60.0
        eta = dtm / max(opt.sim_nb, 1) * (args.nb_runs - opt.sim_nb)
        print(f"  gen {es.countiter:3d}: ({opt.sim_nb}/{args.nb_runs} sims, "
              f"{dtm:.0f} min, ETA {eta:.0f} min) best err_cma="
              f"{opt.best['err']:.4f}", flush=True)
        with open(os.path.join(HERE, "cmaes_errcma_state.pkl"), "wb") as f:
            import pickle
            pickle.dump({"best": opt.best, "sim_nb": opt.sim_nb}, f)
        if opt.best.get("params"):
            with open(os.path.join(HERE, "cmaes_errcma_best.json"), "w") as f:
                json.dump(opt.best["params"], f, indent=1)

    dt = time.time() - t0
    print(f"\n=== RÉSULTAT CMA err_cma ===")
    print(f"{opt.sim_nb} sims en {dt/60:.0f} min")
    b = opt.best
    print(f"best err_cma={b['err']:.4f} varmse={b.get('varmse'):.4f} "
          f"coactP={b.get('coactP'):.3f}")
    bh = b.get("bhv", {})
    print(f"startangle={bh.get('startangle', 0):.1f}° "
          f"ampl={bh.get('amplitude', 0):.1f}° "
          f"speed={bh.get('max_speed', 0):.0f}°/s")
    print(f"comportements err_cma<1: {sum(1 for r in opt.all_runs if r.get('err', 1e9) < 1)}")
    print(f"comportements varmse<1: {len(opt.valid_runs)}")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump({"all_runs": opt.all_runs, "total_sims": opt.sim_nb,
                   "duration_s": dt, "sigma": args.sigma,
                   "popsize": args.pop, "x0": "graine 305",
                   "param_names": names},
                  f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
