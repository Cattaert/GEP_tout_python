#!/usr/bin/env python3
"""Trace l'ordre des opérations synapse afférente -> MN."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb

d = json.load(open('../Simulations/mod52par_complet_v0/GEP/GEP_seeds1_span5/rgep_multi20_result.json'))
params = d['family'][0]['params']

for src, legacy in (('json/V0.json.bak_afferents', True), ('json/V0.json', False)):
    b = gpb.PyBackend(src, legacy_names=legacy)
    b.set_params(params)
    model = b._build_model()
    # ancien: syn pre = FlxSpindle (dans spindles) ; nouveau: pre = FlxIa (afferent)
    if legacy:
        syn = model['synapse']['FlxSpindle_FlxAlpha']
        pre = model['spindle']['FlxSpindle']
    else:
        syn = model['synapse']['FlxIa_FlxAlpha']
        pre = model['afferent']['FlxIa']
    print(f"{src}: Vm pré initial={pre.Vm} V_thr={syn.V_thr} V_sat={syn.V_sat} g_max={syn.g_max}")
    # Vm que le spindle/attn aura au pic: ancien Ia max = -63.5 (déjà mesuré)
    for vm_test in (-70.0, -66.0, -63.5, -60.0):
        syn.update_g(vm_test := vm_test)
        print(f"  Vm_pre={vm_test} -> g={syn.g:.3f}")
