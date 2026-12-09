#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_kernel.py — Sonde le kernel sur 1 pas."""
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

st = jb.extract(gpb.PyBackend(MODEL), params=params)
print("gamma_idx:", st['gamma_idx'], "->", [st['n_names'][i] for i in st['gamma_idx']])
print("ia_aff_idx:", st['ia_aff_idx'], "->", [st['n_names'][i] for i in st['ia_aff_idx']])
print("sp_S:", st['sp_S'], "sp_L0:", st['sp_L0'])
print("fib_state initial (T, dT, f_gamma, gamma_freq):\n", st['fib_state'])
print("i_set gamma:", {st['n_names'][i]: st['i_set'][i] for i in st['gamma_idx']})
st2 = dict(st)
st2['n_steps'] = 1
traj = jb.run_jit(st2, collect_every=1)
print("\n après 1 pas:")
print("  ia (raw):", traj['ia']['FlxSpindle'][0], traj['ia']['ExtSpindle'][0])
print("  T:", traj['muscles']['FlxMuscle'][0], traj['muscles']['ExtMuscle'][0])
print("  angle:", traj['angle_deg'][0])
print("  vm FlxGammaStat:", traj['vm_all']['FlxGammaStat'][0])
print("  vm FlxIa:", traj['vm_all']['FlxIa'][0])
