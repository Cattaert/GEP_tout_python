#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verif_carte_nettoyee.py — Rejoue un échantillon de la carte nettoyée pour
vérifier que les err sont IDENTIQUES à la carte (le nettoyage n'a rien changé
au comportement des sims).

Échantillon: les 5 meilleures err + 5 au hasard + la pire = 11 graines.
"""
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker

CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/rgep_err1_suite_result.json'

d = json.load(open(CARTE))
runs = d['all_runs']
print(f"carte nettoyée: {len(runs)} graines x {len(runs[0]['params'])} params\n")

# échantillon: 5 meilleures + 5 aléatoires + la pire
tries = sorted(range(len(runs)), key=lambda i: runs[i]['err'])
ech = tries[:5]
rng = random.Random(42)
ech += rng.sample([i for i in range(len(runs)) if i not in ech], 5)
ech.append(tries[-1])

n_identique = n_diff = 0
for i in ech:
    r = runs[i]
    res = evaluate_worker((r['params'], 5.0, 10.0, 100.0, 60.0))
    err_re = res.get('err', 1e6)
    same = abs(err_re - r['err']) < 0.001
    n_identique += same
    n_diff += (not same)
    print(f"  run {i:3d}: carte err={r['err']:.4f} -> rejoué err={err_re:.4f} "
          f"{'IDENTIQUE' if same else '** DIFFÉRENT **'}", flush=True)

print(f"\n=== BILAN: {n_identique} identiques / {n_identique+n_diff} testés ===")
if n_diff == 0:
    print("Le nettoyage est TRANSPARENT: la carte est parfaitement cohérente.")
else:
    print("ATTENTION: des err diffèrent après nettoyage -> investiguer.")
