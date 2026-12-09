#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Enquête mécanisme d'arrêt (Daniel 4 nov): GO bas x g_max FlxIa->FlxPn élevé.
Résultat: toujours butée 130° — le FlxIa ne peut ni déclencher ni arrêter
(vm_Ia = -63/-64, 1-2 mV au-dessus du seuil -65: contribution ~3%)."""
import sys, os, json
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..')))
os.chdir(os.path.normpath(os.path.join(os.path.dirname(
    os.path.abspath(__file__)), '..')))
import numpy as np
import cmaes_python as cma
cma.MODEL_PATH = '../Simulations/mod52IaIbNew/json/V0.json'
x0 = json.load(open('../Simulations/mod52IaIbNew/GEP/x0_mecanismes_controle.json'))
for go in (12.0, 14.0, 16.0):
    for gm in (3.0, 5.0):
        x = dict(x0); x['FlxPn_St2.CurrentOn'] = go
        x['FlxIa_FlxPn.g_max'] = gm
        res = cma.evaluate_worker((x, 5.0, 10.0, 100.0, 60.0, True))
        bhv = res.get('bhv', {})
        print(f"GO={go:4.1f} g_max={gm:3.1f}: ampl={bhv.get('amplitude',0):6.1f} "
              f"speed={bhv.get('max_speed',0):6.1f} err={res.get('err',1e9):8.1f}")
