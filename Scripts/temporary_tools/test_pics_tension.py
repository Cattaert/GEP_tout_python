#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Forme de la tension autour du début/fin de rampe — pics de couple?"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

traj = rg.sim_servo(copy.deepcopy(p0), MODEL, 100.0, 300.0, t_start=1.0)
t = traj['time']
T_F = traj['muscles']['FlxMuscle']; T_E = traj['muscles']['ExtMuscle']
ang = traj['angle']; cib = traj['angle_cible']

print("t(s)   | angle  cible |  T_Flx  T_Ext |  couple_servo")
masq = np.zeros(len(t), bool)
for tt in [0.999, 1.001, 1.01, 1.05, 1.1, 1.2, 1.3, 1.32, 1.34, 1.36,
           1.4, 1.5, 1.6, 1.8, 2.0, 2.2, 2.5]:
    i = np.searchsorted(t, tt)
    masq[i] = True
for i in np.where(masq)[0]:
    print(f"{t[i]:6.3f} | {traj['angle'][i]:6.2f} {traj['angle_cible'][i]:6.2f} "
          f"| {T_F[i]:7.3f} {T_E[i]:7.3f}")
