#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Le plateau: T_Flx oscille-t-elle à haute fréquence (rectifiée par le clamp)?"""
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

# fenêtre plateau tardif
m = (t >= 8.0) & (t <= 8.1)   # 0.1 s
print("=== plateau 8.0-8.1 s (1000 pas affichés condensés) ===")
print(f"T_Flx: min={traj['muscles']['FlxMuscle'][m].min():.4f} "
      f"max={traj['muscles']['FlxMuscle'][m].max():.4f} "
      f"moy={traj['muscles']['FlxMuscle'][m].mean():.4f} N "
      f"ptp={np.ptp(traj['muscles']['FlxMuscle'][m]):.4f}")
print(f"angle: min={traj['angle'][m].min():.5f} max={traj['angle'][m].max():.5f} "
      f"ptp={np.ptp(traj['angle'][m]):.5f}°")
print(f"Ib Flx: min={traj['ib']['Flx'][m].min():.3f} max={traj['ib']['Flx'][m].max():.3f} "
      f"ptp={np.ptp(traj['ib']['Flx'][m]):.3f} pps")
# trace brute sur 2 ms
i0 = np.searchsorted(t, 8.05)
print("\ntrace T_Flx pas à pas (t=8.050 à 8.052 s, 1 point sur 20):")
for i in range(i0, i0+2000, 200):
    print(f"  t={t[i]:.5f}  T_Flx={traj['muscles']['FlxMuscle'][i]:8.4f}  "
          f"angle={traj['angle'][i]:8.5f}")
