#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chaos_test.py — Le backend est-il sensible à une perturbation 1-ULP?
Perturbe ExtRenshaw.I_set de +1e-12 (relatif) et compare la trajectoire."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

def run(p):
    b = gpb.PyBackend(MODEL)
    b.set_params(p)
    return b.run()

t0 = run(params)
# perturbation 1-ULP-like sur ExtRenshaw.I_set
p2 = copy.deepcopy(params)
eps = abs(p2['ExtRenshaw.I_set']) * 1e-12 + 1e-15
p2['ExtRenshaw.I_set'] = p2['ExtRenshaw.I_set'] + eps
t1 = run(p2)

n = min(len(t0['time']), len(t1['time']))
grid = np.arange(0, 10, 0.01)
a0 = np.interp(grid, t0['time'][:n], t0['angle_deg'][:n])
a1 = np.interp(grid, t1['time'][:n], t1['angle_deg'][:n])
print(f"perturbation I_set ExtRenshaw: +{eps:.3g} (relatif {eps/abs(params['ExtRenshaw.I_set']):.2g})")
print(f"angle max |diff|: {np.abs(a0-a1).max():.4f}°")
print(f"angle final ref={a0[-1]:.3f}° pert={a1[-1]:.3f}°")
# et sur FlxAlpha.Vm à t=3s
i3 = np.searchsorted(t0['time'][:n], 3.0)
print(f"Vm FlxAlpha t=3s: ref={t0['vm_all']['FlxAlpha'][i3]:.9f} "
      f"pert={t1['vm_all']['FlxAlpha'][i3]:.9f}")
