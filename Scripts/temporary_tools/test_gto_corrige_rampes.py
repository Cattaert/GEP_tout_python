#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare le GTO actuel vs corrigé (tau_max + lissage) sur la rampe passive."""
import sys, os, json, copy
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _SCRIPTS)         # rampes_gamma, gep_backend dans Scripts/
os.chdir(_SCRIPTS)
import numpy as np
import rampes_gamma as rg
import gep_backend as gpb

MODEL_PASSIF = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew',
                            'json', 'V0_passif.json')

d = json.load(open(os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP',
                                'seeds_0', 'seeds_0_err1.json')))
p0 = d['all_runs'][0]['params']

for tag, tm, lis in (("actuel", None, 1), ("corrige", 0.5, 500)):
    b = gpb.PyBackend(MODEL_PASSIF)
    b.dic_model.setdefault('golgi_tendon_organ', {}).setdefault('params', {})
    b.dic_model['golgi_tendon_organ']['params']['tau_max'] = tm
    b.dic_model['golgi_tendon_organ']['params']['lissage_dTdt'] = lis
    traj = rg.sim_servo(copy.deepcopy(p0), b.dic_model, 100.0, 300.0, t_start=1.0)
    t = traj['time']
    print(f"\n=== {tag} — rampe 100°/300°/s passive ===", flush=True)
    for lab, a, bfin in (("pendant rampe [1,1.4s]", 1.0, 1.4),
                         ("post-rampe [1.5,2.5s]", 1.5, 2.5),
                         ("tardif [5,10s]", 5.0, 10.0)):
        m = (t >= a) & (t <= bfin)
        print(f"  {lab:22s}: Ib Flx moy={traj['ib']['Flx'][m].mean():7.3f} "
              f"ptp={np.ptp(traj['ib']['Flx'][m]):7.3f} | "
              f"Ib Ext moy={traj['ib']['Ext'][m].mean():7.3f} "
              f"ptp={np.ptp(traj['ib']['Ext'][m]):7.3f}", flush=True)
    m_r = (t >= 1.0) & (t <= 1.34)
    print(f"  Ia Flx rampe: {traj['ia']['FlxSpindle'][m_r].min():.4f} -> "
          f"{traj['ia']['FlxSpindle'][m_r].max():.4f}", flush=True)
