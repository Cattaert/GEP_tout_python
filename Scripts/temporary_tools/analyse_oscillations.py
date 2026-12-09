#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyse_oscillations.py — Analyse fréquentielle des oscillations observées
dans les décours temporels (Daniel, 28 oct).

Méthode: rejouer la meilleure graine err<1 (run 904 du CMA graine305),
FFT des Vm de tous les neurones + tensions musculaires + angle, sur les
fenêtres SET [2,5]s, GO/flexion [5,6.5]s, POST [7,10]s (t=7 à 10 pour
éviter le transitoire du GO).

Identification:
 - fréquence dominante par neurone et par période
 - si toutes les traces oscillent à la même fréquence -> boucle globale
 - les candidats mécanistes (Daniel):
   1. boucle GTO en série: GTO -> afférent Ib -> Int/Pn -> MN -> tension -> GTO
   2. inhibition réciproque IaInt<->IaInt (push-pull)
   3. couple Flx/Ext via Renshaw (récurrent + croisé)
Test de désactivation: g_max des boucles candidates coupées tour à tour
(puis diagnostic: l'oscillation disparaît-elle? le mouvement survit-il?)
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
import numpy as np

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/analyse_oscillations.json'

d = json.load(open(SEEDS))
p0 = d['seeds'][0]          # la meilleure graine (err 0.2171)
print("graine: run 904, err 0.2171, ampl 87.9°\n")

b = gpb.PyBackend(MODEL)
b.set_params(p0)
traj = b.run(collect_all_neurons=True)
t = traj['time']
dt_sim = t[1] - t[0]
fs = 1.0 / dt_sim
print(f"fs simulation = {fs:.0f} Hz\n")

# fenêtres d'analyse (sans transitoires)
FENETRES = {"SET [2,5]s": (2.0, 5.0),
            "flexion [5,6.5]s": (5.0, 6.5),
            "POST [7,10]s": (7.0, 10.0)}


def fft_dominante(x, t, t0, t1):
    """Fréquence dominante et amplitude du pic principal sur [t0,t1]
    (détrendé, fenêtre de Hann)."""
    m = (t >= t0) & (t < t1)
    x = np.asarray(x)[m] - np.mean(x[m])
    w = np.hanning(len(x))
    xf = np.fft.rfft(x * w)
    freqs = np.fft.rfftfreq(len(x), dt_sim)
    amp = np.abs(xf)
    amp[0] = 0.0                      # retire le DC
    i = int(np.argmax(amp))
    return float(freqs[i]), float(amp[i])


NEURONES = ['FlxAlpha', 'ExtAlpha', 'FlxPn', 'ExtPn',
            'FlxGammaDyn', 'FlxGammaStat', 'ExtGammaDyn', 'ExtGammaStat',
            'FlxPotMuscle', 'ExtPotMuscle',
            'FlxIa', 'ExtIa', 'FlxIb', 'ExtIb',
            'FlxGolgi', 'ExtGolgi', 'FlxIbInt', 'ExtIbInt',
            'FlxIaInt', 'ExtIaInt', 'FlxRenshaw', 'ExtRenshaw',
            'FlxPNPre', 'ExtPNPre']

print("=" * 78)
print("1) FRÉQUENCE DOMINANTE (FFT) par neurone et par période")
print("=" * 78)
print(f"{'neurone':14s}" + "".join(f"{k:>22s}" for k in FENETRES))
resultats = {}
for n in NEURONES:
    if n not in traj.get('vm_all', {}):
        continue
    row = f"{n:14s}"
    resultats[n] = {}
    for k, (t0, t1) in FENETRES.items():
        f, a = fft_dominante(traj['vm_all'][n], t, t0, t1)
        resultats[n][k] = (f, a)
        row += f"{f:>10.1f} Hz{a:>10.1f}"
    print(row)
# signaux mécaniques
for label, x in (("angle", traj['angle_deg']),
                 ("T_Flx", traj['muscles']['FlxMuscle']),
                 ("T_Ext", traj['muscles']['ExtMuscle'])):
    row = f"{label:14s}"
    for k, (t0, t1) in FENETRES.items():
        f, a = fft_dominante(x, t, t0, t1)
        row += f"{f:>10.1f} Hz{a:>10.1f}"
    print(row)

# synthèse
print("\n--- Synthèse des fréquences dominantes par période ---")
for k in FENETRES:
    freqs = [resultats[n][k][0] for n in resultats if n in resultats
             and k in resultats[n]]
    uniq = sorted(set(round(f, 1) for f in freqs))
    print(f"  {k}: fréquences uniques = {uniq}")

json.dump({"fft": {n: resultats[n] for n in resultats}},
          open(OUT, 'w'), indent=1)
print("sauvegardé:", OUT)
