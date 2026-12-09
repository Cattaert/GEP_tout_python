#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_coupe_ib.py — Coupure des afférences Ib (Daniel, 28 oct) pour tester
si la boucle GTO est responsable de l'oscillation à 4-5 Hz.

Principe: g_max des synapses FlxIb→* et ExtIb→* mis à 0
 (FlxIb_FlxIbInt, FlxIb_FlxPn, ExtIb_ExtIbInt, ExtIb_ExtPn, ExtIb_ExtAlpha,
  ExtIb_FlxAlpha + ExtIbInt_* si présente). Les GTO continuent de décharger
 (les organes ne changent pas) mais leurs afférents ne transmettent plus.

Mesures: FFT tremblement (T_Ext, T_Flx, Vm MN), comportement (err, ampl).
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
import numpy as np

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/essai_coupe_ib.json'

d = json.load(open(SEEDS))
p0 = d['seeds'][0]


def fft_tremblement(x, t, t0=7.0, t1=10.0, fmin=2.0):
    dt = t[1] - t[0]
    m = (t >= t0) & (t < t1)
    x = np.asarray(x)[m].astype(float)
    w = int(0.3 / dt)
    kernel = np.ones(w) / w
    slow = np.convolve(x, kernel, mode='same')
    x_hp = x - slow
    x_hp = x_hp - np.mean(x_hp)
    win = np.hanning(len(x_hp))
    xf = np.fft.rfft(x_hp * win)
    freqs = np.fft.rfftfreq(len(x_hp), dt)
    amp = np.abs(xf)
    mask = freqs >= fmin
    i = int(np.argmax(amp * mask))
    return float(freqs[i]), float(amp[i] * mask[i])


def startangle(traj):
    t = traj["time"]
    return float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])


IB_SYNS = ['FlxIb_FlxIbInt.g_max', 'FlxIb_FlxPn.g_max',
           'ExtIb_ExtIbInt.g_max', 'ExtIb_ExtPn.g_max',
           'ExtIb_ExtAlpha.g_max', 'ExtIb_FlxAlpha.g_max',
           'FlxIbInt_FlxAlpha.g_max', 'FlxIbInt_ExtAlpha.g_max',
           'FlxIbInt_ExtIbInt.g_max', 'ExtIbInt_FlxIbInt.g_max']


def coupe_ib(params):
    p = copy.deepcopy(params)
    for k in IB_SYNS:
        if k in p:
            p[k] = 0.0
    return p


def main():
    print("référence (graine 904, err 0.2171): tremblement T_Ext ~505 à 4 Hz\n")

    # --- référence ---
    r0 = evaluate_worker((p0, 5.0, 10.0, 100.0, 60.0))
    b = gpb.PyBackend(MODEL)
    b.set_params(p0)
    tr0 = b.run()
    t = tr0['time']
    f0, a0 = fft_tremblement(tr0['muscles']['ExtMuscle'], t)
    f0f, a0f = fft_tremblement(tr0['muscles']['FlxMuscle'], t)
    sa0 = startangle(tr0)
    print(f"RÉFÉRENCE       : err={r0['err']:.4f} ampl={r0['bhv']['amplitude']:.1f}° "
          f"start={sa0:.1f}° | tremblement T_Ext {f0:.1f} Hz amp={a0:.0f} "
          f"T_Flx amp={a0f:.0f}")

    # --- Ib coupées ---
    p1 = coupe_ib(p0)
    r1 = evaluate_worker((p1, 5.0, 10.0, 100.0, 60.0))
    b = gpb.PyBackend(MODEL)
    b.set_params(p1)
    tr1 = b.run()
    f1, a1 = fft_tremblement(tr1['muscles']['ExtMuscle'], tr1['time'])
    f1f, a1f = fft_tremblement(tr1['muscles']['FlxMuscle'], tr1['time'])
    sa1 = startangle(tr1)
    print(f"IB COUPÉES      : err={r1['err']:.4f} ampl={r1['bhv']['amplitude']:.1f}° "
          f"start={sa1:.1f}° | tremblement T_Ext {f1:.1f} Hz amp={a1:.1f} "
          f"T_Flx amp={a1f:.1f}")

    # --- référence sans Ib mais aussi coupure croisée Ia (test boucle Ia) ---
    p2 = coupe_ib(p0)
    p2['FlxIa_FlxPn.g_max'] = 0.0
    p2['FlxIa_FlxAlpha.g_max'] = 0.0
    p2['ExtIa_ExtAlpha.g_max'] = 0.0
    p2['ExtIa_ExtPn.g_max'] = 0.0
    p2['FlxIa_FlxIaInt.g_max'] = 0.0
    p2['ExtIa_ExtIaInt.g_max'] = 0.0
    r2 = evaluate_worker((p2, 5.0, 10.0, 100.0, 60.0))
    b = gpb.PyBackend(MODEL)
    b.set_params(p2)
    tr2 = b.run()
    f2, a2 = fft_tremblement(tr2['muscles']['ExtMuscle'], tr2['time'])
    sa2 = startangle(tr2)
    print(f"IB + IA COUPÉES : err={r2['err']:.4f} ampl={r2['bhv']['amplitude']:.1f}° "
          f"start={sa2:.1f}° | tremblement T_Ext {f2:.1f} Hz amp={a2:.1f}")

    print("\n--- INTERPRÉTATION ---")
    if a1 < a0 * 0.3:
        print("  l'oscillation disparaît SANS les Ib -> la boucle GTO (Ib) est")
        print("  la source du tremblement à 4-5 Hz")
    elif a2 < a0 * 0.3:
        print("  l'oscillation disparaît seulement SANS Ib ET Ia -> les deux")
        print("  boucles afférentes contribuent")
    else:
        print("  l'oscillation PERSISTE sans afférences -> la source est")
        print("  ailleurs (boucle interne au réseau, ex: réciproque IaInt,")
        print("  Renshaw, ou dynamique muscle/réflexe de longueur)")

    json.dump({"ref": {"err": r0['err'], "f": f0, "amp": a0, "start": sa0},
               "sans_ib": {"err": r1['err'], "f": f1, "amp": a1, "start": sa1},
               "sans_ib_ia": {"err": r2['err'], "f": f2, "amp": a2,
                              "start": sa2},
               "params_sans_ib": p1},
              open(OUT, 'w'), indent=1)
    print("sauvegardé:", OUT)


if __name__ == "__main__":
    main()
