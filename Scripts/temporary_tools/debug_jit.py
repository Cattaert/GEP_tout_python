#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit.py — Localise la première divergence backend vs JIT."""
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
traj_jit = jb.run_jit(st, collect_every=1)  # collecte à chaque pas

t_ref, t_jit = traj_ref['time'], traj_jit['time']
n = min(len(t_ref), len(t_jit))
print(f"points: ref {len(t_ref)}, jit {len(t_jit)}")

# premier pas où l'angle diverge
ang_ref = traj_ref['angle_deg'][:n]
ang_jit = traj_jit['angle_deg'][:n]
div = np.where(np.abs(ang_ref - ang_jit) > 1e-9)[0]
print(f"angle: première divergence au pas {div[0] if len(div) else 'JAMAIS'} "
      f"(t={t_ref[div[0]] if len(div) else '-':.5f} s)" if len(div) else "angle: identique")

for quant, key, sub in [("T Flx", 'muscles', 'FlxMuscle'),
                        ("Ia Flx", 'ia', 'FlxSpindle'),
                        ("Ib Flx", 'ib', 'Flx')]:
    r = traj_ref[key][sub][:n]
    j = traj_jit[key][sub][:n]
    div = np.where(np.abs(r - j) > 1e-9 * np.maximum(1, np.abs(r)))[0]
    if len(div):
        i0 = div[0]
        print(f"{quant}: divergence au pas {i0} (t={t_ref[i0]:.5f}s): "
              f"ref={r[i0]:.6g} jit={j[i0]:.6g}")
    else:
        print(f"{quant}: identique")

for neur in ('FlxAlpha', 'FlxPn', 'FlxGammaStat', 'FlxIa', 'FlxIb'):
    r = traj_ref['vm_all'][neur][:n]
    j = traj_jit['vm_all'][neur][:n]
    div = np.where(np.abs(r - j) > 1e-9 * np.maximum(1, np.abs(r)))[0]
    if len(div):
        i0 = div[0]
        print(f"Vm {neur}: divergence pas {i0} (t={t_ref[i0]:.5f}s): "
              f"ref={r[i0]:.6g} jit={j[i0]:.6g}")
    else:
        print(f"Vm {neur}: identique")
