#!/usr/bin/env python3
"""ANALYSE DE SENSIBILITÉ FINE des 52 paramètres — la demande de Daniel (28 nov).

Pour chaque paramètre de la graine base16DC :
  1. la référence : la simulation de la graine pure (une fois)
  2. les deltas croissants : ±1e-4, ±1e-3, ±1e-2, ±1e-1, ±1 (valeur réelle)
     — on s'arrête au premier delta dont la DISTANCE comportementale dépasse
     le seuil « change presque rien » (les 2 deltas testés à chaque étage)
  3. la distance = la norme du vecteur (dampl, dvmax, ddurée) / la référence
  4. novalid : le comportement devient invalide (ok=False ou err>1)
     -> la distance = novalid, le critère complémentaire = varmse
  5. la sortie : la SENSIBILITÉ = le plus petit delta qui change le comportement
     (l'inverse de la précision requise) + le csv complet
"""
import sys, json
sys.path.insert(0, "/home/hermes/projects/GEP/Architecture_GEP_python/Scripts")
import numpy as np
import time
import gep_metrics as gm
import gep_backend as gpb
import jit_backend as jb

SIM = "/home/hermes/projects/GEP/Architecture_GEP_python/Simulations"
M = f"{SIM}/mod52_Ia_G5_pm5_Tau83_PoulieHybride/json/V0.json"

def simule_fv(params, friction_vortex):
    """La sim JIT avec l'injection friction_vortex dans les globals."""
    b = gpb.PyBackend(M)
    b.set_params(dict(params))
    if friction_vortex is not None:
        b.dic_model.setdefault("globals_parameters", {})["friction_vortex"] = friction_vortex
    st = jb.extract(b, params=None)
    return jb.run_jit(st, collect_every=10)

graine = json.load(open(SIM + '/mod52_Ia_G5_pm5_Tau83_PoulieHybride/GEP/graines_10_mecanismes/x0_poulhyb_base16DC.json'))

# les 52 paramètres ajustables = ceux du result.json du rGEP (le V0 60 params:
# les PotMuscles exclus)
d_ref = json.load(open('/tmp/aff/rgep_spanadaptatif.json'))
names = sorted(d_ref['all_runs'][0]['params'].keys())
print(f"{len(names)} paramètres à tester", flush=True)

opt = dict(gm.GEP_PARAMS); opt["xCoactPenality1"] = opt["xCoactPenality2"] = 100.0

# 1. la référence
t0 = time.time()
traj = simule_fv(graine, True)
ref = gm.getbehavElts(traj, dict(opt))
R = dict(ampl=ref['endangle']-ref['startangle'], vmax=ref['max_speed'], dur=ref['duration'])
print(f"RÉFÉRENCE: ampl={R['ampl']:.2f} vmax={R['vmax']:.1f} dur={R['dur']:.3f} "
      f"err={ref['err']:.4f} varmse={ref['varmse']:.4f} ok={ref['ok']} ({time.time()-t0:.1f}s)", flush=True)

def dist(res):
    """la distance comportementale normalisée (None si novalid)."""
    if (not res['ok']) or res['err'] > 1.0:
        return None
    a = res['endangle']-res['startangle']; v = res['max_speed']; d = res['duration']
    # la normalisation par les échelles du comportement de référence
    da = abs(a - R['ampl']) / max(abs(R['ampl']), 1e-9)
    dv = abs(v - R['vmax']) / max(abs(R['vmax']), 1e-9)
    dd = abs(d - R['dur']) / max(abs(R['dur']), 1e-9)
    return (da*da + dv*dv + dd*dd) ** 0.5

# 2. le balayage des deltas
DELTAS = [1e-4, 1e-3, 1e-2, 1e-1, 1.0]
rows = []
t0 = time.time()
for ip, name in enumerate(names):
    base = graine.get(name)
    if base is None:
        print(f"  !! {name} absent de la graine — sauté", flush=True)
        continue
    found = None
    line = []
    for dl in DELTAS:
        for sgn in (+1, -1):
            x0 = dict(graine); x0[name] = base + sgn*dl
            traj = simule_fv(x0, True)
            res = gm.getbehavElts(traj, dict(opt))
            dv = res['varmse']
            dd = dist(res)
            if dd is None:
                line.append(f"{sgn*dl:+.0e}:novalid(varmse={dv:.1f})")
                if found is None:
                    found = ('novalid', abs(dl), dv)
            elif dd > 0.01:   # le seuil « change le comportement » : 1% de distance relative
                line.append(f"{sgn*dl:+.0e}:d={dd:.3f}")
                if found is None:
                    found = (dd, abs(dl), dv)
            else:
                line.append(f"{sgn*dl:+.0e}:d={dd:.4f}")
        if found is not None:
            break
    if found is None:
        found = ('insensible', 1.0, None)   # le plus grand delta ne change rien
    typ, dmin, vmnv = found
    rows.append(dict(param=name, base=base, type=typ,
                     delta_min=dmin, varmse_novalid=vmnv,
                     detail="; ".join(line)))
    print(f"[{ip+1}/{len(names)}] {name:36s} base={base:9.4f} -> {str(typ):11s} "
          f"delta_min={dmin:.0e} | {'; '.join(line)}", flush=True)

print(f"\nTERMINÉ en {(time.time()-t0)/60:.1f} min — {len(rows)} paramètres", flush=True)

# 3. le tri par sensibilité (le delta_min croissant = le plus sensible d'abord)
rows.sort(key=lambda r: (r['delta_min'], r['type'] != 'novalid'))
print("\n=== LE CLASSEMENT DE SENSIBILITÉ (le plus sensible d'abord) ===")
print(f"{'param':36s} {'base':>10s} {'delta_min':>10s} {'type':>11s}")
for r in rows:
    print(f"{r['param']:36s} {r['base']:10.4f} {r['delta_min']:10.0e} {str(r['type']):>11s}")

# 4. les sorties
import csv
out_json = '/tmp/aff/sensibilite_52params_seeds03_fv.json'
json.dump(dict(reference=R, ref_err=ref['err'], ref_varmse=ref['varmse'], rows=rows),
          open(out_json, 'w'), indent=1)
out_csv = '/tmp/aff/sensibilite_52params_seeds03_fv.csv'
with open(out_csv, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['param', 'base', 'type', 'delta_min', 'varmse_novalid', 'detail'])
    w.writeheader(); w.writerows(rows)
print(f"\nsorties: {out_json} + {out_csv}", flush=True)
