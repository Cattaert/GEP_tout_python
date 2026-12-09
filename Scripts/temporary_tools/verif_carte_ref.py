#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vérifie 7 graines de la carte nettoyée (rejeu, err identiques attendus)."""
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker

CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
runs = d['all_runs']
tries = sorted(range(len(runs)), key=lambda i: runs[i]['err'])
ech = tries[:3] + random.Random(7).sample(range(len(runs)), 3) + [tries[-1]]

n_ok = 0
for i in ech:
    r = runs[i]
    res = evaluate_worker((r['params'], 5.0, 10.0, 100.0, 60.0))
    err_re = res.get('err', 1e6)
    same = abs(err_re - r['err']) < 0.001
    n_ok += same
    print(f"  run {i:3d}: carte err={r['err']:.4f} -> rejoué err={err_re:.4f} "
          f"{'IDENTIQUE' if same else '** DIFFÉRENT **'}", flush=True)
print(f"\n=== {n_ok}/{len(ech)} err identiques ===")
