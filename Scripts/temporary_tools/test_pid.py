#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test du PID: erreur statique et Ib de plateau avec k_i = 0 vs 100.
Config qui posait problème: 100° à 300°/s (Ib Flx ~17 pps parasite en plateau)."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

print("PID vs PD — rampe 100° à 300°/s")
print(f"{'k_i':>5} | {'|err| max':>9} {'err plateau':>11} | "
      f"{'T_Flx plateau':>13} {'Ib Flx plateau':>14} {'osc Ib [3-10s]':>14}")
print("-" * 78)
for k_i in (0.0, 100.0):
    traj = rg.sim_servo(copy.deepcopy(p0), MODEL, 100.0, 300.0,
                        t_start=1.0, k_i=k_i)
    t = traj['time']
    fin = 1.0 + 100.0/300.0
    m1 = (t >= 1.0) & (t <= fin + 2.0)
    err = np.abs(traj['angle'][m1] - traj['angle_cible'][m1]).max()
    m2 = (t >= 8.0) & (t <= 10.0)   # plateau tardif
    err_pl = np.abs(traj['angle'][m2] - traj['angle_cible'][m2]).max()
    T_pl = traj['muscles']['FlxMuscle'][m2].mean()
    Ib_pl = traj['ib']['Flx'][m2].mean()
    Ib_osc = np.ptp(traj['ib']['Flx'][(t >= 3.0) & (t <= 10.0)])
    print(f"{k_i:5.0f} | {err:9.3f} {err_pl:11.4f} | "
          f"{T_pl:13.3f} {Ib_pl:14.3f} {Ib_osc:14.4f}", flush=True)
