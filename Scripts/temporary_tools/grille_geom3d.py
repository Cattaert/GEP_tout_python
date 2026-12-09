"""Recherche du bassin valide sur la geometrie 3D exacte: grille grossiere
sur la STRUCTURE des drives (st2, FlxIb, ExtPn.I_set) + les gammas.
Objectif: trouver UNE config ok=True avec 50-110 deg -> puis le rGEP etendra.
Run en LOCAL (la VM dort).
"""
import sys, json, copy, itertools
sys.path.insert(0, "/home/hermes/projects/GEP/Architecture_GEP_python/Scripts")
import numpy as np
import explore_x0 as ex
import gep_metrics as gm

MODEL = ("/home/hermes/projects/GEP/Architecture_GEP_python/Simulations/"
         "mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab/json/V0.json")
X0 = ("/home/hermes/projects/GEP/Architecture_GEP_python/Simulations/"
      "mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65/GEP/x0_18h48.json")
x0_base = json.load(open(X0))
FLXIB = [k for k in x0_base if k.startswith("FlxIb") and k.endswith("Pn.g_max")][0]

results = []
def run(mods):
    x0 = copy.deepcopy(x0_base)
    x0.update(mods)
    traj, backend = ex.simuler(x0, MODEL, jit=True)
    optSet = dict(gm.GEP_PARAMS)
    optSet["xCoactPenality1"] = optSet["xCoactPenality2"] = 100.0
    res = gm.getbehavElts(traj, optSet)
    t = np.asarray(traj["time"])
    ang = np.degrees(np.asarray(traj["angle"]))
    T1 = np.asarray(traj["muscles"]["FlxMuscle"])
    T2 = np.asarray(traj["muscles"]["ExtMuscle"])
    i_go = int(np.searchsorted(t, 5.0))
    ampl = res['endangle'] - res['startangle']
    r = dict(mods=mods, ok=res['ok'], err=res['err'], ampl=ampl,
             vmax=res['max_speed'], T_f=T1[i_go:].max(), T_e=T2[i_go:].max())
    results.append(r)
    print(f"st2={x0['FlxPn_St2.CurrentOn']:4.1f} FlxIb={x0[FLXIB]:.3f} "
          f"Iset={x0['ExtPn.I_set']:5.1f} | ok={res['ok']} err={res['err']:9.3f} "
          f"ampl={ampl:6.1f} vmax={res['max_speed']:4.0f} "
          f"T_f={T1[i_go:].max():5.1f} T_e={T2[i_go:].max():5.1f}", flush=True)
    return r

grille = list(itertools.product(
    (1.5, 2.0, 2.5, 3.0, 3.99),          # st2 (GO)
    (0.005, 0.01, 0.02, 0.05),           # FlxIb (boot demarrage)
    (-7.0, -4.0, -2.0, -1.0, -0.5, 0.0), # I_set (frein)
))
for st2, flxib, iset in grille:
    run({"FlxPn_St2.CurrentOn": st2, FLXIB: flxib, "ExtPn.I_set": iset})

valides = [r for r in results if r["ok"] and 40 <= r["ampl"] <= 115]
print(f"\n=== {len(valides)} configs valides (40-115 deg) sur {len(results)} ===")
for r in sorted(valides, key=lambda x: x["err"])[:10]:
    print(r)
