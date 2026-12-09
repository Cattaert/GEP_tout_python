#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""debug_jit4.py — Boucle objet manuelle 2 pas vs réplication arrays.
Compare l'état complet après chaque pas pour trouver la première divergence."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

# --- backend complet pour référence (traj) ---
b = gpb.PyBackend(MODEL)
b.set_params(params)
traj_ref = b.run(collect_all_neurons=True)

# --- boucle objet manuelle (mimique exacte du backend, 2 pas) ---
b2 = gpb.PyBackend(MODEL)
b2.set_params(params)
if b2._model is None:
    b2._model = b2._build_model()
model, dic = b2._model, b2.dic_model
neurons, afferents = model["neuron"], model["afferent"]
synapses, spindles = model["synapse"], model["spindle"]
muscles, mech, gtos = model["muscle"], model["mech"], model["gto"]
dc = dic.get("descending_commands", {})
dt = dic["globals_parameters"]["dt"]
t_go = dic["globals_parameters"].get("I_go_t", 5.0)

for step in range(2):
    t = step * dt
    for key in ("Flx", "Ext"):
        afferents[key + "Ia"].Vm = 45.0*spindles[key+"Spindle"].Ia - 65.0
        afferents[key + "Ib"].Vm = max(-70.0, min(-70.0 + gtos[key].Ib/5.0, 30.0))
    for mn_name in (n for n in neurons if "Gamma" in n):
        stim = dc["neuron"][mn_name]
        I_go = stim.get("I_go", 0.0) if t >= t_go else 0.0
        neurons[mn_name].update(0.0, stim["I_set"], I_go, dt)
    # fréquences gamma (sigmoïde, comme le backend)
    gamma_freqs = {}
    for mn_name in (n for n in neurons if "Gamma" in n):
        pre = mn_name[:3]
        kind = "GammaDyn" if "Dyn" in mn_name else "GammaStat"
        stim_g = dc["neuron"][mn_name]
        I_set_g = stim_g["I_set"]
        I_go_g = stim_g.get("I_go", 0.0) if t >= t_go else 0.0
        I_tot = max(0.0, I_set_g + I_go_g)
        n_exp = b2._gamma_n
        gamma_freqs[pre + kind] = (b2._gamma_freq_sat * I_tot ** n_exp /
                                   (I_tot ** n_exp + b2._gamma_I50 ** n_exp))
    for sp_name, sp in spindles.items():
        key = sp_name[:3]
        intra = model["intrafusal"][sp_name]
        intra["Bag1"].gamma_freq = gamma_freqs[key + "GammaDyn"]
        intra["Bag2"].gamma_freq = gamma_freqs[key + "GammaStat"]
        intra["Chain"].gamma_freq = gamma_freqs[key + "GammaStat"]
        sp.update(L=mech.L[key], dt=dt, dL=mech.dL[key], d2L=mech.d2L[key])
    for neuron_name, neur in neurons.items():
        I_inj = sum(synapses[s].Isyn for s in dic["neuron"][neuron_name]["input_synapse"]
                    if s in synapses)
        stim = dc["neuron"][neuron_name]
        I_go = stim.get("I_go", 0.0) if t >= t_go else 0.0
        neur.update(I_inj, stim["I_set"], I_go, dt)
    for syn_name, syn in synapses.items():
        info = dic["synapse"][syn_name]
        pre = neurons.get(info["neuron_pre"]) or afferents.get(info["neuron_pre"]) \
            or spindles.get(info["neuron_pre"])
        if pre is not None:
            syn.update_g(pre.Vm)
        post = neurons.get(info["neuron_post"]) or afferents.get(info["neuron_post"])
        syn.update_Isyn(syn.g, post.Vm)
    for muscle_name, mus in muscles.items():
        key = muscle_name[:3]
        mus.update(V=neurons[dic["muscle"][muscle_name]["neuron_pre"]].Vm,
                   dt=dt, L=mech.L[key], dL=mech.dL[key])
    for key, gto in gtos.items():
        gto.update(muscles[key + "Muscle"].T)
    mech.update(F_biceps=muscles["FlxMuscle"].T, F_triceps=muscles["ExtMuscle"].T)
    print(f"[objets] pas {step}: Ia_Flx={spindles['FlxSpindle'].Ia!r} "
          f"Vm_Ia={afferents['FlxIa'].Vm!r}")
    print(f"   bag1.T={spindles['FlxSpindle'].dyn_fiber.T!r} "
          f"bag1.dT={spindles['FlxSpindle'].dyn_fiber.dT!r} "
          f"bag1.f_gamma={spindles['FlxSpindle'].dyn_fiber.f_gamma!r} "
          f"bag1.gamma_freq={spindles['FlxSpindle'].dyn_fiber.gamma_freq!r}")
    print(f"   mech: v={mech.v!r} a={mech.a!r} dL_Flx={mech.dL['Flx']!r} "
          f"d2L_Flx={mech.d2L['Flx']!r} L_Flx={mech.L['Flx']!r}")
    print(f"   T_Flx={muscles['FlxMuscle'].T!r} A_Flx={muscles['FlxMuscle'].A!r} "
          f"Vm_PotFlx={neurons['FlxPotMuscle'].Vm!r}")

# --- état de la réplication arrays (debug_jit3 copié: 2 pas) ---
print("\n=== réplication arrays ===")
st = jb.extract(gpb.PyBackend(MODEL), params=params)
exec(open('/tmp/repl_arrays.py').read()) if os.path.exists('/tmp/repl_arrays.py') else None
