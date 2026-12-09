#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit2.py — Valeurs exactes à la première divergence ULP."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

b = gpb.PyBackend(MODEL)
b.set_params(params)
traj_ref = b.run(collect_all_neurons=True)
st = jb.extract(gpb.PyBackend(MODEL), params=params)
traj_jit = jb.run_jit(st, collect_every=1)

n = min(len(traj_ref['time']), len(traj_jit['time']))
# première divergence sur TOUTES les quantités, seuil 1e-13 relatif
series = []
for neur in traj_ref['vm_all']:
    series.append((f"Vm {neur}", traj_ref['vm_all'][neur][:n],
                   traj_jit['vm_all'][neur][:n]))
for m in ('FlxMuscle', 'ExtMuscle'):
    series.append((f"T {m}", traj_ref['muscles'][m][:n],
                   traj_jit['muscles'][m][:n]))
series.append(("Ia Flx", traj_ref['ia']['FlxSpindle'][:n],
               traj_jit['ia']['FlxSpindle'][:n]))
series.append(("Ib Flx", traj_ref['ib']['Flx'][:n], traj_jit['ib']['Flx'][:n]))

best = None
for name, r, j in series:
    for i in range(n):
        thr = 1e-13 * max(1.0, abs(r[i]))
        if abs(r[i] - j[i]) > thr:
            if best is None or i < best[0]:
                best = (i, name, r[i], j[i])
            break
print("première divergence (seuil 1e-13):")
if best:
    i, name, r, j = best
    print(f"  pas {i} (t={traj_ref['time'][i]:.5f}s) {name}: "
          f"ref={r!r} jit={j!r} diff={r-j:.3g}")
else:
    print("  AUCUNE à 1e-13 près")

# Vm de tous les neurones au pas 600 et 606 — valeurs exactes
for step in (600, 606):
    print(f"\n--- pas {step} ---")
    for neur in traj_ref['vm_all']:
        r = traj_ref['vm_all'][neur][step]
        j = traj_jit['vm_all'][neur][step]
        if abs(r - j) > 1e-13 * max(1.0, abs(r)):
            print(f"  {neur}: ref={r!r} jit={j!r} diff={r-j:.3g}")
