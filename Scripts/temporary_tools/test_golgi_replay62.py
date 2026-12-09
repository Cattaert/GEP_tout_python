#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_golgi_replay62.py — Décompose les Ib du rejeu sim_nb 62 (mod52IaIbNew):
  Ib = Ib_ss(T) + x_dyn(burst de dT/dt)
Questions:
  1. La tension T elle-même oscille-t-elle en post-mouvement (5-8 s)?
     -> si oui, les Ib sont FIDELES: l'oscillation est en amont (boucle Ia),
        la supprimer demande d'amortir la boucle, pas de changer le GTO.
  2. Le burst (dT/dt à 100 kHz) fabrique-t-il des pics parasites?
     -> comparer Ib référence / sans burst / dTdt lissé 1 ms / 10 ms.
"""
import sys, os, json
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _SCRIPTS)
os.chdir(_SCRIPTS)
import numpy as np
import gep_backend as gpb
import jit_backend as jb
import math

MODEL = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'json', 'V0.json')
SEEDS = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP',
                     'seeds_0', 'seeds_0_err1.json')

d = json.load(open(SEEDS))
params = next(f for f in d['all_runs'] if f['sim_nb'] == 62)['params']
b = gpb.PyBackend(MODEL)
st = jb.extract(b, params=params)
traj = jb.run_jit(st, collect_every=1)
t = traj['time']
print(f"rejeu JIT: {len(t)} points, t=[{t[0]}, {t[-1]:.3f}] s")

b0 = gpb.PyBackend(MODEL)
if b0._model is None:
    b0._model = b0._build_model()
gp = {k: getattr(b0._model['gto']['Flx'], k)
      for k in ('T_ref', 'Ib_ref', 'a', 'T_norm', 'Ib_max', 'k_burst')}
dt = b0.dic_model['globals_parameters']['dt']
print(f"GTO: k_burst={gp['k_burst']} T_ref={gp['T_ref']} Ib_ref={gp['Ib_ref']} "
      f"dt={dt}")


def gto_replay(T, k_burst_mult=1.0, lissage=1):
    n = len(T)
    x_dyn = 0.0
    Ib = np.zeros(n); xd = np.zeros(n); ss = np.zeros(n)
    T_prev = T[0]
    for i in range(n):
        Ib_ss = gp['Ib_ref'] * max(T[i], 0.0) / gp['T_ref']
        B_eff = math.pow(max(T[i], 1e-6) / gp['T_norm'], gp['a'])
        tau_dyn = 0.45 / max(B_eff, 1e-6)
        if i >= lissage:
            dTdt = (T[i] - T[i - lissage]) / (dt * lissage)
        else:
            dTdt = 0.0
        dTdt = max(-2000.0, min(2000.0, dTdt))
        burst = gp['k_burst'] * k_burst_mult * max(dTdt, 0.0)
        x_dyn += dt * ((burst - x_dyn) / max(tau_dyn, 1e-6))
        Ib[i] = min(max(Ib_ss + x_dyn, 0.0), gp['Ib_max'])
        xd[i] = x_dyn
        ss[i] = Ib_ss
    return Ib, ss, xd


def fft_max(x, tt, a, bfin, fmin=1.0, fmax=20.0):
    masq = (tt >= a) & (tt <= bfin)
    x = x[masq] - x[masq].mean()
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    # np.fft.rfftfreq attend le PAS d'échantillonnage (s), pas la fréquence
    fr = np.fft.rfftfreq(len(x), tt[1] - tt[0])
    mf = (fr >= fmin) & (fr <= fmax)
    i = np.argmax(sp[mf])
    return fr[mf][i]


for muscle in ('Flx', 'Ext'):
    T = traj['muscles'][muscle + 'Muscle']
    Ib_kernel = traj['ib'][muscle]
    Ib_ref, ss_ref, xd_ref = gto_replay(T)
    Ib_nb, _, _ = gto_replay(T, k_burst_mult=0.0)
    Ib_l1, _, _ = gto_replay(T, lissage=100)     # 1 ms
    Ib_l10, _, _ = gto_replay(T, lissage=1000)   # 10 ms
    # cohérence kernel vs replay référence
    e0 = np.abs(Ib_ref - Ib_kernel[::1][:len(Ib_ref)]).max() \
        if len(Ib_ref) == len(Ib_kernel) else np.nan
    print(f"\n=== {muscle} ===")
    print(f"  cohérence replay vs kernel Ib: écart max = {e0:.4f} pps")
    for lab, a, bfin in (("mouvement 5-6.5s", 5.0, 6.5),
                         ("post-mvt 6.5-8s", 6.5, 8.0),
                         ("post-mvt 8-10s", 8.0, 10.0)):
        masq = (t >= a) & (t <= bfin)
        print(f"  --- {lab} ---")
        print(f"    T:        ptp={np.ptp(T[masq]):8.3f} N  "
              f"moy={T[masq].mean():7.3f}  "
              f"| dT/dt| max={np.abs(np.diff(T[masq])/dt).max():9.1f} N/s")
        for lab2, arr in (("Ib référence", Ib_ref), ("sans burst", Ib_nb),
                          ("dTdt lissé 1ms", Ib_l1),
                          ("dTdt lissé 10ms", Ib_l10)):
            f_dom = fft_max(arr, t, a, bfin)
            print(f"    {lab2:15s}: ptp={np.ptp(arr[masq]):8.2f} pps "
                  f"moy={arr[masq].mean():7.2f}  dom={f_dom:5.2f} Hz")
