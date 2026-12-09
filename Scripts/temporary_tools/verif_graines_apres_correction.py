#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vérifie les 3 graines err<1 sur le json V0.json CORRIGÉ (dc renommées).
Si err identiques -> la correction des noms dc n'a pas changé la dynamique
(les dc orphelines étaient effectivement sans effet) et les graines restent
valides. Sinon -> il faudra les ré-optimiser."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker

SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
attendu = [0.2171, 0.3771, 0.5170]
d = json.load(open(SEEDS))
for i, s in enumerate(d['seeds']):
    r = evaluate_worker((s, 5.0, 10.0, 100.0, 60.0))
    b = r['bhv']
    print(f"graine {i}: err={r['err']:.4f} (attendu {attendu[i]}) "
          f"varmse={r.get('varmse'):.4f} coactP={r['coactP']:.3f} "
          f"ampl={b['amplitude']:.1f}° start={b['startangle']:.1f}° "
          f"{'IDENTIQUE' if abs(r['err']-attendu[i]) < 0.01 else 'DIFFÉRENT'}",
          flush=True)
