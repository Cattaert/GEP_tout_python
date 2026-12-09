#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rGEP Python V1 — extension de la famille de comportements valides,
PARALLÉLISÉ, prêt pour la VM 12 coeurs.

Point de départ (X0) : meilleur comportement CMA évalué avec le mse corrigé
(best V2 : 62° à 97,9°/s, varmse 0.36, mse_new 93.9).

Logique rGEP (fidèle à gep_tool_box) :
- à chaque itération, tirage de voisins (span %) autour d'un point de la famille
- cible d'amplitude tournante pour étendre la carte dans toutes les directions
- validité : varmse<1 + coactP fenêtres (SET + 8-10s) + départ stable + ampl>=10°
- mse (coût CMA) non utilisé ici : le rGEP retient TOUS les comportements valides

Usage VM :
    python rgep_python_VM.py --span 5 --nb-extend 30 --nb-per-iter 12 --workers 12
"""

import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gep_python_backend as gpb
from cmaes_python_parallel import param_bounds, evaluate_worker

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "Architecture_GEP_python", "Scripts", "json", "V0.json")

# cibles d'amplitude tournantes (extension de la carte)
TARGETS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--span", type=float, default=5.0)
    ap.add_argument("--nb-extend", type=int, default=30)
    ap.add_argument("--nb-per-iter", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--x0", default=os.path.join(HERE, "cmaes_python_V2_result.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "rgep_VM_result.json"))
    args = ap.parse_args()
    workers = args.workers or max(1, (os.cpu_count() or 2))

    # X0 = params réels (json {param: valeur}) ou résultat CMA complet
    d0 = json.load(open(args.x0))
    x_seed = dict(d0["params"]) if "best" in d0 else dict(d0)
    family = []          # comportements valides
    all_evals = []       # tout l'historique
    seen = set()         # clés de déduplication

    def add_if_valid(r, params):
        b = r["bhv"]
        # validité = celle du worker GEP (ok + ampl>=10 + endangle<=120 + coactP<100)
        # PAS de contrainte de départ stable : le template GEP s'adapte au startangle
        if r.get("valid") and b.get("amplitude", 0) >= 10:
            key = tuple(round(v, 6) for v in params.values())
            if key not in seen:
                seen.add(key)
                family.append({"params": params, "bhv": b, "mse": r["mse"],
                               "coactP": r.get("coactP", 0), "sim_nb": r["sim_nb"]})
                return True
        return False

    t0 = time.time()
    sim_nb = 0
    print(f"rGEP VM: span={args.span}%, {args.nb_extend} extensions x {args.nb_per_iter} "
          f"voisins, workers={workers}, X0=best CMA V2 (62°)", flush=True)

    # évaluer le seed
    from multiprocessing import Pool
    jobs = [(x_seed, 5.0, 10.0, 100.0, 60.0)]
    with Pool(workers) as pool:
        rs = pool.map(evaluate_worker, jobs)
    r = rs[0]; sim_nb += 1
    r["sim_nb"] = sim_nb
    all_evals.append(r)
    n0 = add_if_valid(r, x_seed)
    print(f"seed évalué: mse={r['mse']:.2f} coactP={r['coactP']:.2f} ampl={r['bhv']['amplitude']:.1f}° "
          f"-> {'ajouté' if n0 else 'REJETÉ'}", flush=True)

    it = 0
    while it < args.nb_extend:
        target = TARGETS[it % len(TARGETS)]
        # centre : point de la famille dont l'amplitude est la plus proche de la cible
        if family:
            center = min(family, key=lambda f: abs(f["bhv"]["amplitude"] - target))["params"]
        else:
            center = x_seed
        # tirage des voisins fidèle au GEP original (exec_gep_rand l.408-425) :
        # uniforme dans (-1,1) × span/200, centré sur le closest behav de la cible
        xs = []
        for _ in range(args.nb_per_iter):
            randpar = (np.random.random_sample(len(center)) - 0.5) * 2
            randpar = randpar * args.span / 200.0
            p = {}
            for (name, val), dx in zip(center.items(), randpar):
                rmin, rmax = param_bounds(name)
                x = min(max((val - rmin) / (rmax - rmin) + dx, 0.0), 1.0)
                p[name] = rmin + x * (rmax - rmin)
            xs.append(p)
        jobs = [(p, 5.0, 10.0, 100.0, 60.0) for p in xs]
        with Pool(workers) as pool:
            rs = pool.map(evaluate_worker, jobs)
        added = 0
        for p, r in zip(xs, rs):
            sim_nb += 1
            r["sim_nb"] = sim_nb
            all_evals.append(r)
            if add_if_valid(r, p):
                added += 1
        print(f"ext {it:2d} (cible {target}°): {added:2d}/{args.nb_per_iter} ajoutés | "
              f"famille={len(family)} | {sim_nb} sims | {time.time()-t0:.0f}s", flush=True)
        # sauvegarde périodique
        with open(args.out, "w") as f:
            json.dump({"family": family, "total_sims": sim_nb,
                       "duration_s": time.time() - t0, "seed": x_seed}, f, indent=1)
        it += 1

    # ---- résumé final ----
    amps = [f["bhv"]["amplitude"] for f in family]
    speeds = [f["bhv"]["max_speed"] for f in family]
    print("\n================ RÉSULTAT rGEP ================")
    print(f"{sim_nb} simulations en {(time.time()-t0)/60:.1f} min")
    print(f"famille: {len(family)} comportements valides")
    if amps:
        print(f"amplitudes: {min(amps):.1f}° à {max(amps):.1f}°")
        print(f"vitesses: {min(speeds):.1f} à {max(speeds):.1f} °/s")
        bins = {}
        for a in amps:
            k = int(a // 10) * 10
            bins[k] = bins.get(k, 0) + 1
        print("distribution:", dict(sorted(bins.items())))
    with open(args.out, "w") as f:
        json.dump({"family": family, "total_sims": sim_nb,
                   "duration_s": time.time() - t0, "seed": x_seed}, f, indent=1)
    # CSV
    if family:
        names = list(family[0]["params"].keys())
        csv = os.path.join(HERE, "rgep_VM_family.csv")
        with open(csv, "w") as f:
            cols = "amplitude,max_speed,mse,coactP,duration," + ",".join(names)
            f.write(cols + "\n")
            for fe in family:
                b = fe["bhv"]
                f.write("%.2f,%.1f,%.4f,%.3f,%.2f," % (b["amplitude"], b["max_speed"],
                        fe["mse"], fe["coactP"], b["duration"]))
                f.write(",".join("%.6g" % fe["params"][n] for n in names) + "\n")
        print("CSV:", csv)


if __name__ == "__main__":
    main()
