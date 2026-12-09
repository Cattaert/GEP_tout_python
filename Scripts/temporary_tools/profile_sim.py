#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""profile_sim.py — Profilage d'une simulation complète (dt=10µs, 10s)
pour identifier les composantes dominantes en temps."""
import sys, os, json, cProfile, pstats, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'

import gep_backend as gpb

d = json.load(open(CARTE))
params = d['all_runs'][0]['params']  # la meilleure graine

b = gpb.PyBackend(MODEL)
b.set_params(params)

prof = cProfile.Profile()
prof.enable()
traj = b.run()
prof.disable()

s = io.StringIO()
ps = pstats.Stats(prof, stream=s).sort_stats('cumulative')
ps.print_stats(28)
print(s.getvalue())

s2 = io.StringIO()
ps2 = pstats.Stats(prof, stream=s2).sort_stats('tottime')
ps2.print_stats(22)
print(s2.getvalue())
