#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyse_oscillations_hp.py — Suite de analyse_oscillations.py: filtrage
passe-haut (retire la composante lente < 2 Hz) puis FFT pour isoler le
TREMBLEMENT rapide (~10 Hz observé visuellement par Daniel).

Sortie: fréquence du pic de tremblement par neurone/période, cohérence
entre traces (même fréquence = boucle globale).
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/analyse_oscillations_hp.json'

d = json.load(open(SEEDS))
p0 = d['seeds'][0]

b = gpb.PyBackend(MODEL)
b.set_params(p0)
traj = b.run(collect_all_neurons=True)
t = traj['time']
dt = t[1] - t[0]
fs = 1.0 / dt

FENETRES = {"SET [2,5]s": (2.0, 5.0),
            "POST [7,10]s": (7.0, 10.0)}

NEURONES = ['FlxAlpha', 'ExtAlpha', 'FlxPn', 'ExtPn', 'FlxPotMuscle',
            'ExtPotMuscle', 'FlxIa', 'ExtIa', 'FlxIb', 'ExtIb',
            'FlxIbInt', 'ExtIbInt', 'FlxIaInt', 'ExtIaInt',
            'FlxRenshaw', 'ExtRenshaw', 'FlxPNPre', 'ExtPNPre']


def fft_tremblement(x, t, t0, t1, fmin=2.0):
    """FFT après filtre passe-haut simple (soustraction moyenne glissante),
    retourne (fréquence du pic, amplitude du pic) au-dessus de fmin."""
    m = (t >= t0) & (t < t1)
    x = np.asarray(x)[m].astype(float)
    # passe-haut: soustraire la moyenne glissante (~0.3 s = composante lente)
    w = int(0.3 / dt)
    if len(x) < w * 3:
        return 0.0, 0.0
    kernel = np.ones(w) / w
    slow = np.convolve(x, kernel, mode='same')
    x_hp = x - slow
    x_hp = x_hp - np.mean(x_hp)
    win = np.hanning(len(x_hp))
    xf = np.fft.rfft(x_hp * win)
    freqs = np.fft.rfftfreq(len(x_hp), dt)
    amp = np.abs(xf)
    mask = freqs >= fmin
    if not mask.any():
        return 0.0, 0.0
    i = int(np.argmax(amp * mask))
    return float(freqs[i]), float(amp[i] * mask[i])


print("=" * 76)
print("TREMBLEMENT (passe-haut > 2 Hz): fréquence du pic par neurone/période")
print("=" * 76)
print(f"{'neurone':14s}" + "".join(f"{k:>26s}" for k in FENETRES))
resultats = {}
for n in NEURONES:
    row = f"{n:14s}"
    resultats[n] = {}
    for k, (t0, t1) in FENETRES.items():
        f, a = fft_tremblement(traj['vm_all'][n], t, t0, t1)
        resultats[n][k] = (f, a)
        row += f"{f:>12.1f} Hz{a:>10.1f}"
    print(row)
for label, x in (("T_Flx", traj['muscles']['FlxMuscle']),
                 ("T_Ext", traj['muscles']['ExtMuscle'])):
    row = f"{label:14s}"
    for k, (t0, t1) in FENETRES.items():
        f, a = fft_tremblement(x, t, t0, t1)
        row += f"{f:>12.1f} Hz{a:>10.1f}"
    print(row)

# synthèse: la fréquence de tremblement est-elle commune?
print("\n--- Synthèse ---")
for k in FENETRES:
    freqs = [round(resultats[n][k][0], 1) for n in resultats]
    from collections import Counter
    c = Counter(freqs).most_common(4)
    print(f"  {k}: fréquences les plus fréquentes = {c}")

json.dump({"fft_hp": resultats},
          open(OUT, 'w'), indent=1)
print("sauvegardé:", OUT)
