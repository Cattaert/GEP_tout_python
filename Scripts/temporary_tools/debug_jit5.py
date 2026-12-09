#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit5.py — Compare chaque constante de la fibre et le d2T pas 1."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

b = gpb.PyBackend(MODEL)
b.set_params(params)
if b._model is None:
    b._model = b._build_model()
sp = b._model['spindle']['FlxSpindle']
fib = sp.dyn_fiber

st = jb.extract(gpb.PyBackend(MODEL), params=params)
fp = st['fib_params']
names = jb.FIB_PARAMS
print("constantes fibre 0 (bag1 Flx): objet vs array")
for i, p in enumerate(names):
    obj = getattr(fib, p)
    arr = fp[0, i]
    flag = "" if obj == arr else "  <-- DIFFÉRENT"
    print(f"  {p:20s}: objet={obj!r:24} array={arr!r:24}{flag}")
print("\nM =", fib.M, " Ksr =", fib.Ksr, " Ksr/M =", fib.Ksr/fib.M)
print("F_gamma =", fib.F_gamma)

# d2T au pas 1 avec les valeurs connues:
# T0=1.5462305477375478e-07, dT0=0.015462305477375477,
# f_gamma1=5.498207369232127e-05, gf=49.978723881027584,
# L=0.33898/0.34, dL=0, d2L=0
L = 0.33898 / sp.L0
T0 = 1.5462305477375478e-07
dT0 = 0.015462305477375477
fg1 = 5.498207369232127e-05
gf = 49.978723881027584
dt = st['dt']
f_g = fg1  # après update pas 1
B = fib.beta + fib.beta_dyn*f_g + fib.beta_stat*f_g
C = fib.C_lengthening  # dL=0 -> C_len
d2T = (fib.Ksr/fib.M)*(C*B*(0.0 - T0/fib.Ksr)
                       + fib.Kpr*(L - fib.L0sr - T0/fib.Ksr - fib.L0pr)
                       + fib.M*0.0 + fib.F_gamma*f_g - T0)
dT1 = dT0 + dt*d2T
print(f"\nd2T(pas1) recalculé objets = {d2T!r}")
print(f"dT1 attendu objet = 0.030878160096803945")
print(f"dT1 recalculé     = {dT1!r}")
print(f"(ref kernel dT1 = 0.03092494412096715)")
