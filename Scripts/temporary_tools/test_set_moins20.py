#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_set_moins20.py — Test direct de la question de Daniel (23 oct):
"même avec les deux alpha MN hyperpolarisés (SET -20) et les deux PN
hyperpolarisés (SET -20), y aurait-il des tensions résiduelles ?"

Protocole: paquet 2 + FlxAlpha.I_set=-20, ExtAlpha.I_set=-20,
FlxPn.I_set=-20, ExtPn.I_set=-20 (et on force aussi les GO à 0 pour un
test pur du silence préparatoire). On mesure:
  - Vm des MN et PotMuscles à t=4 s (préparatoire)
  - tensions musculaires résiduelles
  - Ib des GTO (qui signale la tension)
  - startangle et comportement complet
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
from explore_valides import diagnose, resume_diag, simulate

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'

d = json.load(open(RESULT))
fam = d["family"]
entry = fam[305]
print(f"graine de départ: run 305 err={entry['err']:.3f}")

PAQUET2 = {
    "FlxGammaStat.I_set": +2.0, "FlxPn.I_set": -2.0,
    "FlxPn_St2.CurrentOn": +2.0, "FlxIa_FlxAlpha.g_max": -2.0,
    "FlxAlpha.I_set": -2.0,
}

# configuration "silence préparatoire": paquet 2 + tout à -20, GO à 0
p = copy.deepcopy(entry["params"])
for k, v in PAQUET2.items():
    p[k] = p.get(k, 0.0) + v
for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn"):
    p[f"{n}.I_set"] = -20.0
    p[f"{n}_St2.CurrentOn"] = 0.0

print("\n=== config testée (tous SET=-20, GO=0) ===")
for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn"):
    print(f"  {n}: I_set={p[f'{n}.I_set']:.1f} GO={p[f'{n}_St2.CurrentOn']:.1f}")
print(f"  (gammas inchangés du paquet 2: FlxGammaStat="
      f"{p['FlxGammaStat.I_set']:.1f}, ExtGammaDyn="
      f"{p['ExtGammaDyn.I_set']:.1f})")

traj = simulate(p)
t, va = traj["time"], traj["vm_all"]

def at(n, ts=4.0):
    return float(va[n][(t >= ts-0.05) & (t < ts+0.05)].mean())

def T(n, ts=4.0):
    return float(traj["muscles"][n][(t >= ts-0.05) & (t < ts+0.05)].mean())

print("\n=== à t=4 s (fin préparatoire) ===")
for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn",
          "FlxPotMuscle", "ExtPotMuscle"):
    print(f"  {n:14s}: {at(n):8.2f} mV")
print(f"  T_Flx = {T('FlxMuscle'):.3f} N | T_Ext = {T('ExtMuscle'):.3f} N")
print(f"  Ib GTO Flx = {float(traj['ib']['Flx'][(t>=3.95)&(t<4.05)].mean()):.1f} pps"
      f" | Ib GTO Ext = {float(traj['ib']['Ext'][(t>=3.95)&(t<4.05)].mean()):.1f} pps")
sa = float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])
print(f"  startangle = {sa:.2f}°")

print("\n=== évaluation complète du comportement ===")
r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
print(f"err={r['err']:.4f} varmse={r.get('varmse'):.4f} "
      f"coactP={r['coactP']:.3f} ampl={r['bhv']['amplitude']:.1f}° "
      f"speed={r['bhv']['max_speed']:.0f}°/s startangle="
      f"{float(traj['angle_deg'][(t>=4.95)&(t<5.0)][0]):.2f}°")

print("\n=== même config mais GO normaux (graine) — test du rôle du GO ===")
p2 = copy.deepcopy(entry["params"])
for k, v in PAQUET2.items():
    p2[k] = p2.get(k, 0.0) + v
for n in ("FlxAlpha", "ExtAlpha", "FlxPn", "ExtPn"):
    p2[f"{n}.I_set"] = -20.0     # SET -20 mais GO de la graine conservés
r2 = evaluate_worker((p2, 5.0, 10.0, 100.0, 60.0))
traj2 = simulate(p2)
sa2 = float(traj2["angle_deg"][(t>=4.95)&(t<5.0)][0])
print(f"err={r2['err']:.4f} varmse={r2.get('varmse'):.4f} "
      f"ampl={r2['bhv']['amplitude']:.1f}° startangle={sa2:.2f}° "
      f"speed={r2['bhv']['max_speed']:.0f}°/s")
