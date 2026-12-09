#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare le GEPChart62.csv JIT au même run sur backend de référence."""
import sys, os, json
sys.path.insert(0, '/home/hermes/projects/GEP/Architecture_GEP_python/Scripts')
os.chdir('/home/hermes/projects/GEP/Architecture_GEP_python/Scripts')
import numpy as np
import pandas as pd

df_jit = pd.read_csv('/tmp/test_rb_jit/GEPChart62.csv', sep='\t')
d = json.load(open('../Simulations/mod52IaIbNew/GEP/seeds_0/seeds_0_err1.json'))
params = next(f for f in d['all_runs'] if f['sim_nb'] == 62)['params']

import gep_backend as gpb
b = gpb.PyBackend('../Simulations/mod52IaIbNew/json/V0.json')
b.set_params(params)
traj = b.run(collect_all_neurons=True)
t_ref = traj['time']
gr = np.arange(0, 10, 0.01)
angle_ref = np.interp(gr, t_ref, traj['angle_deg'])

col_angle = [c for c in df_jit.columns if 'angle' in c.lower()][0]
angle_jit = np.interp(gr, df_jit['time'], df_jit[col_angle])
ecart = np.abs(angle_ref - angle_jit).max()
print(f"écart max angle (JIT csv vs backend référence): {ecart:.6f}°")
print("VERDICT:", "IDENTIQUES ✓" if ecart < 1e-3 else "** DIFFÉRENTS **")
