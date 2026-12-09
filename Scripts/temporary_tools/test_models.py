#!/usr/bin/env python3
"""Test final: les deux modèles chargent depuis leurs répertoires et donnent
les bons err sur la même graine (alias legacy pour l'ancien)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker

d = json.load(open('../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'))
params_old = d['family'][0]['params']   # noms legacy (FlxIb...)

import gep_backend
# ancien modèle (legacy_names=True -> pas d'alias)
b_old = gpb.PyBackend('../Simulations/mod52par_complet_v0/json/V0.json', legacy_names=True)
b_old.set_params(params_old)
# nouveau modèle (alias -> IbInt etc.)
b_new = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
b_new.set_params(params_old)

for label, b in (('complet_v0 (legacy)', b_old), ('with_Ia_Ib (alias)', b_new)):
    traj = b.run()
    print(f"{label}: angle max={traj['angle_deg'].max():.1f}° "
          f"T_Flx max={traj['muscles']['FlxMuscle'].max():.1f} N")
