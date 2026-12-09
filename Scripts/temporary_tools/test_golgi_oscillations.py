#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_golgi_oscillations.py — Localise l'oscillation des Ib dans le modèle GTO.

1. Rampe passive PD (40°/30°/s et 100°/300°/s): FFT de Ib vs T (la tension
   mécanique est-elle oscillante? le GTO génère-t-il l'oscillation?)
2. Décomposition: reconstitution numérique de Ib_ss et x_dyn depuis la trace T
   -> l'oscillation vient-elle du terme statique ou du burst/dTdt?
3. Test de correctifs candidats sur la même trace T:
   a) burst désactivé (k_burst=0)
   b) dTdt lissé (fenêtre 1 ms)
   c) dTdt lissé (fenêtre 10 ms)
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rampes_gamma as rg

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
p0 = json.load(open(SEEDS))['seeds'][0]
FS = 1000.0
tn = np.arange(0.0, 10.0, 1.0/FS)


def gto_replay(T, dt, gto_params, k_burst_mult=1.0, dTdt_lissage=1):
    """Rejoue le GTO depuis la trace de tension T (1 pas de dt).
    Retourne Ib, Ib_ss, x_dyn, burst traces."""
    T_ref = gto_params.get('T_ref', 100.0); Ib_ref = gto_params.get('Ib_ref', 100.0)
    a_exp = gto_params.get('a', 0.4); T_norm = gto_params.get('T_norm', 100.0)
    Ib_max = gto_params.get('Ib_max', 250.0); k_burst = gto_params.get('k_burst', 0.3)
    n = len(T)
    x_dyn = 0.0; T_prev = T[0]
    Ib = np.zeros(n); Ibss = np.zeros(n); xd = np.zeros(n); bu = np.zeros(n)
    for i in range(n):
        Tp = max(T[i], 0.0)
        Ib_ss = Ib_ref * Tp / T_ref
        B_eff = math_pow(max(T[i], 1e-6)/T_norm, a_exp)
        tau_dyn = 0.45/max(B_eff, 1e-6)
        # dTdt lissé sur dTdt_lissage pas
        if i >= dTdt_lissage:
            dTdt = (T[i] - T[i-dTdt_lissage]) / (dt*dTdt_lissage)
        else:
            dTdt = 0.0
        dTdt = max(-2000.0, min(2000.0, dTdt))
        burst = k_burst*k_burst_mult*max(dTdt, 0.0)
        x_dyn += dt*((burst - x_dyn)/max(tau_dyn, 1e-6))
        T_prev = T[i]
        Ib[i] = min(max(Ib_ss + x_dyn, 0.0), Ib_max)
        Ibss[i] = Ib_ss; xd[i] = x_dyn; bu[i] = burst
    return Ib, Ibss, xd, bu


def fft_max(x, label, a, bfin, fmin=0.3, fmax=30.0):
    masq = (tn >= a) & (tn <= bfin)
    x = x[masq] - x[masq].mean()
    sp = np.abs(np.fft.rfft(x*np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1.0/FS)
    mf = (fr >= fmin) & (fr <= fmax)
    i = np.argmax(sp[mf])
    return fr[mf][i], x.max()-x.min()


import math
math_pow = math.pow

for ampl, vitesse in ((40.0, 30.0), (100.0, 300.0)):
    traj = rg.sim_servo(copy.deepcopy(p0), MODEL, ampl, vitesse, t_start=1.0)
    t = traj['time']
    T = traj['muscles']['ExtMuscle']       # le GTO Ext avait les plus grosses réponses
    Ib = traj['ib']['Ext']
    fin_rampe = 1.0 + ampl/vitesse
    # fenêtres: transitoire + plateau
    for flabel, a, bfin in ((f"transitoire [{fin_rampe:.2f}-{fin_rampe+2:.2f}s]",
                             fin_rampe+0.2, fin_rampe+2.0),
                            (f"plateau [{fin_rampe+3:.2f}-10s]", fin_rampe+3.0, 10.0)):
        masq = (tn >= a) & (tn <= bfin)
        Tr = np.interp(tn, t, T)[masq]
        Ir = np.interp(tn, t, Ib)[masq]
        print(f"\n=== rampe {ampl:.0f}° à {vitesse:.0f}°/s — {flabel} ===")
        print(f"  T Ext:  crête-à-crête {Tr.max()-Tr.min():.4f} N")
        print(f"  Ib Ext: crête-à-crête {Ir.max()-Ir.min():.3f} pps")
        if Ir.max()-Ir.min() > 0.01:
            f1, _ = fft_max(Ir, "Ib", a, bfin)
            f2, _ = fft_max(Tr, "T", a, bfin)
            print(f"  freq dominante: Ib={f1:.2f} Hz | T={f2:.2f} Hz")
        # décomposition: rejouer le GTO depuis T (dt=1e-5 sur la trace brute)
        gp = copy.deepcopy(p0)
        # paramètres GTO du modèle
        b0 = __import__('gep_backend').PyBackend(MODEL)
        if b0._model is None:
            b0._model = b0._build_model()
        gto_params = {k: getattr(b0._model['gto']['Ext'], k)
                      for k in ('T_ref','Ib_ref','a','T_norm','Ib_max','k_burst')}
        dt = b0.dic_model['globals_parameters']['dt']
        # sous-échantillonner T au 1 kHz pour le replay rapide (dt=1e-3)
        T1k = np.interp(tn, t, T)
        for lab, kmult, lis in (("référence (burst x1)", 1.0, 1),
                                ("sans burst", 0.0, 1),
                                ("burst + dTdt lissé 1ms", 1.0, 10),
                                ("burst + dTdt lissé 10ms", 1.0, 100)):
            Ib2, Ibss2, xd2, bu2 = gto_replay(T1k, 1e-3, gto_params, kmult, lis)
            masq = (tn >= a) & (tn <= bfin)
            print(f"    {lab:26s}: Ib ptp={np.ptp(Ib2[masq]):8.3f} pps "
                  f"(x_dyn ptp={np.ptp(xd2[masq]):.3f}, Ib_ss ptp={np.ptp(Ibss2[masq]):.3f})")
