#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
revalide_carte.py — Revalidation de la carte rGEP err<1 (62 graines) avec le
json V0.json CORRIGÉ (dc synapse renommées, 27 oct).

Pour chaque graine de la carte:
 - les params sont en NOMS LEGACY (produits avant la correction des noms)
   -> l'alias NAME_ALIASES les traduit vers les noms conformes
 - la simulation utilise le json corrigé (dc synapse == synapses réelles)
 - on compare l'err obtenue à l'err de la carte

Sortie:
 - revalide_carte.csv : num, err_carte, err_rejoue, delta, varmse, coactP,
   amplitude, max_speed, startangle, status (VALIDE si err_rejoue<1)
 - bilan console: nb graines revalidées err<1, nb dégradées, distribution
"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker

CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/rgep_err1_result.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/revalide_carte.csv'

d = json.load(open(CARTE))
runs = d['all_runs']
print(f"carte à revalider: {len(runs)} graines err<1\n")

rows = []
n_ok = n_degrade = n_mort = 0
for i, run in enumerate(runs):
    r = evaluate_worker((run['params'], 5.0, 10.0, 100.0, 60.0))
    bhv = r['bhv']
    err_re = r.get('err', 1e6)
    ok = r.get('ok', False) and err_re < 1.0
    delta = err_re - run['err']
    status = ("VALIDE" if ok else
              "DEGRADE" if r.get('ok', False) else "MORT")
    if ok:
        n_ok += 1
    elif status == "DEGRADE":
        n_degrade += 1
    else:
        n_mort += 1
    rows.append({"num": i, "err_carte": run['err'], "err_rejoue": err_re,
                 "delta": delta, "varmse": r.get('varmse', 0),
                 "coactP": r.get('coactP', 0),
                 "amplitude": bhv.get('amplitude', 0),
                 "max_speed": bhv.get('max_speed', 0),
                 "startangle": bhv.get('startangle', 0),
                 "status": status})
    if i % 10 == 0 or i == len(runs) - 1:
        print(f"  {i+1}/{len(runs)} graines revalidées "
              f"(valides={n_ok} dégradées={n_degrade} mortes={n_mort})",
              flush=True)

with open(OUT, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter='\t')
    w.writeheader()
    w.writerows(rows)
print(f"\ncsv: {OUT}")

errs_ok = sorted(r['err_rejoue'] for r in rows if r['status'] == 'VALIDE')
print(f"\n=== BILAN REVALIDATION ===")
print(f"graines REVALIDÉES err<1 : {n_ok}/{len(runs)}")
print(f"dégradées (err>=1, sim OK) : {n_degrade}")
print(f"mortes (pas de mouvement)  : {n_mort}")
if errs_ok:
    print(f"err des revalidées: min={errs_ok[0]:.4f} "
          f"méd={errs_ok[len(errs_ok)//2]:.4f} max={errs_ok[-1]:.4f}")
amps = sorted(r['amplitude'] for r in rows if r['status'] == 'VALIDE')
if amps:
    print(f"amplitudes couvertes: {amps[0]:.1f}° à {amps[-1]:.1f}°")
json.dump({"n_revalide": n_ok, "n_degrade": n_degrade, "n_mort": n_mort,
           "rows": rows},
          open('../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/'
               'revalide_carte.json', 'w'), indent=1)
