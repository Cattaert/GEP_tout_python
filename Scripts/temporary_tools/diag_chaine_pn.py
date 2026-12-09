#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diag_chaine_pn.py — La voie FlxIa→FlxPn (g=11.25!)→FlxPNPre→FlxAlpha explique
les 60 N préparatoires malgré FlxAlpha SET=-20: FlxIa=-63.3 mV > seuil -65
-> synapse active en permanence (décharge spontanée du spindle) -> FlxPn
dépolarisé -> FlxPNPre (g=12) -> FlxAlpha.

Test: silence préparatoire + FlxIa_FlxPn.g_max réduit par pas.
Prédiction (Daniel): sans cette voie, FlxPn/FlxAlpha restent silencieux et
le bras RESTE À 0° (g=0, bras étendu).
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb

d = json.load(open('../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'))
entry = d['family'][305]
PAQUET2 = {"FlxGammaStat.I_set": 2.0, "FlxPn.I_set": -2.0,
           "FlxPn_St2.CurrentOn": 2.0, "FlxIa_FlxAlpha.g_max": -2.0,
           "FlxAlpha.I_set": -2.0}

def silence(params, gmax_flxia_flxpn):
    p = copy.deepcopy(params)
    for k, v in PAQUET2.items():
        p[k] = p.get(k, 0.0) + v
    for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn"):
        p[f"{n}.I_set"] = -20.0
        p[f"{n}_St2.CurrentOn"] = 0.0
    # la voie directe et la voie Pn coupées
    p["FlxSpindle_FlxAlpha.g_max"] = gmax_flxia_flxpn   # legacy name (alias -> FlxIa_FlxAlpha)
    p["FlxSpindle_FlxPn.g_max"] = gmax_flxia_flxpn      # legacy -> FlxIa_FlxPn
    return p

def startangle(traj):
    t = traj["time"]
    return float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])

print("Test: bras étendu + g=0 + SET -20 partout + voie FlxIa réduite")
print("(bras étendu doit rester à 0° si aucune force ne l'écarte)\n")
for g in (11.25, 5.0, 1.0, 0.1, 0.0):
    p = silence(entry['params'], g)
    b = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
    b.set_params(p)
    traj = b.run()
    t = traj['time']
    i4 = int(4.0 / (t[1]-t[0]))
    print(f"g(FlxIa→FlxAlpha/FlxPn)={g:6.2f}: angle t=1s={traj['angle_deg'][int(1/(t[1]-t[0]))]:7.2f}° "
          f"t=4s={traj['angle_deg'][i4]:7.2f}° "
          f"T_Flx t=2s={traj['muscles']['FlxMuscle'][int(2/(t[1]-t[0]))]:.2f} N")
