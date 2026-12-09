#!/usr/bin/env python3
"""Qu'est-ce qui dépolarise FlxAlpha à -56.8 mV en préparatoire (paquet 2) ?
On décompose: I_set de la graine, contributions synaptiques."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb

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

print("SET/GO des neurones clés dans le paquet 2 (graine + 2 pas):")
for n in ('FlxAlpha','ExtAlpha','FlxPn','ExtPn','FlxGammaStat','FlxGammaDyn',
          'ExtGammaStat','ExtGammaDyn'):
    print(f"  {n:14s}: I_set={p.get(n+'.I_set',0):7.2f}  GO={p.get(n+'_St2.CurrentOn',0):7.2f}")
print("\nSynapses vers FlxAlpha (g_max paquet 2):")
for s in ('FlxIa_FlxAlpha','FlxIbInt_FlxAlpha','ExtIbInt_FlxAlpha',
          'ExtIaInt_FlxAlpha','FlxRenshaw_FlxAlpha','FlxPNPre_FlxAlpha'):
    print(f"  {s:22s}: g_max={p.get(s+'.g_max', 0):.2f}")
print("\nSynapses vers ExtAlpha:")
for s in ('ExtIa_ExtAlpha','ExtIbInt_ExtAlpha','FlxIbInt_ExtAlpha',
          'FlxIaInt_ExtAlpha','ExtRenshaw_ExtAlpha','ExtPNPre_ExtAlpha'):
    print(f"  {s:22s}: g_max={p.get(s+'.g_max', 0):.2f}")
