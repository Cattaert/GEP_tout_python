#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit6.py — Trouve la première synapse/neurone divergent en
recalculant g et Isyn depuis les traces vm_all des deux côtés."""
import sys, os, json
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
traj_ref = b.run(collect_all_neurons=True)
st = jb.extract(gpb.PyBackend(MODEL), params=params)
traj_jit = jb.run_jit(st, collect_every=1)

n = min(len(traj_ref['time']), len(traj_jit['time']))
vr, vj = traj_ref['vm_all'], traj_jit['vm_all']
names = list(vr.keys())

# première divergence par neurone (seuil 1e-12 relatif)
firsts = {}
for nm in names:
    r, j = vr[nm][:n], vj[nm][:n]
    for i in range(n):
        if abs(r[i]-j[i]) > 1e-12*max(1.0, abs(r[i])):
            firsts[nm] = (i, r[i], j[i])
            break
for nm, (i, r, j) in sorted(firsts.items(), key=lambda kv: kv[1][0])[:6]:
    print(f"{nm:14s}: pas {i} (t={traj_ref['time'][i]:.5f}s) "
          f"ref={r:.9f} jit={j:.9f} diff={r-j:.3g}")

# pour le premier neurone divergent: quelles synapses d'entrée, quelles g?
worst = min(firsts.items(), key=lambda kv: kv[1][0])[0]
i0 = firsts[worst][0]
print(f"\n=== analyse de {worst} au pas {i0} ===")
b3 = gpb.PyBackend(MODEL)
b3.set_params(params)
if b3._model is None:
    b3._model = b3._build_model()
dic = b3.dic_model
syns = dic["neuron"][worst]["input_synapse"]
for s in syns:
    if s not in dic["synapse"]:
        continue
    pre = dic["synapse"][s]["neuron_pre"]
    post = dic["synapse"][s]["neuron_post"]
    info = dic["synapse"][s]
    # g depuis la trace
    for side, vv in (("ref", vr), ("jit", vj)):
        v_pre = vv[pre][i0-1]  # g du pas i0 calc depuis Vm_pre du pas i0?
        # NB: g au pas i est calculé depuis Vm_pre au pas i (section 3 après 2)
        v_pre_i = vv[pre][i0]
        thr = info['params']['V_thr']; sat = info['params']['V_sat']
        gmax = info['params']['g_max']; Veq = info['params']['Veq']
        g = 0.0 if v_pre_i <= thr else (gmax if v_pre_i > sat else
            gmax*(v_pre_i-thr)/(sat-thr))
        isyn = g*(-vv[post][i0] + Veq)
        print(f"  {s}: pre={pre} Vm_pre[{i0}]={v_pre_i!r} g={g:.6g} "
              f"Isyn={isyn!r} [{side}]")
