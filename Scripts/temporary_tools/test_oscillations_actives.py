#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contraste: même graine, mouvement ACTIF (boucle Ia fermée) — FFT de l'angle
en post-mouvement. Attendu: ~5 Hz (l'oscillation des graines valides)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']  # la meilleure graine (mouvement 88°)

b = gpb.PyBackend(MODEL)
st = jb.extract(b, params=params)
traj = jb.run_jit(st, collect_every=1)

t = traj['time']
# fenêtre post-mouvement: le mouvement finit ~6.5s, plateau jusqu'à 10s
masq = (t >= 7.0) & (t <= 10.0)
ang = traj['angle_deg'][masq]
t_f = t[masq]
fs = 1.0/(t_f[1]-t_f[0])
ang = ang - ang.mean()
sp = np.abs(np.fft.rfft(ang * np.hanning(len(ang))))
fr = np.fft.rfftfreq(len(ang), 1.0/fs)
mf = (fr >= 1.0) & (fr <= 15.0)
i = np.argmax(sp[mf])
print(f"mouvement ACTIF (graine err<1), angle post-mvt t=[7,10]s:")
print(f"  fréquence dominante: {fr[mf][i]:.2f} Hz, "
      f"crête-à-crête angle = {ang.max()-ang.min():.3f}°")
# top 3
idx = np.argsort(sp[mf])[::-1][:3]
for k in idx:
    print(f"    {fr[mf][k]:.2f} Hz  (ampl {sp[mf][k]:.3g})")
