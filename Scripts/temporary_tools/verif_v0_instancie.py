#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validation ultime: simuler le run 0 avec le V0 instancié et comparer err."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_metrics as gm

V0_NEW = '/tmp/V0_run0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
run0 = d['all_runs'][0]

optSet = dict(gm.GEP_PARAMS)
optSet["xCoactPenality1"] = 100.0
optSet["xCoactPenality2"] = 100.0

# 1) simulation AVEC les params (référence)
import cmaes_python as cma
cma.MODEL_PATH = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
res_ref = cma.evaluate_worker((run0['params'], 5.0, 10.0, 100.0, 60.0))

# 2) simulation SANS params sur le V0 instancié (les params sont DANS le json)
cma.MODEL_PATH = V0_NEW
res_new = cma.evaluate_worker(({}, 5.0, 10.0, 100.0, 60.0))

print(f"err référence (params + V0 original): {res_ref['err']:.9f}")
print(f"err V0 instancié (aucun param):      {res_new['err']:.9f}")
print(f"écart: {abs(res_ref['err'] - res_new['err']):.3g}")
same = abs(res_ref['err'] - res_new['err']) < 1e-6
print("VERDICT:", "IDENTIQUES ✓" if same else "** DIFFÉRENTS **")
