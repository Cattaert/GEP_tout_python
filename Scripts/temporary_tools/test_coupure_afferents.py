#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_coupure_afferents.py — Attribue la tension parasite A=18.6 N (plateau
passif, rampe 100°/300°/s) en coupant les afférences une à une:
  rien (référence) / Ia coupée / Ib coupée / les deux.
Interprétation: si A tombe à 0 quand on coupe X, le chemin X entretenait la
tension. La boucle Ia->Alpha->muscle->spindle est de toute façon coupée par
le servo (longueur imposée); restent le drive Ia tonique (gamma) et la boucle
Ib interne (T->Ib->FlxIb->FlxIbInt->Alpha->T).
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

print("Attribution de la tension parasite — rampe 100° à 300°/s, plateau 8-8.1s")
print(f"{'coupure':>12} | {'A Flx':>8} {'T Flx':>8} {'Ib Flx':>8} | "
      f"{'Vm FlxAlpha':>11} {'Vm FlxIbInt':>11}")
print("-" * 74)
for couper in ((), ('Ia',), ('Ib',), ('Ia', 'Ib')):
    traj = rg.sim_servo(copy.deepcopy(p0), MODEL, 100.0, 300.0,
                        t_start=1.0, couper=couper)
    t = traj['time']
    m = (t >= 8.0) & (t <= 8.1)
    label = "rien (réf)" if not couper else "+".join(couper)
    print(f"{label:>12} | "
          f"{traj['A']['FlxMuscle'][m].mean():8.3f} "
          f"{traj['muscles']['FlxMuscle'][m].mean():8.3f} "
          f"{traj['ib']['Flx'][m].mean():8.3f} | "
          f"{traj['vm_all']['FlxAlpha'][m].mean():11.3f} "
          f"{traj['vm_all']['FlxIbInt'][m].mean():11.3f}", flush=True)
