#!/usr/bin/env python3
"""Trace la chaîne ExtIa -> ExtPn -> ExtPNPre -> ExtAlpha en préparatoire."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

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

b = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
b.set_params(p)
traj = b.run(collect_all_neurons=True)
t, va = traj['time'], traj['vm_all']

def at(n, ts=4.0):
    return float(va[n][(t >= ts-0.05) & (t < ts+0.05)].mean())

print("Chaîne ExtPn en préparatoire (t=4s):")
for n in ('ExtIa', 'ExtPn', 'ExtPNPre', 'ExtAlpha', 'ExtPotMuscle'):
    print(f"  {n:10s}: {at(n):8.2f} mV")
print(f"  spindle Ext Ia: {float(traj['ia']['ExtSpindle'][(t>=3.95)&(t<4.05)].mean()):.3f} pps")
print(f"  T_Ext = {float(traj['muscles']['ExtMuscle'][(t>=3.95)&(t<4.05)].mean()):.1f} N, "
      f"T_Flx = {float(traj['muscles']['FlxMuscle'][(t>=3.95)&(t<4.05)].mean()):.1f} N")
print(f"  angle = {float(traj['angle_deg'][(t>=3.95)&(t<4.05)].mean()):.1f}°")
# Vm du spindle lui-même (formule 45*Ia-65) vs afférent:
sp = b2 = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
sp2 = b2._build_model()['spindle']['ExtSpindle']
print(f"  (rappel: afférent Vm=45*Ia-65; seuil synapse -65 -> il faut Ia>0 pour activer)")
