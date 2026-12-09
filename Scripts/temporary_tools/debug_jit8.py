#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit8.py — Constantes de ExtRenshaw_FlxRenshaw: objet vs arrays."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']
b = gpb.PyBackend(MODEL)
b.set_params(params)
if b._model is None:
    b._model = b._build_model()
st = jb.extract(gpb.PyBackend(MODEL), params=params)

s_names = list(b._model['synapse'].keys())
syn = b._model['synapse']['ExtRenshaw_FlxRenshaw']
si = s_names.index('ExtRenshaw_FlxRenshaw')
print(f"index si={si}")
print(f"objet:  Veq={syn.Veq} g_max={syn.g_max} V_thr={syn.V_thr} V_sat={syn.V_sat}")
print(f"arrays: Veq={st['s_Veq'][si]} g_max={st['s_gmax'][si]} "
      f"V_thr={st['s_thr'][si]} V_sat={st['s_sat'][si]}")
pre = b.dic_model['synapse']['ExtRenshaw_FlxRenshaw']['neuron_pre']
post = b.dic_model['synapse']['ExtRenshaw_FlxRenshaw']['neuron_post']
print(f"pre attendu={pre} -> arrays={st['n_names'][st['s_pre'][si]]}")
print(f"post attendu={post} -> arrays={st['n_names'][st['s_post'][si]]}")
ni = st['n_names'].index('FlxRenshaw')
ins = [s_names[st['inputs'][ni, j]] for j in range(st['n_in'][ni])]
print(f"inputs FlxRenshaw: {ins}")
print(f"nb synapses: {len(s_names)}")
