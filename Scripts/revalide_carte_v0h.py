#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
revalide_carte_v0h.py — Rejoue les 163 graines de la carte sur le V0.json
harmonisé (calibration Unit_test: G stat=10, f2a Chain=90) et sauvegarde le
résultat. Rapporte combien de graines restent err<1.
"""
import sys, os, json
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/revalidation_v0h_result.json'


def worker(args):
    i, params = args
    import cmaes_python as cma
    res = cma.evaluate_worker((params, 5.0, 10.0, 100.0, 60.0))
    return i, res


def main():
    import gep_backend as gpb  # noqa: F401 (charge les composantes)
    import cmaes_python as cma
    cma.MODEL_PATH = os.path.abspath(MODEL)

    d = json.load(open(CARTE))
    runs = d['all_runs']
    print(f"revalidation de {len(runs)} graines sur V0 harmonisé", flush=True)
    jobs = [(i, r['params']) for i, r in enumerate(runs)]
    with Pool(12) as pool:
        resultats = pool.map(worker, jobs, chunksize=1)

    n_err1 = 0
    lignes = []
    for i, res in resultats:
        err_avant = runs[i]['err']
        bhv = res.get('bhv', {})
        reste = res.get('ok', False) and res.get('err', 1e9) < 1.0
        n_err1 += reste
        lignes.append({
            "run": i, "err_avant": err_avant, "err_apres": res.get('err'),
            "varmse": res.get('varmse'), "CMA_err": res.get('CMA_err'),
            "coactP": res.get('coactP'),
            "amplitude": bhv.get('amplitude'), "max_speed": bhv.get('max_speed'),
            "startangle": bhv.get('startangle'), "ok": res.get('ok'),
            "reste_valide": reste})
        if i % 20 == 0 or not reste:
            print(f"  run {i:3d}: err {err_avant:.4f} -> {res.get('err'):.4f} "
                  f"({'valide' if reste else 'PERDU'})", flush=True)

    print(f"\n=== BILAN: {n_err1}/{len(runs)} graines restent err<1 ===", flush=True)
    errs = sorted(l['err_apres'] for l in lignes if l['err_apres'] is not None)
    print(f"err après: min={errs[0]:.4f} max={errs[-1]:.4f}", flush=True)
    json.dump({"total": len(runs), "reste_err1": n_err1,
               "graines": lignes},
              open(OUT, 'w'), indent=1)
    print("résultat:", OUT, flush=True)


if __name__ == "__main__":
    main()
