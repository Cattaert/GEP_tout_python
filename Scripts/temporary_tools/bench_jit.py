#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bench_jit.py — Validation et mesure du gain du backend JIT.

1. Exécute la référence (gep_backend.run) sur la meilleure graine de la carte
2. Exécute le même run en JIT
3. Compare les traces (angle, tensions, Vm) — doivent être identiques
4. Compare err via getbehavElts
5. Mesure les temps de calcul
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import gep_metrics as gm
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'

d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

# ---------- 1) référence ----------
t0 = time.time()
b = gpb.PyBackend(MODEL)
b.set_params(params)
traj_ref = b.run(collect_all_neurons=True)
t_ref = time.time() - t0
print(f"référence backend: {t_ref:.1f} s")

# ---------- 2) JIT (1re exéc = compilation, 2e = mesurée) ----------
st = jb.extract(gpb.PyBackend(MODEL), params=params)
t0 = time.time()
traj_jit = jb.run_jit(st)
t_compile = time.time() - t0
print(f"JIT 1re exéc (avec compilation): {t_compile:.1f} s")
t0 = time.time()
traj_jit = jb.run_jit(st)
t_jit = time.time() - t0
print(f"JIT exécutions suivantes: {t_jit:.1f} s  (gain x{t_ref/t_jit:.1f})")

# ---------- 3) comparaison des traces ----------
# grille commune 100 Hz (comme le chart)
t_grid = np.arange(0.0, 10.0, 0.01)
a_ref = np.interp(t_grid, traj_ref['time'], traj_ref['angle_deg'])
a_jit = np.interp(t_grid, traj_jit['time'], traj_jit['angle_deg'])
d_ang = np.abs(a_ref - a_jit).max()
print(f"\nécart max angle: {d_ang:.6f}°")

t_ref_f = np.interp(t_grid, traj_ref['time'], traj_ref['muscles']['FlxMuscle'])
t_jit_f = np.interp(t_grid, traj_jit['time'], traj_jit['muscles']['FlxMuscle'])
d_T = np.abs(t_ref_f - t_jit_f).max()
print(f"écart max tension Flx: {d_T:.6f} N")

vm_ref_a = np.interp(t_grid, traj_ref['time'], traj_ref['vm_all']['FlxAlpha'])
vm_jit_a = np.interp(t_grid, traj_jit['time'], traj_jit['vm_all']['FlxAlpha'])
d_vm = np.abs(vm_ref_a - vm_jit_a).max()
print(f"écart max Vm FlxAlpha: {d_vm:.6f} mV")

ia_ref = np.interp(t_grid, traj_ref['time'], traj_ref['ia']['FlxSpindle'])
ia_jit = np.interp(t_grid, traj_jit['time'], traj_jit['ia']['FlxSpindle'])
d_ia = np.abs(ia_ref - ia_jit).max()
print(f"écart max Ia spindle: {d_ia:.6f} pps")

# ---------- 4) err via getbehavElts ----------
optSet = dict(gm.GEP_PARAMS)
optSet["xCoactPenality1"] = 100.0
optSet["xCoactPenality2"] = 100.0
res_ref = gm.getbehavElts(traj_ref, optSet)
res_jit = gm.getbehavElts(traj_jit, optSet)
print(f"\nerr référence:  {res_ref['err']:.6f}  (varmse {res_ref['varmse']:.6f})")
print(f"err JIT:        {res_jit['err']:.6f}  (varmse {res_jit['varmse']:.6f})")
print(f"ampl ref/jit: {res_ref['endangle']-res_ref['startangle']:.2f}° / "
      f"{res_jit['endangle']-res_jit['startangle']:.2f}°")
same = abs(res_ref['err'] - res_jit['err']) < 1e-4
print(f"\nVERDICT: {'IDENTIQUES ✓' if same else '** DIFFÉRENTS **'}")
