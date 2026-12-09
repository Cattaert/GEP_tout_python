#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test des deux err (err_cma vs varr_err) sur la graine 305."""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
from rgep_python import evaluate_full

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'
MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
d = json.load(open(RESULT))
entry = d['family'][305]

print("=== graine 305 via evaluate_worker (CMA) ===")
r = evaluate_worker((entry['params'], 5.0, 10.0, 100.0, 60.0))
print(f"  err_cma  (mse_cible+coactP+otherP+slowMvtP) = {r['err']:.4f}")
print(f"  mse_cible = {r.get('mse_cible'):.4f}")
print(f"  varmse    = {r.get('varmse'):.4f}")
print(f"  varr_err  (varmse+coactP+otherP)            = {r.get('varr_err'):.4f}")
print(f"  coactP    = {r['coactP']:.4f}")
pen = r.get('penalities', {})
op = sum(v for v in pen.values() if isinstance(v, (int, float)))
print(f"  otherP    = {op:.4f}")

print("\n=== même graine via evaluate_full (rGEP) ===")
from rgep_python import make_optset
optSet = make_optset(coactP_weight=100.0)
rr = evaluate_full((entry['params'], optSet))
print(f"  err (rGEP) = {rr['err']:.4f} | varmse = {rr['varmse']:.4f} | "
      f"varr_err = {rr.get('varr_err', '?'):.4f}")
