#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cherche les oscillations: rééchantillonnage propre 1 kHz puis FFT.
Compare rampe passive vs mouvement actif, signaux et fenêtres multiples."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gep_backend as gpb
import jit_backend as jb
import rampes_gamma as rg
import copy

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

FS = 1000.0  # grille d'analyse 1 kHz

def resample(x, t_old, t_new):
    return np.interp(t_new, t_old, x)

def dominante(x, label, fmin=1.0, fmax=20.0):
    x = x - x.mean()
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1.0/FS)
    mf = (fr >= fmin) & (fr <= fmax)
    i = np.argmax(sp[mf])
    print(f"  {label:34s}: {fr[mf][i]:5.2f} Hz  (crête-à-crête {x.max()-x.min():.4g})")
    return fr[mf][i]

# ---------- 1) mouvement ACTIF (boucle Ia fermée) ----------
b = gpb.PyBackend(MODEL)
st = jb.extract(b, params=params)
traj = jb.run_jit(st, collect_every=1)
t_jit = traj['time'][:-1]          # dernier point non rempli (collect_every=1)
tn = np.arange(0.0, 10.0, 1.0/FS)  # grille 1 kHz

print("=== MOUVEMENT ACTIF (graine err<1, boucles fermées) ===")
for flabel, a, bfin in [("préparatoire 3-5s", 3.0, 5.0),
                        ("mouvement 5-6.5s", 5.0, 6.5),
                        ("post-mvt 6.5-8s", 6.5, 8.0),
                        ("post-mvt 8-10s", 8.0, 10.0)]:
    masq_t = (tn >= a) & (tn <= bfin)
    tn_w = tn[masq_t]
    for slabel, key, sub in [("Vm FlxAlpha", 'vm_all', 'FlxAlpha'),
                             ("Vm ExtAlpha", 'vm_all', 'ExtAlpha'),
                             ("Ia FlxSpindle", 'ia', 'FlxSpindle'),
                             ("angle", 'angle_deg', None)]:
        src = traj[key][sub][:-1] if sub else traj[key][:-1]
        x = resample(src, t_jit, tn)[masq_t]
        dominante(x, f"{slabel} [{flabel}]")

# ---------- 2) rampe PASSIVE (boucles coupées, seul le servo agit) ----------
print("\n=== RAMPE PASSIVE (servo-angle, alpha silencieux) ===")
traj_p = rg.sim_servo(copy.deepcopy(json.load(open(
    '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'))['seeds'][0]),
    MODEL, 40.0, 30.0, t_start=1.0)
t_p = traj_p['time']
masq_p = (tn >= 3.0) & (tn <= 10.0)   # plateau
for slabel, key, sub in [("Ia FlxSpindle", 'ia', 'FlxSpindle'),
                         ("Ib GTO Flx", 'ib', 'Flx'),
                         ("angle - cible (erreur servo)", 'angle_err', None)]:
    if sub:
        src = traj_p[key][sub]
    else:
        src = traj_p['angle'] - traj_p['angle_cible']
    x = resample(src, t_p, tn)[masq_p]
    dominante(x, f"{slabel} [plateau 3-10s]")
