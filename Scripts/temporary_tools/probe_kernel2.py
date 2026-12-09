#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_kernel2.py — Kernel réduit avec prints pour le pas 0."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from numba import njit
import gep_backend as gpb
import jit_backend as jb

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
d = json.load(open(CARTE))
params = d['all_runs'][0]['params']

st = jb.extract(gpb.PyBackend(MODEL), params=params)

@njit(cache=False)
def probe(fp, fs0, sp_L0, sp_S, sp_ia0, mech0, gamma_idx, i_set,
          g_freq_sat, g_I50, g_n_exp, dt):
    fs = fs0.copy()
    sp_ia = sp_ia0.copy()
    mech = mech0.copy()
    # 0b) freq
    for gi in range(4):
        ni = gamma_idx[gi]
        i_eff = i_set[ni] if i_set[ni] > 0.0 else 0.0
        freq = (g_freq_sat * i_eff ** g_n_exp /
                (i_eff ** g_n_exp + g_I50 ** g_n_exp))
        print("gamma", gi, "i_set", i_set[ni], "-> freq", freq)
    # mapping
    print("fib_of_gamma:", )
    fib_map = np.full((4, 2), -1, dtype=np.int64)
    fib_map[0] = (0, -1); fib_map[1] = (1, 2); fib_map[2] = (3, -1); fib_map[3] = (4, 5)
    for gi in range(4):
        for fi in range(2):
            frow = fib_map[gi, fi]
            if frow >= 0:
                fs[frow, 3] = freq  # on écrase avec la DERNIÈRE freq pour tester
    # recalcule proprement les freq par gamma
    for gi in range(4):
        i_eff = i_set[gamma_idx[gi]] if i_set[gamma_idx[gi]] > 0.0 else 0.0
        freq = (g_freq_sat * i_eff ** g_n_exp /
                (i_eff ** g_n_exp + g_I50 ** g_n_exp))
        for fi in range(2):
            frow = fib_map[gi, fi]
            if frow >= 0:
                fs[frow, 3] = freq
    print("fs gamma_freq après 0b:", fs[:, 3])
    # section 1 pas 0, fibre 0 uniquement
    si = 0
    L = mech[12 + si] / sp_L0[si]
    dL = mech[8 + si] / sp_L0[si]
    d2L = mech[10 + si] / sp_L0[si]
    print("L,dL,d2L normalisés:", L, dL, d2L)
    row = 0
    Ksr = fp[row, 0]; Kpr = fp[row, 1]; tau_f = fp[row, 2]
    beta = fp[row, 3]; beta_dyn = fp[row, 4]; beta_stat = fp[row, 5]
    L0pr = fp[row, 6]; L0sr = fp[row, 7]; Lnsr = fp[row, 8]
    G = fp[row, 9]; M = fp[row, 10]; F_gamma = fp[row, 12]
    C_short = fp[row, 13]; C_len = fp[row, 14]
    p_f = fp[row, 16]; f2a = fp[row, 17]
    gf = fs[row, 3]
    print("fibre 0: gf=", gf, "tau=", tau_f, "f2a=", f2a, "p=", p_f)
    if tau_f == 0.0:
        f_g = gf ** p_f / (gf ** p_f + f2a ** p_f)
    else:
        f_g = fs[row, 2] + ((gf ** p_f / (gf ** p_f + f2a ** p_f)
                             - fs[row, 2]) / tau_f) * dt
    print("f_g:", f_g)
    B = beta + beta_dyn * f_g + beta_stat * f_g
    T = fs[row, 0]; dT = fs[row, 1]
    C = C_short if dL < 0.0 else C_len
    d2T = (Ksr / M) * (C * B * (dL - T / Ksr)
                       + Kpr * (L - L0sr - T / Ksr - L0pr)
                       + M * d2L + F_gamma * f_g - T)
    dT += dt * d2T
    T += dt * dT
    ia_c = G * (T / Ksr - (Lnsr - L0sr))
    print("fibre 0 kernel: T=", T, "Ia_contrib=", ia_c)
    return 0.0

probe(st['fib_params'], st['fib_state'], st['sp_L0'], st['sp_S'],
      st['sp_ia'], st['mech_s'], st['gamma_idx'], st['i_set'],
      st['gamma_freq_sat'], st['gamma_I50'], st['gamma_n'], st['dt'])
