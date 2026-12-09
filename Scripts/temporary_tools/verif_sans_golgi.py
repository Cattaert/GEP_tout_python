#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Revalide des graines sur le V0.json sans FlxGolgi/ExtGolgi:
les err doivent être IDENTIQUES (les neurones retirés n'avaient aucune
synapse, donc aucune influence dynamique)."""
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from cmaes_python import evaluate_worker

CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
runs = d['all_runs']
tries = sorted(range(len(runs)), key=lambda i: runs[i]['err'])
ech = tries[:2] + random.Random(3).sample(range(len(runs)), 2) + [tries[-1]]

n_ok = 0
for i in ech:
    r = runs[i]
    res = evaluate_worker((r['params'], 5.0, 10.0, 100.0, 60.0))
    err_re = res.get('err', 1e6)
    same = abs(err_re - r['err']) < 1e-6
    n_ok += same
    print(f"  run {i:3d}: carte err={r['err']:.6f} -> sans Golgi: {err_re:.6f} "
          f"{'IDENTIQUE' if same else '** DIFFÉRENT **'}", flush=True)
print(f"\n=== {n_ok}/{len(ech)} err identiques ===")
