#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verif_jit_multi.py — Vérifie err identiques backend vs JIT sur 5 graines."""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import gep_metrics as gm
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
runs = d['all_runs']
tries = sorted(range(len(runs)), key=lambda i: runs[i]['err'])
idx = tries[:2] + random.Random(5).sample(range(len(runs)), 2) + [tries[-1]]

optSet = dict(gm.GEP_PARAMS)
optSet["xCoactPenality1"] = 100.0
optSet["xCoactPenality2"] = 100.0

n_ok = 0
for i in idx:
    params = runs[i]['params']
    b = gpb.PyBackend(MODEL)
    b.set_params(params)
    tr = b.run()
    res_r = gm.getbehavElts(tr, optSet)
    st = jb.extract(gpb.PyBackend(MODEL), params=params)
    tj = jb.run_jit(st)
    res_j = gm.getbehavElts(tj, optSet)
    same = abs(res_r['err'] - res_j['err']) < 1e-9
    n_ok += same
    print(f"run {i:3d}: err ref={res_r['err']:.9f} jit={res_j['err']:.9f} "
          f"{'IDENTIQUE' if same else '** DIFFÉRENT **'}", flush=True)
print(f"\n=== {n_ok}/{len(idx)} err identiques ===")
