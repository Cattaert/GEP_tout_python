#!/usr/bin/env python3
"""Diagnostic comparatif ancien/nouveau modèle: spindle.Ia et mécanique."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb

d = json.load(open('../Simulations/mod52par_complet_v0/GEP/GEP_seeds1_span5/rgep_multi20_result.json'))
params_old = d['family'][0]['params']

for src, legacy in (('json/V0.json.bak_afferents', True), ('json/V0.json', False)):
    b = gpb.PyBackend(src, legacy_names=legacy)
    b.set_params(params_old)
    traj = b.run()
    ia = traj['ia']['FlxSpindle']
    m = traj['muscles']['FlxMuscle']
    print(f"{src}:")
    print(f"  spindle.Ia Flx: min={ia.min():.1f} max={ia.max():.1f} pps")
    print(f"  T_Flx max={m.max():.1f} N | angle max={traj['angle_deg'].max():.1f}°")
    # gamma freq: accessible? via intrafusal
    intra = b._model['intrafusal']['FlxSpindle']
    print(f"  gamma_freq Bag1={intra['Bag1'].gamma_freq:.1f} Bag2={intra['Bag2'].gamma_freq:.1f}")
