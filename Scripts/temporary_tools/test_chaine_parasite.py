#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vérifie la chaîne parasite: spindle→Ia→Alpha→PotMuscle→A→T→Ib au plateau."""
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
m = (t >= 8.0) & (t <= 8.1)
print("Vm au plateau (moyennes, condition passive):")
for n in ('FlxIa', 'FlxAlpha', 'FlxPotMuscle', 'FlxPn', 'FlxIb', 'FlxIbInt',
          'ExtPotMuscle', 'ExtAlpha'):
    print(f"  {n:14s}: {traj['vm_all'][n][m].mean():8.3f} mV")
print(f"\nA Flx = {traj['A']['FlxMuscle'][m].mean():.3f} N  "
      f"(équilibre: Vm PotMuscle doit être ~-54.9 mV pour A=18.6)")
print(f"T Flx = {traj['muscles']['FlxMuscle'][m].mean():.3f} N  "
      f"= A/(1+Kpe/Kse) attendu")
print(f"Ib Flx = {traj['ib']['Flx'][m].mean():.2f} pps")
# seuils
import gep_backend as gpb
b = gpb.PyBackend(MODEL)
if b._model is None:
    b._model = b._build_model()
for s in ('FlxIa_FlxAlpha', 'FlxAlpha_FlxPotMuscle', 'FlxIb_FlxPn', 'FlxIb_FlxIbInt'):
    syn = b._model['synapse'][s]
    print(f"  {s}: V_thr={syn.V_thr} g_max={syn.g_max:.2f} Veq={syn.Veq}")
