#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""figures_rgep2000_top3.py — Figures des 3 meilleures graines du rGEP
2000 ext span 0.05 (15 nov, modele mod52_Ia_G5_pm5_Tau83_Geom10mm_
Aff-63_TfixVrest65Friction). Rejoue chaque sim via explore_traj.charge_run
(JIT) et trace via explore_traj.trace (angle seul, groupes Flx orange /
Ext bleu, backend titre). PNG sauvegardes dans rGEP_2349seeds_2000exp_span005.
"""
import sys, os, json
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
import matplotlib
matplotlib.use("Agg")

import explore_traj as et

RACINE = os.path.normpath(os.path.join(_HERE, '..'))
DEST = os.path.join(
    RACINE, 'Simulations',
    'mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65Friction', 'GEP',
    'rGEP_2349seeds_2000exp_span005')
JSON_RESULT = os.path.join(DEST, 'rgep_2000_span005.json')
MODEL = os.path.join(
    RACINE, 'Simulations', 'mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65Friction',
    'json', 'V0.json')

COURBES = ['angle', 'Vm FlxAlpha', 'Vm ExtAlpha', 'Vm FlxPn', 'Vm ExtPn',
           'Vm FlxIa', 'Vm ExtIa', 'Vm FlxIb', 'Vm ExtIb',
           'T Fléchisseur', 'T Extenseur']

d = json.load(open(JSON_RESULT))
top3 = sorted(d['all_runs'], key=lambda f: f['err'])[:3]
print("top 3:", [(r['sim_nb'], round(r['err'], 4)) for r in top3])

for run in top3:
    sim = run['sim_nb']
    traj, meta = et.charge_run(JSON_RESULT, sim, MODEL, jit=True)
    out_png = os.path.join(DEST, f"traj_sim{sim}_err{run['err']:.4f}.png")
    et.trace(traj, COURBES, meta, out_png=out_png)
    print("figure:", out_png)
