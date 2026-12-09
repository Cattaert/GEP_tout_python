#!/usr/bin/env python3
"""Test de la migration afférente: alias vieilles graines + sim + métriques."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker

V0 = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
b = gpb.PyBackend(V0)
adj = b.get_adjustable_params()
print("ajustables:", len(adj))
assert len(adj) == 52, "le nombre d'ajustables a changé!"

d = json.load(open('../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'))
params_old = d['family'][0]['params']
b.set_params(params_old)
print("set_params ancienne graine: OK (alias fonctionnent)")

t0 = time.time()
r = evaluate_worker((params_old, 5.0, 10.0, 100.0, 60.0))
print(f"sim: {time.time()-t0:.0f}s err={r['err']:.4f} (attendu ~14.1846)")
print(f"  mse={r['mse']:.4f} coactP={r['coactP']:.3f} varmse={r.get('varmse'):.4f} "
      f"ampl={r['bhv']['amplitude']:.1f}° speed={r['bhv']['max_speed']:.0f}°/s")

# vérif: les afférents sont posés et varient
b2 = gpb.PyBackend(V0)
b2.set_params(params_old)
traj = b2.run(collect_all_neurons=True)
va = traj['vm_all']
print("vm_all:", sorted(va.keys()))
for n in ('FlxIa', 'ExtIa', 'FlxIb', 'ExtIb'):
    v = va[n]
    print(f"  {n}: min={v.min():.2f} max={v.max():.2f} (variabilité {v.max()-v.min():.2f} mV)")
