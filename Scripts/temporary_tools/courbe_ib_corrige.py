#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
courbe_ib_corrige.py — Courbe d'activation Ib CORRIGÉE (tau_max + lissage)
pendant une rampe 100° à 300°/s passive, comparée au GTO actuel.
PNG: Simulations/mod52IaIbNew/GEP/Ib_corrige_rampe100_300.png (incrémenté).
"""
import sys, os, json, copy
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _SCRIPTS)
os.chdir(_SCRIPTS)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rampes_gamma as rg
import gep_backend as gpb

MODEL_PASSIF = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew',
                            'json', 'V0_passif.json')
OUTDIR = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP')

d = json.load(open(os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP',
                                'seeds_0', 'seeds_0_err1.json')))
p0 = d['all_runs'][0]['params']

res = {}
for tag, tm, lis in (("actuel", None, 1), ("corrige", 0.5, 500)):
    b = gpb.PyBackend(MODEL_PASSIF)
    b.dic_model.setdefault('golgi_tendon_organ', {}).setdefault('params', {})
    b.dic_model['golgi_tendon_organ']['params']['tau_max'] = tm
    b.dic_model['golgi_tendon_organ']['params']['lissage_dTdt'] = lis
    res[tag] = rg.sim_servo(copy.deepcopy(p0), b.dic_model, 100.0, 300.0,
                            t_start=1.0)
    print(tag, "simulé", flush=True)

t = res['corrige']['time']
fin_rampe = 1.0 + 100.0 / 300.0

fig, axes = plt.subplots(4, 1, figsize=(13, 12), sharex=True)
ax = axes[0]
ax.plot(t, res['corrige']['angle'], 'k-', lw=1, label='angle')
ax.plot(t, res['corrige']['angle_cible'], 'g--', lw=1, label='cible')
ax.axvspan(1.0, fin_rampe, alpha=.12, color='gray')
ax.set_ylabel('angle (°)'); ax.legend(fontsize=8); ax.grid(alpha=.3)
ax.set_title('Rampe 100° à 300°/s passive (V0_passif, mod52IaIbNew) — '
             'GTO corrigé: tau_max=0.5 s, lissage dT/dt 5 ms')

for ax, muscle, coul in ((axes[1], 'Flx', 'r'), (axes[2], 'Ext', 'b')):
    ax.plot(t, res['actuel']['ib'][muscle], coul + '-', lw=1, alpha=.6,
            label=f'Ib {muscle} GTO actuel')
    ax.plot(t, res['corrige']['ib'][muscle], 'k-', lw=1.2,
            label=f'Ib {muscle} GTO corrigé')
    ax.axvspan(1.0, fin_rampe, alpha=.12, color='gray')
    ax.set_ylabel(f'Ib {muscle} (pps)')
    ax.legend(fontsize=8); ax.grid(alpha=.3)

ax = axes[3]
ax.plot(t, res['corrige']['muscles']['FlxMuscle'], 'r-', lw=1, label='T fléchisseur')
ax.plot(t, res['corrige']['muscles']['ExtMuscle'], 'b-', lw=1, label='T extenseur')
ax.axvspan(1.0, fin_rampe, alpha=.12, color='gray')
ax.set_ylabel('tensions (N)'); ax.set_xlabel('t (s)')
ax.legend(fontsize=8); ax.grid(alpha=.3)

fig.tight_layout()
_BASE = os.path.join(OUTDIR, 'Ib_corrige_rampe100_300')
OUT = _BASE + '.png'
_n = 1
while os.path.exists(OUT):
    OUT = f"{_BASE}_{_n}.png"
    _n += 1
fig.savefig(OUT, dpi=110)
print("PNG:", OUT, flush=True)

# chiffres clés
for muscle in ('Flx', 'Ext'):
    for lab, a, bfin in (("mouvement [1,1.4s]", 1.0, 1.4),
                         ("tardif [5,10s]", 5.0, 10.0)):
        m = (t >= a) & (t <= bfin)
        print(f"{muscle} {lab}: Ib corrigé moy="
              f"{res['corrige']['ib'][muscle][m].mean():.3f} "
              f"ptp={np.ptp(res['corrige']['ib'][muscle][m]):.3f} pps")
