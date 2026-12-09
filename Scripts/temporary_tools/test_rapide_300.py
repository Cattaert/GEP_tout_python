#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_rapide_300.py — Analyse de la rampe rapide 100° à 300°/s (ref):
FFT du transitoire (t=[1,3]s) et du régime établi ([5,10]s) sur angle, Ia, Ib,
tensions. Question: les oscillations du transitoire rapide sont-elles le mode
servo (2.57 Hz observé), le mode mécanique (4.4 Hz théorique), ou autre chose?
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]

traj = rg.sim_servo(copy.deepcopy(p0), MODEL, 100.0, 300.0, t_start=1.0)
t = traj['time']
tn = np.arange(0.0, 10.0, 1.0/1000.0)   # grille 1 kHz

def resample(x):
    return np.interp(tn, t, x)

def dominante(x, label, a, bfin, fmin=0.5, fmax=30.0):
    masq = (tn >= a) & (tn <= bfin)
    x = x[masq] - x[masq].mean()
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1.0/1000.0)
    mf = (fr >= fmin) & (fr <= fmax)
    i = np.argmax(sp[mf])
    print(f"  {label:28s} [{a}-{bfin}s]: {fr[mf][i]:5.2f} Hz "
          f"(crête-à-crête {x.max()-x.min():.4g})")

sig = [("angle - cible (erreur servo)", traj['angle'] - traj['angle_cible']),
       ("Ia FlxSpindle", traj['ia']['FlxSpindle']),
       ("Ia ExtSpindle", traj['ia']['ExtSpindle']),
       ("Ib GTO Flx", traj['ib']['Flx']),
       ("T fléchisseur", traj['muscles']['FlxMuscle']),
       ("T extenseur", traj['muscles']['ExtMuscle'])]

print("=== RAMPE RAPIDE 100° à 300°/s (ref, muscles passifs) ===")
for label, x in sig:
    xr = resample(x)
    dominante(xr, label, 1.2, 3.0)    # transitoire
print("--- régime établi (témoin) ---")
for label, x in sig:
    xr = resample(x)
    dominante(xr, label, 5.0, 10.0)

# valeurs clés du transitoire
masq_t = (t >= 1.0) & (t <= 3.0)
print("\n--- valeurs du transitoire (t=[1,3]s) ---")
print(f"  écart angle max: {np.abs(traj['angle'][masq_t]-traj['angle_cible'][masq_t]).max():.3f}°")
print(f"  T fléchisseur: min={traj['muscles']['FlxMuscle'][masq_t].min():.2f} "
      f"max={traj['muscles']['FlxMuscle'][masq_t].max():.2f} N")
print(f"  T extenseur:   min={traj['muscles']['ExtMuscle'][masq_t].min():.2f} "
      f"max={traj['muscles']['ExtMuscle'][masq_t].max():.2f} N")
print(f"  Ib Flx: max={traj['ib']['Flx'][masq_t].max():.1f} pps | "
      f"Ib Ext: max={traj['ib']['Ext'][masq_t].max():.1f} pps")
print(f"  Ia Flx: min={traj['ia']['FlxSpindle'][masq_t].min():.4f} "
      f"max={traj['ia']['FlxSpindle'][masq_t].max():.4f} (Vm spindle)")
