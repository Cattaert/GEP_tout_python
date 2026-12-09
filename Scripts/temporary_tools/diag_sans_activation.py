#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diag_sans_activation.py — Avec g=0 (gravité commentée) et bras étendu à 0°,
un bras sans activation doit rester à 0° (Daniel, 23 oct).

Si le test SET=-20 montre 130°, quelque chose d'autre pousse le bras:
la tension ACTIVE résiduelle (stimulus_tension du Vm résiduel) ou un
déséquilibre dans l'initialisation (L_init des muscles / displacement).

On trace ici, avec TOUTE activation coupée (SET -20, GO 0):
 - Vm des MN au cours du temps (doivent converger vers V_rest ou moins)
 - tensions Flx/Ext au cours du temps
 - angle au cours du temps
 - et on vérifie l'initialisation mécanique (L_init, displacement, alpha0)
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'
d = json.load(open(RESULT))
entry = d['family'][305]

PAQUET2 = {"FlxGammaStat.I_set": 2.0, "FlxPn.I_set": -2.0,
           "FlxPn_St2.CurrentOn": 2.0, "FlxIa_FlxAlpha.g_max": -2.0,
           "FlxAlpha.I_set": -2.0}
p = copy.deepcopy(entry['params'])
for k, v in PAQUET2.items():
    p[k] = p.get(k, 0.0) + v
# silence total préparatoire (et GO=0 pour ne pas déclencher)
for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn"):
    p[f"{n}.I_set"] = -20.0
    p[f"{n}_St2.CurrentOn"] = 0.0

b = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
b.set_params(p)

# initialisation mécanique
mech_init = b._build_model()['mech']
print("=== initialisation mécanique ===")
for k in ('LFlxMuscle_init', 'LExtMuscle_init', 'r_poulie', 'inertie'):
    print(f"  {k} = {getattr(mech_init, k, '?')}")
print(f"  L init: Flx={mech_init.L['Flx']:.4f} Ext={mech_init.L['Ext']:.4f}")
print(f"  alpha init = {np.degrees(mech_init.alpha):.2f}°")

traj = b.run(collect_all_neurons=True)
t, va = traj['time'], traj['vm_all']

# échantillonner l'angle et les tensions à 0, 1, 2, 3, 4, 5 s
print("\n=== évolution sans activation (SET -20, GO 0) ===")
for ts in (0.0, 1.0, 2.0, 3.0, 4.0, 4.9):
    i = int(ts / (t[1]-t[0]))
    print(f"  t={ts:.0f}s: angle={traj['angle_deg'][i]:7.2f}° "
          f"T_Flx={traj['muscles']['FlxMuscle'][i]:7.3f} N "
          f"T_Ext={traj['muscles']['ExtMuscle'][i]:7.3f} N "
          f"Vm FlxAlpha={va['FlxAlpha'][i]:8.2f} mV")

# où est le basculement ? première fois que |angle| > 5°
i_dep = np.argmax(np.abs(traj['angle_deg']) > 5)
print(f"\nbras quitte 0° à t = {t[i_dep]:.3f} s")
print(f"à cet instant: Vm FlxAlpha={va['FlxAlpha'][i_dep]:.2f} mV, "
      f"T_Flx={traj['muscles']['FlxMuscle'][i_dep]:.3f} N, "
      f"T_Ext={traj['muscles']['ExtMuscle'][i_dep]:.3f} N")
