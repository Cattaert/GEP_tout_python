#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TEST EN DIRECT de la chaîne gamma: Vm MN gamma -> fréquence -> fibres
intrafusales -> Ia. Vérification que les gamma stat/dyn ont bien un effet
sur la sensibilité du spindle (demande Daniel, 29 oct)."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
d = json.load(open('../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'))
p0 = d['seeds'][0]

def sim(params, label):
    b = gpb.PyBackend(MODEL)
    b.set_params(params)
    traj = b.run(collect_all_neurons=True)
    t, va = traj['time'], traj['vm_all']
    def at(n, ts=3.0):
        return float(va[n][(t >= ts-0.05) & (t < ts+0.05)].mean())
    intra = b._model['intrafusal']['FlxSpindle']
    print(f"--- {label} ---")
    for n in ('FlxGammaDyn', 'FlxGammaStat'):
        print(f"  Vm {n} à t=3s: {at(n):.2f} mV | I_set={params.get(n+'.I_set',0):.2f}")
    print(f"  gamma_freq appliquées: Bag1={intra['Bag1'].gamma_freq:.1f} "
          f"Bag2={intra['Bag2'].gamma_freq:.1f} Chain={intra['Chain'].gamma_freq:.1f} pps")
    print(f"  f_gamma Bag1 (activation): {intra['Bag1'].f_gamma:.3f}")
    ia = traj['ia']['FlxSpindle']
    print(f"  Ia spindle Flx: min={ia.min():.3f} max={ia.max():.3f}")
    print(f"  afférent FlxIa à t=3s: {at('FlxIa'):.2f} mV")
    print(f"  angle à t=5s: {float(traj['angle_deg'][(t>=4.95)&(t<5.05)].mean()):.1f}°")
    return traj

print("=== 1) graine 904 telle quelle ===")
sim(p0, "graine 904")

print("\n=== 2) FlxGammaStat.I_set DOUBLÉ (effet statique attendu sur Bag2/Chain) ===")
p2 = copy.deepcopy(p0)
p2['FlxGammaStat.I_set'] = p2.get('FlxGammaStat.I_set', 0.0) * 2
sim(p2, "FlxGammaStat x2")

print("\n=== 3) FlxGammaStat.I_set = 0 (plus de charge statique) ===")
p3 = copy.deepcopy(p0)
p3['FlxGammaStat.I_set'] = 0.0
sim(p3, "FlxGammaStat = 0")

print("\n=== 4) FlxGammaDyn.I_set DOUBLÉ (effet dynamique attendu sur Bag1) ===")
p4 = copy.deepcopy(p0)
p4['FlxGammaDyn.I_set'] = p4.get('FlxGammaDyn.I_set', 0.0) * 2
sim(p4, "FlxGammaDyn x2")
