#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sweep_rampes.py — Balayage vitesse x amplitude en condition passive:
quantifie la dégradation du servo (erreur angle, oscillations) quand la
vitesse/l'amplitude augmentent, avec le servo P actuel.
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

print(f"{'ampl':>5} {'vitesse':>8} | {'|err| max':>9} {'err fin':>8} | "
      f"{'osc T_ext':>10} {'osc Ib':>9}")
print("-" * 62)
for ampl in (40.0, 100.0):
    for vitesse in (30.0, 100.0, 300.0, 600.0, 1000.0):
        traj = rg.sim_servo(copy.deepcopy(p0), MODEL, ampl, vitesse, t_start=1.0)
        t = traj['time']
        # pendant + juste après la rampe
        m1 = (t >= 1.0) & (t <= 1.0 + ampl/vitesse + 2.0)
        err = np.abs(traj['angle'][m1] - traj['angle_cible'][m1]).max()
        # à la fin de la fenêtre: erreur résiduelle (le servo a-t-il rattrapé?)
        m2 = (t >= 1.0 + ampl/vitesse + 1.5) & (t <= 1.0 + ampl/vitesse + 2.0)
        err_fin = np.abs(traj['angle'][m2] - traj['angle_cible'][m2]).max()
        # oscillation de tension après la fin de rampe (ring-down)
        m3 = (t >= 1.0 + ampl/vitesse + 0.3) & (t <= 1.0 + ampl/vitesse + 1.3)
        osc_T = np.ptp(traj['muscles']['ExtMuscle'][m3])
        osc_Ib = np.ptp(traj['ib']['Ext'][m3])
        print(f"{ampl:5.0f} {vitesse:8.0f} | {err:9.3f} {err_fin:8.3f} | "
              f"{osc_T:10.3f} {osc_Ib:9.3f}", flush=True)
