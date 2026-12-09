#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare les 3 modes GTO sur le rejeu actif 62 (mod52IaIbNew)."""
import sys, os, json
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _SCRIPTS)
os.chdir(_SCRIPTS)
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'json', 'V0.json')
d = json.load(open(os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP',
                                'seeds_0', 'seeds_0_err1.json')))
params = next(f for f in d['all_runs'] if f['sim_nb'] == 62)['params']

res = {}
for tag, tm, mode, tau_f in (("mileusnic", None, "mileusnic", 0.05),
                             ("tau_max 0.5", 0.5, "mileusnic", 0.05),
                             ("suivi tau 50ms", None, "suivi", 0.05)):
    b = gpb.PyBackend(MODEL)
    b.dic_model.setdefault('golgi_tendon_organ', {}).setdefault('params', {})
    if tm is not None:
        b.dic_model['golgi_tendon_organ']['params']['tau_max'] = tm
    b.dic_model['golgi_tendon_organ']['params']['mode'] = mode
    b.dic_model['golgi_tendon_organ']['params']['tau_follow'] = tau_f
    st = jb.extract(b, params=params)
    res[tag] = jb.run_jit(st, collect_every=1)
    print(tag, "rejoué", flush=True)

t = res['mileusnic']['time']
for muscle in ('Flx', 'Ext'):
    print(f"\n=== {muscle} ===")
    for lab, a, bfin in (("mouvement 5-6.5s", 5.0, 6.5),
                         ("post-mvt 6.5-8s", 6.5, 8.0),
                         ("post-mvt 8-10s", 8.0, 10.0)):
        masq = (t >= a) & (t <= bfin)
        ligne = f"  {lab:16s}:"
        for tag in res:
            ib = res[tag]['ib'][muscle][masq]
            ligne += f"  {tag}: moy={ib.mean():6.2f} ptp={np.ptp(ib):6.2f}"
        print(ligne, flush=True)

for tag in res:
    ang = res[tag]['angle_deg']
    print(f"{tag}: angle final {ang[-1]:.2f} deg, max {ang.max():.2f}")
