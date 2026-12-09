#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
courbe_ib_rejeu62.py — LA différence visible: rejeu ACTIF de la graine 62
(mod52IaIbNew) avec GTO origine vs corrigé (tau_max 0.5 + lissage 5 ms).
Le mouvement passe en butée avec le GTO corrigé (graine équilibrée avec
l'artéfact — repeuplement requis), mais les Ib montrent la différence:
  - origine: Ib Flx/Ext figés à ~44/30 pps après le mouvement (T=0!)
  - corrigé: Ib retombent à ~0 avec la tension
PNG: Simulations/mod52IaIbNew/GEP/Ib_rejeu62_actuel_vs_corrige.png (incrémenté)
"""
import sys, os, json
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _SCRIPTS)
os.chdir(_SCRIPTS)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import gep_backend as gpb
import jit_backend as jb

MODEL = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'json', 'V0.json')
OUTDIR = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP')

d = json.load(open(os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP',
                                'seeds_0', 'seeds_0_err1.json')))
params = next(f for f in d['all_runs'] if f['sim_nb'] == 62)['params']

res = {}
for tag, tm, lis in (("actuel", None, 1), ("corrige", 0.5, 500)):
    b = gpb.PyBackend(MODEL)
    b.dic_model.setdefault('golgi_tendon_organ', {}).setdefault('params', {})
    b.dic_model['golgi_tendon_organ']['params']['tau_max'] = tm
    b.dic_model['golgi_tendon_organ']['params']['lissage_dTdt'] = lis
    st = jb.extract(b, params=params)
    res[tag] = jb.run_jit(st, collect_every=1)
    print(tag, "rejoué", flush=True)

t = res['actuel']['time']
fig, axes = plt.subplots(4, 1, figsize=(13, 12), sharex=True)
ax = axes[0]
ax.plot(t, res['actuel']['angle_deg'], 'k-', lw=1, label='GTO actuel (butée 130°)')
ax.plot(t, res['corrige']['angle_deg'], 'm-', lw=1, alpha=.7,
        label='GTO corrigé (mouvement détruit — attendu, repeuplement requis)')
ax.axvspan(5.0, 6.5, alpha=.12, color='gray')
ax.set_ylabel('angle (°)'); ax.legend(fontsize=8); ax.grid(alpha=.3)
ax.set_title('Rejeu ACTIF graine 62 (mod52IaIbNew) — Ib: origine vs corrigé\n'
             'la différence Ib n\'est visible qu\'en mouvement actif, pas en rampe passive')

for ax, muscle, coul in ((axes[1], 'Flx', 'r'), (axes[2], 'Ext', 'b')):
    ax.plot(t, res['actuel']['ib'][muscle], coul + '-', lw=1, alpha=.6,
            label=f'Ib {muscle} GTO actuel — figé à '
                  f'{res["actuel"]["ib"][muscle][(t>=8)&(t<=10)].mean():.1f} pps')
    ax.plot(t, res['corrige']['ib'][muscle], 'k-', lw=1.2,
            label=f'Ib {muscle} GTO corrigé — '
                  f'{res["corrige"]["ib"][muscle][(t>=8)&(t<=10)].mean():.2f} pps')
    ax.axvspan(5.0, 6.5, alpha=.12, color='gray')
    ax.set_ylabel(f'Ib {muscle} (pps)')
    ax.legend(fontsize=8); ax.grid(alpha=.3)

ax = axes[3]
ax.plot(t, res['actuel']['muscles']['FlxMuscle'], 'r-', lw=1, label='T fléchisseur (actuel)')
ax.plot(t, res['actuel']['muscles']['ExtMuscle'], 'b-', lw=1, alpha=.6,
        label='T extenseur (actuel)')
ax.axvspan(5.0, 6.5, alpha=.12, color='gray')
ax.set_ylabel('tensions (N) — GTO actuel'); ax.set_xlabel('t (s)')
ax.legend(fontsize=8); ax.grid(alpha=.3)

fig.tight_layout()
_BASE = os.path.join(OUTDIR, 'Ib_rejeu62_actuel_vs_corrige')
OUT = _BASE + '.png'
_n = 1
while os.path.exists(OUT):
    OUT = f"{_BASE}_{_n}.png"
    _n += 1
fig.savefig(OUT, dpi=110)
print("PNG:", OUT, flush=True)
