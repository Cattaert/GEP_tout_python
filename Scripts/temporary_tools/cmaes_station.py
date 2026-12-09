#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cmaes_station.py — CMA-ES pour la STATION de Daniel (multicoeurs natif).

NB (fusion 30 oct): les particularités de ce script (objectif CMA_err,
sortie all_runs, csv famille, budget forcé) sont DÉSORMAIS dans
cmaes_python.py — qui accepte en plus --jit (backend numba, gain ~x100).
Ce script est conservé pour compatibilité avec les lancements existants.

Particularités (demande Daniel, 28 oct):
 - x0 = défauts du V0.json (noms de paramètres CONFORMES: FlxIa_*, FlxIb_*,
   FlxIbInt_*) — pas de graines héritées ni d'alias legacy
 - sigma 0.1 (exploration large) pour découvrir des stratégies différentes
 - fonction objectif: CMA_err (écart au mouvement cible invariable + pénalités)
 - résultat json: all_runs avec les noms corrects (comme le rGEP)
 - csv famille avec num + varr_err
 - budget forcé (pas d'arrêt auto)

Usage (console Anaconda de la station, depuis Scripts/) :
  python cmaes_station.py --nb-runs 500 --sigma 0.1 --workers 12
"""
import sys, os, json, copy, argparse, time, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import gep_backend as gpb
from cma import CMAEvolutionStrategy

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(HERE, "..", "Simulations")
DEFAULT_MODEL = os.path.join(SIM, "mod52par_with_Ia_Ib", "json", "V0.json")

# borne par catégorie (convention GEP/AnimatLab)
def param_bounds(name):
    if name.endswith(".I_set") or name.endswith("_St2.CurrentOn"):
        return -20.0, 20.0
    if ".g_max" in name:
        return 0.0, 40.0
    raise ValueError(f"paramètre inconnu: {name}")


def evaluate_worker(args):
    """1 simulation + métriques (exécuté par un process fils du Pool)."""
    params, MODEL_PATH = args
    try:
        backend = gpb.PyBackend(MODEL_PATH)
        backend.set_params(params)
        traj = backend.run()
    except Exception as e:
        return {"ok": False, "error": str(e), "mse": 1e6, "coactP": 0.0,
                "err": 1e6, "CMA_err": 1e6}

    import gep_metrics as gm
    optSet = dict(gm.GEP_PARAMS)
    optSet["lineStart"] = int(optSet["startEQM"] * optSet["rate"])
    optSet["lineEnd"] = int(optSet["endEQM"] * optSet["rate"])
    optSet["lineStart1"] = int(optSet["startEQM"] * optSet["rate"])
    optSet["lineEnd1"] = int(optSet["endPos1"] * optSet["rate"])
    optSet["lineStart2"] = int(optSet["endMvt2"] * optSet["rate"])
    optSet["lineEnd2"] = int(optSet["endEQM"] * optSet["rate"])
    optSet["collectInterval"] = 1.0 / optSet["rate"]
    optSet["other_constraints"] = {
        "max_endangle": optSet["max_endangle"],
        "min_endangle": optSet["min_endangle"],
        "start_angle": optSet["start_angle"],
        "max_endMN_pot": optSet["max_endMN_pot"]}
    optSet["mn_names"] = ["FlxAlpha", "ExtAlpha"]
    optSet["xCoactPenality1"] = 100.0
    optSet["xCoactPenality2"] = 100.0
    try:
        res = gm.getbehavElts(traj, optSet)
    except Exception as e:
        return {"ok": False, "error": f"getbehavElts: {e}", "mse": 1e6,
                "coactP": 0.0, "err": 1e6, "CMA_err": 1e6}

    # nomenclature Daniel:
    #   CMA_err = mse_cible + coactP + otherP + slowMvtP  (objectif CMA)
    #   err      = varmse + coactP + otherP               (critère rGEP)
    #   varmse   = mse template adapté HORS pénalités
    CMA_err = float(res.get("CMA_err", 1e6))
    err = float(res.get("err", 1e6))
    varmse = float(res.get("varmse", 0.0))
    mse_cible = float(res.get("mse_cible", 0.0))
    coactP = float(res["coactpenality"])
    bhv = {"startangle": res["startangle"], "endangle": res["endangle"],
           "amplitude": res["endangle"] - res["startangle"],
           "max_speed": abs(res["max_speed"]), "duration": res["duration"],
           "oscil1": res["oscil1"], "oscil2": res["oscil2"],
           "endMvt2T": res["endMvt2T"], "ok": res["ok"]}
    # validité: err<1 UNIQUEMENT (Daniel 26 oct)
    valid = (res["ok"] and err < 1.0)
    return {"ok": res["ok"], "mse": res["mse"], "varmse": varmse,
            "mse_cible": mse_cible, "CMA_err": CMA_err, "err": err,
            "coactP": coactP, "coactP1": res["coactP1"],
            "coactP2": res["coactP2"],
            "penalities": res["otherpenality"],
            "bhv": bhv, "valid": valid}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nb-runs", type=int, default=500)
    ap.add_argument("--sigma", type=float, default=0.1)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out", default=os.path.join(
        SIM, "mod52par_with_Ia_Ib", "GEP", "CMAes_station",
        "cmaes_station_result.json"))
    args = ap.parse_args()

    backend = gpb.PyBackend(args.model)
    names = sorted(backend.get_adjustable_params())   # 52, noms conformes
    print(f"CMA station : {len(names)} ajustables (noms conformes json), "
          f"sigma={args.sigma}, budget={args.nb_runs}")

    # x0 = défauts du json (noms conformes), strictement intérieurs
    p0 = {}
    for n in names:
        path = backend.mapping[n]
        sub = backend.dic_model
        for k in path:
            sub = sub[k]
        p0[n] = float(sub)
    x0 = []
    for n in names:
        rmin, rmax = param_bounds(n)
        v = min(max(p0[n], rmin), rmax)
        x0.append(min(max((v - rmin) / (rmax - rmin), 1e-3), 1 - 1e-3))

    opt = {"sim_nb": 0, "best": {"CMA_err": 1e12, "params": None},
           "all_runs": [], "valid_runs": []}
    MODEL_PATH = os.path.abspath(args.model)

    from multiprocessing import Pool

    def eval_pop(xs):
        jobs = []
        for x in xs:
            params = {}
            for n, xi in zip(names, x):
                rmin, rmax = param_bounds(n)
                params[n] = rmin + float(xi) * (rmax - rmin)
            jobs.append((params, MODEL_PATH))
        with Pool(args.workers) as pool:
            results = pool.map(evaluate_worker, jobs)
        out = []
        for x, r in zip(xs, results):
            opt["sim_nb"] += 1
            r["params"] = {}
            for n, xi in zip(names, x):
                rmin, rmax = param_bounds(n)
                r["params"][n] = rmin + float(xi) * (rmax - rmin)
            r["sim_nb"] = opt["sim_nb"]
            # tous les runs évalués sont conservés (même sans mouvement:
            # structure identique au rGEP; ok=False si pas de mouvement)
            if "bhv" in r:
                opt["all_runs"].append({
                    "params": r["params"], "bhv": r["bhv"],
                    "varmse": r["varmse"], "err": r["err"],
                    "mse": r["mse"], "mse_cible": r["mse_cible"],
                    "CMA_err": r["CMA_err"], "coactP": r["coactP"],
                    "ok": r.get("ok", False),
                    "sim_nb": r["sim_nb"]})
            if r.get("valid"):
                opt["valid_runs"].append({
                    "sim_nb": r["sim_nb"], "err": r["err"],
                    "varmse": r["varmse"],
                    "amplitude": r["bhv"].get("amplitude", 0.0),
                    "max_speed": r["bhv"].get("max_speed", 0.0)})
            if r["CMA_err"] < opt["best"]["CMA_err"]:
                opt["best"] = dict(r)
            out.append(r["CMA_err"])
        return out

    t0 = time.time()
    es = CMAEvolutionStrategy(x0, args.sigma,
                              {"bounds": [0.0, 1.0], "seed": 2026,
                               "popsize": args.pop, "verbose": -9})
    while opt["sim_nb"] < args.nb_runs:     # budget forcé, pas d'arrêt auto
        xs = es.ask()
        errs = eval_pop(xs)
        es.tell(xs, errs)
        dtm = (time.time() - t0) / 60.0
        eta = dtm / max(opt["sim_nb"], 1) * (args.nb_runs - opt["sim_nb"])
        n_valid = len(opt["valid_runs"])
        print(f"  gen {es.countiter:3d}: ({opt['sim_nb']}/{args.nb_runs} sims, "
              f"{dtm:.0f} min, ETA {eta:.0f} min) best CMA_err="
              f"{opt['best']['CMA_err']:.4f} err<1={sum(1 for r in opt['all_runs'] if r.get('err', 1e9) < 1)}",
              flush=True)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w") as f:
            json.dump({"all_runs": opt["all_runs"],
                       "total_sims": opt["sim_nb"],
                       "duration_s": time.time() - t0,
                       "sigma": args.sigma, "popsize": args.pop,
                       "x0": "défauts V0.json (noms conformes)",
                       "param_names": names}, f, indent=1)
        # best pour reprise
        bp = os.path.join(os.path.dirname(os.path.abspath(args.out)),
                          "cmaes_station_best.json")
        if opt["best"].get("params"):
            with open(bp, "w") as f:
                json.dump(opt["best"]["params"], f, indent=1)

    dt = time.time() - t0
    print(f"\n=== RÉSULTAT CMA station ===")
    print(f"{opt['sim_nb']} sims en {dt/60:.0f} min")
    b = opt["best"]
    print(f"best CMA_err={b['CMA_err']:.4f} varmse={b['varmse']:.4f} "
          f"coactP={b['coactP']:.3f}")
    bh = b.get("bhv", {})
    print(f"startangle={bh.get('startangle', 0):.1f}° "
          f"ampl={bh.get('amplitude', 0):.1f}° "
          f"speed={bh.get('max_speed', 0):.0f}°/s")
    n_err1 = sum(1 for r in opt["all_runs"] if r.get("err", 1e9) < 1)
    print(f"comportements err<1: {n_err1}")
    print(f"comportements err<5: {sum(1 for r in opt['all_runs'] if r.get('err', 1e9) < 5)}")

    # csv famille même structure que les autres
    import csv as _csv
    csv_path = os.path.join(os.path.dirname(os.path.abspath(args.out)),
                            "cmaes_station_family.csv")
    cols = ["num", "endangle", "amplitude", "max_speed", "duration",
            "endMvt2T", "varmse", "coactP", "otherP", "err", "mse_cible",
            "CMA_err"]
    with open(csv_path, "w", newline="") as f:
        w = _csv.writer(f, delimiter="\t")
        w.writerow(cols)
        for i, run in enumerate(opt["all_runs"]):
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
    import multiprocessing
    multiprocessing.freeze_support()
    main()
