#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Valide V0_passif.json: A=0 garanti, Ib plateau=0, mais Ia répond toujours
à la rampe, et le Ib suit la tension passive transitoire (physiologique)."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL_PASSIF = '../Simulations/mod52par_with_Ia_Ib/json/V0_passif.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

traj = rg.sim_servo(copy.deepcopy(p0), MODEL_PASSIF, 100.0, 300.0, t_start=1.0)
t = traj['time']

for label, a, bfin in (("plateau 8-8.1s", 8.0, 8.1),
                       ("transitoire [1,2.5s]", 1.0, 2.5)):
    m = (t >= a) & (t <= bfin)
    print(f"--- {label} ---")
    print(f"  A Flx   : moy={traj['A']['FlxMuscle'][m].mean():.4f}  "
          f"max={traj['A']['FlxMuscle'][m].max():.4f} N  (attendu 0)")
    print(f"  T Flx   : moy={traj['muscles']['FlxMuscle'][m].mean():.4f}  "
          f"max={traj['muscles']['FlxMuscle'][m].max():.4f} N")
    print(f"  T Ext   : moy={traj['muscles']['ExtMuscle'][m].mean():.4f}  "
          f"max={traj['muscles']['ExtMuscle'][m].max():.4f} N")
    print(f"  Ib Flx  : moy={traj['ib']['Flx'][m].mean():.4f}  "
          f"max={traj['ib']['Flx'][m].max():.3f} pps")
    print(f"  Ib Ext  : moy={traj['ib']['Ext'][m].mean():.4f}  "
          f"max={traj['ib']['Ext'][m].max():.3f} pps")

# et la réponse Ia pendant la rampe (doit rester vivante!)
m_r = (t >= 1.0) & (t <= 1.34)
ia = traj['ia']['FlxSpindle'][m_r]
print(f"\nIa Flx pendant la rampe [1,1.34s]: min={ia.min():.4f} max={ia.max():.4f} "
      f"(la réponse fusimotrice reste mesurable)")
print(f"angle: max écart à la cible = "
      f"{np.abs(traj['angle'][(t>=1)&(t<=3)]-traj['angle_cible'][(t>=1)&(t<=3)]).max():.3f}°")
