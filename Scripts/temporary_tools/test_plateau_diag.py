#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diagnostic plateau: v_lin, A, T, couple_servo, Ib — avant et après rampe."""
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

def bilan(label, masq):
    print(f"--- {label} ---")
    print(f"v_lin   : moy={traj['v_lin'][masq].mean():.3e}  "
          f"ptp={np.ptp(traj['v_lin'][masq]):.3e}  "
          f"min={traj['v_lin'][masq].min():.3e} max={traj['v_lin'][masq].max():.3e} m/s")
    print(f"A Flx   : moy={traj['A']['FlxMuscle'][masq].mean():.4f}  "
          f"max={traj['A']['FlxMuscle'][masq].max():.4f} N")
    print(f"A Ext   : moy={traj['A']['ExtMuscle'][masq].mean():.4f}  "
          f"max={traj['A']['ExtMuscle'][masq].max():.4f} N")
    print(f"T_Flx   : moy={traj['muscles']['FlxMuscle'][masq].mean():.4f}  "
          f"min={traj['muscles']['FlxMuscle'][masq].min():.4f}  "
          f"max={traj['muscles']['FlxMuscle'][masq].max():.4f}")
    print(f"couple_servo: moy={traj['couple_ext'][masq].mean():.4f}  "
          f"min={traj['couple_ext'][masq].min():.4f}  "
          f"max={traj['couple_ext'][masq].max():.4f} N·m")
    print(f"Ib Flx  : moy={traj['ib']['Flx'][masq].mean():.3f}  "
          f"ptp={np.ptp(traj['ib']['Flx'][masq]):.3f} pps")

bilan("plateau (8.0-8.1 s)", (t >= 8.0) & (t <= 8.1))
bilan("avant rampe (0.5-0.9 s)", (t >= 0.5) & (t <= 0.9))
m = (t >= 8.0) & (t <= 8.1)
i0 = np.searchsorted(t, 8.05)
print("\ntrace pas à pas (t=8.050+, 1/20 pas):")
for i in range(i0, i0 + 2000, 200):
    print(f"  t={t[i]:.5f} v={traj['v_lin'][i]:+.3e} T_Flx={traj['muscles']['FlxMuscle'][i]:8.4f} "
          f"cserv={traj['couple_ext'][i]:+.4f}")
