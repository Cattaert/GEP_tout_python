#!/usr/bin/env python3
"""Le GTO extenseur est-il actif en préparatoire ? (T_Ext=21N à t=4s)"""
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

b = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
b.set_params(p)
traj = b.run(collect_all_neurons=True)
t, va = traj['time'], traj['vm_all']
def at(n, ts=4.0):
    return float(va[n][(t >= ts-0.05) & (t < ts+0.05)].mean())

print("ExtIb (GTO afférent) t=4s:", round(at('ExtIb'),2),
      "mV -> Ib =", round((at('ExtIb')+70)*5), "pps")
print("ExtGolgi t=4s:", round(at('ExtGolgi'),2), "mV (même échelle)")
print("ExtIbInt t=4s:", round(at('ExtIbInt'),2), "mV")
print("ib GTO Ext t=4s:", round(float(traj['ib']['Ext'][(t>=3.95)&(t<4.05)].mean()),1), "pps")
print("ib (GTO Flx) t=4s:", round(float(traj['ib']['Flx'][(t>=3.95)&(t<4.05)].mean()),1), "pps")
print()
print("ext Ib actif (Vm>-65) -> ExtIb_ExtPn (g=2, Veq=0) dépolarise ExtPn")
print("ET ExtIb_ExtIbInt -> ExtIbInt -> ExtIbInt_FlxAlpha inhibe FlxAlpha...")
