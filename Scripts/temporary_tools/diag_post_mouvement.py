#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diag_post_mouvement.py — Pourquoi ExtAlpha reste-t-il activé en
post-mouvement ? Et quel est le rôle des afférents FlxIb pendant la
flexion (voie FlxIb→FlxPn→FlxAlpha) ? (demande Daniel, 25 oct)

Méthode: rejouer le run 305 (graine) et calculer pour chaque période
(SET [1,5], flexion [5,6.5], post [6.5,10]):
 - Vm de tous les neurones de la chaîne extenseure (ExtIa, ExtIb, ExtGolgi,
   ExtIbInt, ExtPn, ExtPNPre, ExtAlpha, ExtRenshaw, ExtIaInt)
 - Ib des GTO, tensions musculaires
 - les synapses qui alimentent ExtAlpha (avec g_max de la graine) et leur
   présynaptique moyen sur la fenêtre post -> identifier QUI le maintient.
Et pour FlxIb: Vm pendant la flexion vs SET, et g_max de FlxIb→FlxPn/FlxIbInt.
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'

FENETRES = {"SET (1-5s)": (1.0, 5.0),
            "flexion (5-6.5s)": (5.0, 6.5),
            "post (6.5-10s)": (6.5, 10.0)}


def seg(x, t, t0, t1):
    return x[(t >= t0) & (t < t1)]


def main():
    d = json.load(open(RESULT))
    entry = d['family'][305]
    b = gpb.PyBackend('../Simulations/mod52par_with_Ia_Ib/json/V0.json')
    b.set_params(entry['params'])
    traj = b.run(collect_all_neurons=True)
    t, va = traj['time'], traj['vm_all']

    print("=" * 74)
    print("1) CHAÎNE EXTENSEURE: Vm moyens par période (mV)")
    print("=" * 74)
    chain = ['ExtIa', 'ExtIb', 'ExtGolgi', 'ExtIbInt', 'ExtPn', 'ExtPNPre',
             'ExtAlpha', 'ExtRenshaw', 'ExtIaInt', 'ExtPotMuscle']
    print(f"{'neurone':12s}" + "".join(f"{k:>20s}" for k in FENETRES))
    for n in chain:
        row = f"{n:12s}"
        for k, (t0, t1) in FENETRES.items():
            row += f"{float(np.mean(seg(va[n], t, t0, t1))):>20.2f}"
        print(row)
    print(f"\n{'angle°':12s}" + "".join(
        f"{float(np.mean(seg(traj['angle_deg'], t, t0, t1))):>20.2f}"
        for k, (t0, t1) in FENETRES.items()))
    print(f"{'T_Ext N':12s}" + "".join(
        f"{float(np.mean(seg(traj['muscles']['ExtMuscle'], t, t0, t1))):>20.2f}"
        for k, (t0, t1) in FENETRES.items()))
    print(f"{'T_Flx N':12s}" + "".join(
        f"{float(np.mean(seg(traj['muscles']['FlxMuscle'], t, t0, t1))):>20.2f}"
        for k, (t0, t1) in FENETRES.items()))
    print(f"{'Ib GTO Ext':12s}" + "".join(
        f"{float(np.mean(seg(traj['ib']['Ext'], t, t0, t1))):>20.1f}"
        for k, (t0, t1) in FENETRES.items()))

    print()
    print("=" * 74)
    print("2) QUI ALIMENTE ExtAlpha en POST-MOUVEMENT ? (Vm pre x g_max, Veq)")
    print("=" * 74)
    d0 = json.load(open('../Simulations/mod52par_with_Ia_Ib/json/V0.json'))
    for name, s in d0['synapse'].items():
        if s['neuron_post'] != 'ExtAlpha':
            continue
        pre = s['neuron_pre']
        gmax = entry['params'].get(f"{name}.g_max",
                                   s['params']['g_max'])
        veq = s['params']['Veq']
        vthr = s['params']['V_thr']
        if pre in va:
            v_pre = float(np.mean(seg(va[pre], t, 6.5, 10.0)))
            act = "conduit" if v_pre > vthr else "fermé "
        else:
            v_pre = float('nan')
            act = "organe "
        print(f"  {name:26s} pre={pre:10s} Vm_pre={v_pre:8.2f} "
              f"V_thr={vthr:6.1f} Veq={veq:6.1f} g_max={gmax:6.2f} [{act}]")

    print()
    print("=" * 74)
    print("3) VOIE FlxIb → FlxPn → FlxAlpha (boost de flexion ?)")
    print("=" * 74)
    for n in ('FlxIb', 'FlxPn', 'FlxPNPre', 'FlxAlpha'):
        row = f"{n:12s}"
        for k, (t0, t1) in FENETRES.items():
            row += f"{float(np.mean(seg(va[n], t, t0, t1))):>20.2f}"
        print(row)
    print(f"{'Ib GTO Flx':12s}" + "".join(
        f"{float(np.mean(seg(traj['ib']['Flx'], t, t0, t1))):>20.1f}"
        for k, (t0, t1) in FENETRES.items()))
    print("\ng_max des synapses de la voie (graine):")
    for name in ('FlxIb_FlxPn', 'FlxIb_FlxIbInt', 'FlxGolgi_FlxPn'):
        gmax = entry['params'].get(f"{name}.g_max",
                                   d0['synapse'][name]['params']['g_max'])
        print(f"  {name}: {gmax:.3f}")
    # V_thr des synapses: FlxIb_Vm au repos = -70 + Ib/5
    print("\n(seuil synapses -65: FlxIb conduit si Ib > 25 pps)")


if __name__ == "__main__":
    main()
