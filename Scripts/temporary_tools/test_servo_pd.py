#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test du servo PD sur la config qui oscillait le plus: 100° à 300°/s.
Compare k_d = 0 (ancien comportement, approximation), 0.5, 1.0, 1.8."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

print("servo PD — rampe 100° à 300°/s (l'ancien servo donnait 21 N d'oscillation)")
print(f"{'k_d':>5} | {'|err| max':>9} {'err fin':>8} | {'osc T_ext':>10} {'osc Ib':>9}")
print("-" * 55)
for k_d in (0.0, 0.5, 1.0, 1.8):
    traj = rg.sim_servo(copy.deepcopy(p0), MODEL, 100.0, 300.0,
                        t_start=1.0, k_d=k_d)
    t = traj['time']
    fin_rampe = 1.0 + 100.0/300.0
    m1 = (t >= 1.0) & (t <= fin_rampe + 2.0)
    err = np.abs(traj['angle'][m1] - traj['angle_cible'][m1]).max()
    m2 = (t >= fin_rampe + 1.5) & (t <= fin_rampe + 2.0)
    err_fin = np.abs(traj['angle'][m2] - traj['angle_cible'][m2]).max()
    m3 = (t >= fin_rampe + 0.3) & (t <= fin_rampe + 1.3)
    osc_T = np.ptp(traj['muscles']['ExtMuscle'][m3])
    osc_Ib = np.ptp(traj['ib']['Ext'][m3])
    print(f"{k_d:5.1f} | {err:9.3f} {err_fin:8.3f} | {osc_T:10.3f} {osc_Ib:9.3f}",
          flush=True)
