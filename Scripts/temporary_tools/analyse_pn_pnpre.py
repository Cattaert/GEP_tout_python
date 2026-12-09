#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyse_pn_pnpre.py — Transfert PN -> PNPre (demande Daniel 4 nov):
1. Traces réelles du rejeu 62: Vm FlxPn vs FlxPNPre (et Ext): corrélation, écart
2. Modèle quasi-statique: Vm_PNPre = [-70 + Rm*(g_h*0 + g_a*(-90))] / [1 + Rm*(g_h+g_a)]
   avec g_h = gmax_h * norm(Vm_PN_h), g_a = gmax_a * norm(Vm_PN_a)
   -> g_max optimaux par moindres carrés sur tout le rejeu
3. Courbe de transfert g_max -> écart moyen |PNPre - PN|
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
st = jb.extract(b, params=params)
traj = jb.run_jit(st, collect_every=100)   # 1 kHz suffit
t = traj['time']

vF = traj['vm_all']['FlxPn'];      vE = traj['vm_all']['ExtPn']
vFpre = traj['vm_all']['FlxPNPre']; vEpre = traj['vm_all']['ExtPNPre']

# 1) comparaison brute (fenêtre active 4-10 s)
masq = t >= 4.0
for a_, b_ in (('Flx', 'Flx'), ('Ext', 'Ext')):
    x = traj['vm_all'][f'{a_}Pn'][masq]; y = traj['vm_all'][f'{b_}PNPre'][masq]
    print(f"Vm {a_}Pn vs {b_}PNPre: corr={np.corrcoef(x, y)[0,1]:.3f} "
          f"écart moy={np.abs(x-y).mean():.2f} mV "
          f"(Pn moy={x.mean():.1f}, PNPre moy={y.mean():.1f})")
# et le croisement
for a_, b_ in (('Ext', 'Flx'), ('Flx', 'Ext')):
    x = traj['vm_all'][f'{a_}Pn'][masq]; y = traj['vm_all'][f'{b_}PNPre'][masq]
    print(f"Vm {a_}Pn vs {b_}PNPre (croisé): corr={np.corrcoef(x, y)[0,1]:.3f} "
          f"écart moy={np.abs(x-y).mean():.2f} mV")

# 2) modèle quasi-statique et g_max optimaux
def norm(vm):
    return np.clip((vm + 65.0) / 45.0, 0.0, 1.0)

def predict(v_pn_h, v_pn_a, g_h, g_a, v_rest=-70.0, veq_h=0.0, veq_a=-90.0,
            rm=1.0):
    gh = g_h * norm(v_pn_h)
    ga = g_a * norm(v_pn_a)
    return (v_rest + rm * (gh * veq_h + ga * veq_a)) / (1.0 + rm * (gh + ga))

masq2 = (t >= 4.5) & (t <= 10.0)
best = None
for g_h in np.arange(0.5, 6.01, 0.05):
    for g_a in np.arange(0.0, 4.01, 0.05):
        pred_F = predict(vF[masq2], vE[masq2], g_h, g_a)
        pred_E = predict(vE[masq2], vF[masq2], g_h, g_a)
        # objectif: PNPre proche de SON PN homonyme
        err = np.abs(pred_F - vFpre[masq2]).mean() + \
              np.abs(pred_E - vEpre[masq2]).mean()
        if best is None or err < best[0]:
            best = (err, g_h, g_a, pred_F.copy(), pred_E.copy())
err, g_h_opt, g_a_opt, pF, pE = best
print(f"\n=== g_max optimaux (moindres carrés, objectif PNPre ≈ PN homonyme) ===")
print(f"g_max homonyme = {g_h_opt:.2f} | g_max antagoniste = {g_a_opt:.2f}")
print(f"erreur moyenne absolue: {err:.2f} mV")
m2 = masq2
print(f"  FlxPNPre: réel moy={vFpre[m2].mean():.1f}, prédit moy={pF.mean():.1f}, "
      f"corr={np.corrcoef(pF, vFpre[m2])[0,1]:.3f}")
print(f"  ExtPNPre: réel moy={vEpre[m2].mean():.1f}, prédit moy={pE.mean():.1f}, "
      f"corr={np.corrcoef(pE, vEpre[m2])[0,1]:.3f}")

# 3) courbe d'écart vs g_max homonyme (g_a fixé à l'optimal)
print("\n=== écart moyen |PNPre - PN| vs g_max homonyme (g_a = optimal) ===")
for g_h in (0.5, 1.0, 1.5, 2.0, g_h_opt, 3.0, 4.0, 5.0):
    pred_F = predict(vF[m2], vE[m2], g_h, g_a_opt)
    pred_E = predict(vE[m2], vF[m2], g_h, g_a_opt)
    e = np.abs(pred_F - vFpre[m2]).mean() + np.abs(pred_E - vEpre[m2]).mean()
    print(f"  g_max={g_h:4.2f}: écart total={e:6.2f} mV")
