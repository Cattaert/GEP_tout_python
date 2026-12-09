#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_sync_ib62.py — Les pics Ib synchrones Flx/Ext du rejeu 62 corrigé:
butée (chocs mécaniques communs aux deux tensions) ou artefact GTO?
1. Quand l'angle atteint-il 130°?
2. Les pics Ib coïncident-ils avec des pics de T (Flx OU Ext)?
3. T Flx et T Ext sont-elles synchrones (corrélation)?
4. Un pic Ib apparaît-il SANS pic de tension correspondant? (artefact GTO)
"""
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

b = gpb.PyBackend(MODEL)
b.dic_model.setdefault('golgi_tendon_organ', {}).setdefault('params', {})
b.dic_model['golgi_tendon_organ']['params']['tau_max'] = 0.5
b.dic_model['golgi_tendon_organ']['params']['lissage_dTdt'] = 500
st = jb.extract(b, params=params)
traj = jb.run_jit(st, collect_every=1)
t = traj['time']

ang = traj['angle_deg']
T_F = traj['muscles']['FlxMuscle']
T_E = traj['muscles']['ExtMuscle']
Ib_F = traj['ib']['Flx']
Ib_E = traj['ib']['Ext']

# 1) arrivée en butée
i130 = np.argmax(ang >= 129.9)
print(f"angle: atteint 130° au pas {i130} (t={t[i130]:.3f} s)")
# rebonds: nombre de franchissements de 129.9
franch = np.sum(np.diff((ang >= 129.9).astype(int)) == 1)
print(f"nombre de franchissements de la butée: {franch}")

# 2) fenêtre 5-6.5 s: pics Ib et T correspondants
masq = (t >= 5.0) & (t <= 6.5)
tw = t[masq]
TF, TE = T_F[masq], T_E[masq]
IF, IE = Ib_F[masq], Ib_E[masq]

def pics(x, seuil_rel=0.3, min_ecart=int(0.005/1e-5)):
    s = x.max()
    if s <= 0: return np.array([], dtype=int)
    au_dessus = x > seuil_rel * s
    idx = np.where(au_dessus)[0]
    if len(idx) == 0: return np.array([], dtype=int)
    groups = np.split(idx, np.where(np.diff(idx) > min_ecart)[0] + 1)
    return np.array([g[int(np.argmax(x[g]))] for g in groups])

pF, pE = pics(IF), pics(IE)
print(f"\nfenêtre 5-6.5 s: {len(pF)} pics Ib Flx, {len(pE)} pics Ib Ext")
print(f"t pics Ib Flx: {np.round(tw[pF], 3)[:10]}")
print(f"t pics Ib Ext: {np.round(tw[pE], 3)[:10]}")

# 3) au moment de chaque pic Ib: y a-t-il un pic de T?
for nom, pidx, T in (("Flx", pF, TF), ("Ext", pE, TE)):
    print(f"\npics Ib {nom}:")
    for i in pidx[:8]:
        # tension au pic Ib et dans les 20 ms précédents
        voisin = T[max(0, i-2000):i+200]
        print(f"  t={tw[i]:.3f}s Ib={IF[i] if nom=='Flx' else IE[i]:6.1f} pps | "
              f"T Flx={TF[i]:7.2f} T Ext={TE[i]:7.2f} | "
              f"T {nom} max voisinage={voisin.max():7.2f} N")

# 4) corrélation T Flx vs T Ext (synchronie)
c = np.corrcoef(TF, TE)[0, 1]
print(f"\ncorrélation T Flx / T Ext sur [5,6.5s]: {c:.3f}")
c2 = np.corrcoef(np.diff(TF), np.diff(TE))[0, 1]
print(f"corrélation dT Flx / dT Ext: {c2:.3f}")

# 5) angle pendant cette fenêtre
print(f"\nangle sur [5,6.5s]: min={ang[masq].min():.1f} max={ang[masq].max():.1f} "
      f"final={ang[masq][-1]:.1f}")
