#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_oscillations_passives.py — Mesure la fréquence des oscillations dans
une rampe PASSIVE (servo-angle, muscles sans activation) et compare aux
fréquences propres théoriques (servo, mécanique du bras, fibres de fuseau).

Objectif (question Daniel): les oscillations vues dans les rampes sont-elles
d'origine sensorielle (boucle Ia) — coupée ici — ou mécanique/numérique?
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'

d = json.load(open(SEEDS))
p0 = d['seeds'][0]

# --- simulation rampe passive 40° à 30°/s, condition ref ---
traj = rg.sim_servo(copy.deepcopy(p0), MODEL, 40.0, 30.0, t_start=1.0)
t = traj['time']

# --- fenêtre d'analyse: plateau après la rampe (t=3 à 10 s) ---
masq = (t >= 3.0)
# erreur de suivi du servo (doit être ~0 si le servo est parfait)
err = traj['angle'][masq] - traj['angle_cible'][masq]
ia = traj['ia']['FlxSpindle'][masq]
ib = traj['ib']['Flx'][masq]
t_fen = t[masq]
fs = 1.0 / (t_fen[1] - t_fen[0])

def freq_dominante(x, label, fmin=0.5, fmax=30.0):
    x = x - x.mean()
    fen = np.hanning(len(x))
    spectre = np.abs(np.fft.rfft(x * fen))
    freqs = np.fft.rfftfreq(len(x), 1.0/fs)
    masq_f = (freqs >= fmin) & (freqs <= fmax)
    i = np.argmax(spectre[masq_f])
    f_dom = freqs[masq_f][i]
    # amplitude crête-à-crap du signal
    print(f"{label}: fréquence dominante = {f_dom:.2f} Hz "
          f"(ampl spectre {spectre[masq_f][i]:.3g}), "
          f"crête-à-crête signal = {x.max()-x.min():.3g}")
    return f_dom

print(f"=== rampe passive 40°/30°/s, fenêtre t=[3,10] s, échantillonnage {fs:.0f} Hz ===")
f_err = freq_dominante(err, "erreur servo (angle - cible)")
f_ia  = freq_dominante(ia,  "Ia spindle Flx")
f_ib  = freq_dominante(ib,  "Ib GTO Flx")

# --- fréquences propres théoriques ---
b = __import__('gep_backend').PyBackend(MODEL)
gp = b.dic_model['globals_parameters']
m = gp['masse_avant_bras']; Lab = gp['L_avant_bras']
inertie = (1.0/3.0) * m * Lab**2
k_servo = 50.0    # N·m/rad (couple_servo = k_servo * erreur_rad)
f_servo = np.sqrt(k_servo/inertie) / (2*np.pi)
print(f"\n--- théorie ---")
print(f"bras: m={m} kg, L={Lab} m -> inertie={inertie:.4g} kg·m²")
print(f"servo P (k={k_servo} N·m/rad), sans amortissement: "
      f"f0 = sqrt(k/I)/2π = {f_servo:.2f} Hz")

# fibres de fuseau: masse M, raideur Ksr -> fréquence propre interne
fib = b._build_model()['intrafusal']['FlxSpindle']['Bag1']
f_fibre = np.sqrt(fib.Ksr/fib.M) / (2*np.pi)
print(f"fibre Bag1: M={fib.M} kg, Ksr={fib.Ksr} N/m -> "
      f"f0 = sqrt(Ksr/M)/2π = {f_fibre:.1f} Hz")

# et la fréquence du signal Ia pendant la RAMPE (réponse dynamique attendue)
masq_r = (t >= 1.0) & (t <= 2.4)
ia_r = traj['ia']['FlxSpindle'][masq_r]
t_r = t[masq_r]
fs_r = 1.0/(t_r[1]-t_r[0])
ia_r = ia_r - ia_r.mean()
sp = np.abs(np.fft.rfft(ia_r * np.hanning(len(ia_r))))
fr = np.fft.rfftfreq(len(ia_r), 1.0/fs_r)
mf = (fr >= 0.5) & (fr <= 30.0)
print(f"Ia pendant la rampe (t=[1,2.4]s): dominante "
      f"{fr[mf][np.argmax(sp[mf])]:.2f} Hz")
