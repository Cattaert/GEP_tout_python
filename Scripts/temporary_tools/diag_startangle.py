#!/usr/bin/env python3
"""Diagnostic: qu'est-ce qui fixe le startangle à 43-47° dans le paquet 2 ?
On trace les Vm préparatoires (t=4s) des neurones clés et les tensions."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from explore_valides import simulate

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'
d = json.load(open(RESULT))
entry = d['family'][305]

PAQUET2 = {
    "FlxGammaStat.I_set": +2.0, "FlxPn.I_set": -2.0,
    "FlxPn_St2.CurrentOn": +2.0, "FlxIa_FlxAlpha.g_max": -2.0,
    "FlxAlpha.I_set": -2.0,
}
p = copy.deepcopy(entry['params'])
for k, v in PAQUET2.items():
    p[k] = p.get(k, 0.0) + v

for label, pp in (("graine seule", entry['params']), ("paquet 2", p)):
    traj = simulate(pp)
    t, va = traj['time'], traj['vm_all']
    def at(name, ts=4.0):
        return float(va[name][(t >= ts) & (t < ts+0.05)].mean())
    print(f"--- {label} (t=4s, fin préparatoire) ---")
    for n in ('FlxAlpha','ExtAlpha','FlxPn','ExtPn','FlxIa','ExtIa',
              'FlxPotMuscle','ExtPotMuscle','FlxIb','ExtIb'):
        print(f"  {n:14s}: {at(n):8.2f} mV")
    print(f"  angle t=4s: {float(traj['angle_deg'][(t>=3.95)&(t<4.0)].mean()):.1f}° "
          f"| t=5s: {start:.1f}°" if False else
          f"  angle t=4s: {at(0) if False else float(traj['angle_deg'][(t>=3.95)&(t<4.05)].mean()):.1f}° "
          f"T_Flx={float(traj['muscles']['FlxMuscle'][(t>=3.95)&(t<4.05)].mean()):.1f} N "
          f"T_Ext={float(traj['muscles']['ExtMuscle'][(t>=3.95)&(t<4.05)].mean()):.1f} N")
