#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cmaes_graine305.py — CMA-ES 1000 runs partant de la graine 305 améliorée
(demande Daniel, 25 oct).

x0 = graine 305 + les correctifs validés par l'exploration:
  - paquet 2 (FlxGammaStat↑, FlxPn.I_set↓, FlxPn GO↑, FlxIa→Alpha↓, FlxAlpha↓)
  - αSET symétriques ↓ jusqu'à err 11.21 (h1d)
Le modèle json est celui avec afférents (mod52par_with_Ia_Ib).

Usage (station ou serveur):
  python cmaes_graine305.py [--nb-runs 1000] [--sigma 0.05] [--workers 12]
"""
import sys, os, json, copy, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
RESULT_SRC = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'
X0_OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/x0_graine305.json'


def build_x0():
    d = json.load(open(RESULT_SRC))
    p = copy.deepcopy(d['family'][305]['params'])   # graine 305
    # correctifs validés (explore_valides + corrige_h1d, 12 pas αSET)
    PAQUET2 = {"FlxGammaStat.I_set": 2.0, "FlxPn.I_set": -2.0,
               "FlxPn_St2.CurrentOn": 2.0, "FlxIa_FlxAlpha.g_max": -2.0,
               "FlxAlpha.I_set": -2.0}
    for k, v in PAQUET2.items():
        p[k] = p.get(k, 0.0) + v
    # h1d: 12 pas de -1 sur les deux αSET (après les -2 du paquet 2)
    p['FlxAlpha.I_set'] = p['FlxAlpha.I_set'] - 12.0
    p['ExtAlpha.I_set'] = p['ExtAlpha.I_set'] - 12.0
    os.makedirs(os.path.dirname(X0_OUT), exist_ok=True)
    json.dump(p, open(X0_OUT, 'w'), indent=1)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nb-runs", type=int, default=1000)
    ap.add_argument("--sigma", type=float, default=0.05)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(X0_OUT), "cmaes_graine305_result.json"))
    args = ap.parse_args()

    p0 = build_x0()
    print("x0 = graine 305 amelioree (paquet 2 + alphaSET symetriques)")
    print("sauvegarde:", X0_OUT)

    from cma import CMAEvolutionStrategy
    from cmaes_python import ParallelCmaes, param_bounds

    import cmaes_python
    cmaes_python.MODEL_PATH = os.path.abspath(args.model)  # workers du Pool
    names = list(p0.keys())
    # normalise x0 dans les bornes
    x0 = []
    for n in names:
        rmin, rmax = param_bounds(n)
        v = min(max(float(p0[n]), rmin), rmax)
        x0.append(min(max((v - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    opt = ParallelCmaes(names, coactP_weight=100.0, aim_amp=60.0,
                        workers=args.workers)
    t0 = __import__('time').time()
    es = CMAEvolutionStrategy(x0, args.sigma,
                              {"bounds": [0.0, 1.0], "seed": 305,
                               "popsize": args.pop, "verbose": -9,
                               # forcer le budget complet (l'arrêt auto
                               # s'était déclenché au run 156 le 25 oct):
                               # options VALIDES cma 3.2.2 (pas de tolstd)
                               "tolx": 1e-11,
                               "tolflatfitness": 1e9,
                               "tolfun": 1e-11, "tolfunhist": 1e9,
                               "tolstagnation": int(1e9)})
    while opt.sim_nb < args.nb_runs:
        xs = es.ask()
        errs = opt.eval_population(xs)
        es.tell(xs, errs)
        dtm = (__import__('time').time() - t0) / 60.0
        eta = dtm / max(opt.sim_nb, 1) * (args.nb_runs - opt.sim_nb)
        print(f"  gen {es.countiter:3d}: ({opt.sim_nb}/{args.nb_runs} sims, "
              f"{dtm:.0f} min, ETA {eta:.0f} min) best CMA_err="
              f"{opt.best['CMA_err']:.4f}",
              flush=True)
        with open(os.path.join(HERE := os.path.dirname(os.path.abspath(__file__)),
                               "cmaes_graine305_state.pkl"), "wb") as f:
            import pickle
            pickle.dump({"best": opt.best, "sim_nb": opt.sim_nb}, f)
        # meilleur pour reprise
        if opt.best.get("params"):
            with open(os.path.join(HERE, "cmaes_graine305_best.json"), "w") as f:
                json.dump(opt.best["params"], f, indent=1)

    dt = __import__('time').time() - t0
    print(f"\n=== RÉSULTAT CMA graine 305 ===")
    print(f"{opt.sim_nb} sims en {dt/60:.0f} min")
    _vm = opt.best.get('varmse') or 0.0
    _cp = opt.best.get('coactP') or 0.0
    print(f"best CMA_err={opt.best['CMA_err']:.4f} mse={opt.best['mse']:.4f} "
          f"varmse={_vm:.4f} coactP={_cp:.3f}")
    b = opt.best.get("bhv", {})
    print(f"ampl={b.get('amplitude', 0):.1f} speed={b.get('max_speed', 0):.0f} deg/s "
          f"startangle={b.get('startangle', 0):.1f}")
    # validité: err<1 UNIQUEMENT (critère err, Daniel 26 oct)
    n_err1 = sum(1 for r in opt.all_runs if r.get('err', 1e9) < 1.0)
    print(f"comportements err<1: {n_err1}")
    # structure identique au rGEP: all_runs = tous les runs évalués
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump({"all_runs": opt.all_runs, "total_sims": opt.sim_nb,
                   "duration_s": dt, "sigma": args.sigma,
                   "popsize": args.pop, "x0": "graine 305 améliorée",
                   "param_names": names},
                  f, indent=1)
    print("résultat:", args.out)

    # csv famille même structure que rgep_multi20_family.csv (+ colonne num)
    import csv as _csv
    csv_path = os.path.join(os.path.dirname(args.out),
                            "cmaes_graine305_family.csv")
    cols = ["num", "endangle", "amplitude", "max_speed", "duration",
            "endMvt2T", "varmse", "coactP", "otherP", "err", "mse_cible",
            "CMA_err"]
    with open(csv_path, "w", newline="") as f:
        w = _csv.writer(f, delimiter="\t")
        w.writerow(cols)
        for i, run in enumerate(opt.all_runs):
            bhv = run["bhv"]
            pen = run.get("penalities", {})
            otherP = (sum(float(v) for v in pen.values()
                          if isinstance(v, (int, float)))
                      if isinstance(pen, dict) else 0.0)
            w.writerow([i] + [
                f"{bhv.get('endangle', 0):.4f}",
                f"{bhv.get('amplitude', 0):.4f}",
                f"{bhv.get('max_speed', 0):.4f}",
                f"{bhv.get('duration', 0):.4f}",
                f"{bhv.get('endMvt2T', 0):.4f}",
                f"{run.get('varmse', 0):.4f}",
                f"{run.get('coactP', 0):.4f}",
                f"{otherP:.4f}",
                f"{run.get('err', 0):.4f}",
                f"{run.get('mse_cible') or 0:.4f}",
                f"{run.get('CMA_err') or 0:.4f}"])
    print("csv:", csv_path)


if __name__ == "__main__":
    # PIÈGE WINDOWS (cf. NOTICE): multiprocessing exige freeze_support() au
    # point d'entrée, sinon les workers du Pool échouent et tout retombe en
    # séquentiel.
    import multiprocessing
    multiprocessing.freeze_support()
    main()
