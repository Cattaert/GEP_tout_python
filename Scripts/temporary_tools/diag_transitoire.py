#!/usr/bin/env python3
"""Zoom sur t=[0, 1]s : qu'est-ce qui dépolarise FlxAlpha à -53 mV à t=0.5s
alors que SET=-20 et GO=0 ?"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

d = json.load(open('../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'))
entry = d['family'][305]
PAQUET2 = {"FlxGammaStat.I_set": 2.0, "FlxPn.I_set": -2.0,
           "FlxPn_St2.CurrentOn": 2.0, "FlxIa_FlxAlpha.g_max": -2.0,
           "FlxAlpha.I_set": -2.0}
p = copy.deepcopy(entry['params'])
for k, v in PAQUET2.items():
    p[k] = p.get(k, 0.0) + v
for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn"):
    p[f"{n}.I_set"] = -20.0
    p[f"{n}_St2.CurrentOn"] = 0.0

b = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
b.set_params(p)
traj = b.run(collect_all_neurons=True)
t, va = traj['time'], traj['vm_all']

print("=== premiers 600 ms (pas de 50 ms) ===")
print("  t(ms)  FlxAlpha  ExtAlpha   FlxIa   T_Flx    T_Ext   angle")
for ms in range(0, 601, 50):
    i = int(ms/1000 / (t[1]-t[0]))
    print(f"  {ms:4d}  {va['FlxAlpha'][i]:8.2f} {va['ExtAlpha'][i]:8.2f} "
          f"{va['FlxIa'][i]:8.2f} {traj['muscles']['FlxMuscle'][i]:8.3f} "
          f"{traj['muscles']['ExtMuscle'][i]:8.3f} {traj['angle_deg'][i]:7.2f}")

print("\nSpindle Flx Ia (pps) aux mêmes instants:")
for ms in range(0, 601, 50):
    i = int(ms/1000 / (t[1]-t[0]))
    print(f"  {ms:4d}  Ia={traj['ia']['FlxSpindle'][i]:8.3f} pps")
