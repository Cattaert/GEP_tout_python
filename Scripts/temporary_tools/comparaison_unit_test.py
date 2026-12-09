#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
comparaison_unit_test.py — Comparaison quantitative: le même étirement
(rampe-hold 0.95 -> 1.08 L0 en 20 ms à t=2s) appliqué:
  A) au script de test unitaire (MyProj/Unit_test/spindle.py, dt=0.2 ms,
     gamma passés directement en pps)
  B) à notre backend (V0.json, dt=10 µs, gamma via sigmoïde I_set -> freq)
avec les MÊMES fréquences gamma des deux côtés (on choisit les pps cibles et
on calcule le I_set qui produit cette fréquence par inversion de la sigmoïde).

Sortie: PNG superposé (Ia Ext des deux implémentations, + Bag1/Bag2+Chain)
+ écarts numériques.
"""
import sys, os, json, math, copy
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
sys.path.insert(0, _SCRIPTS)          # gep_backend, cmaes_python... vivent dans Scripts/
os.chdir(_SCRIPTS)                    # chemins ../Simulations/... résolus comme depuis Scripts/
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))  # racine dépôt
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Paramètres communs
# ---------------------------------------------------------------------------
DT_UNIT = 0.0002          # 0.2 ms (test unitaire)
L0_TEST = 1.0             # le test travaille en %L0 (L0=1)
START, END = 0.95, 1.08
T_TOTAL = 6.0
T_RAMP_START = 2.0
T_MOVE = 0.020            # 20 ms
# fréquences gamma cibles (en pps, identiques des deux côtés)
G_DYN, G_STAT = 60.0, 30.0

# --- A) implémentation du test unitaire ---
# composantes Mileusnic: ../MyProj/slr_components relatif au script
# (le script vit dans Scripts/temporary_tools, MyProj est dans Scripts/)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', 'MyProj', 'slr_components'))
from components import MileusnicSpindle, MileusnicIntrafusal

def make_spindle_test(g_dyn, g_stat, f2a_chain=90.0):
    bag1 = MileusnicIntrafusal(
        Ksr=10.4649, Kpr=0.15, tau=0.149, beta=0.0605, beta_dyn=0.2592,
        beta_stat=0, L0pr=0.76, L0sr=0.04, Lnsr=0.0423, G=20, M=0.0002,
        R=0.46, F_gamma=0.0289, C_shortening=0.42, C_lengthening=1, a=0.3,
        gamma_freq=g_dyn, freq_to_activation=60, dt=DT_UNIT, p=2)
    bag2 = MileusnicIntrafusal(
        Ksr=10.4649, Kpr=0.15, tau=0.205, beta=0.0822, beta_dyn=0,
        beta_stat=-0.046, L0pr=0.76, L0sr=0.04, Lnsr=0.0423, G=10, M=0.0002,
        R=0.46, F_gamma=0.0636, C_shortening=0.42, C_lengthening=1, a=0.3,
        gamma_freq=g_stat, freq_to_activation=60, dt=DT_UNIT, p=2)
    chain = MileusnicIntrafusal(
        Ksr=10.4649, Kpr=0.15, tau=0.205, beta=0.0822, beta_dyn=0,
        beta_stat=-0.069, L0pr=0.76, L0sr=0.04, Lnsr=0.0423, G=10, M=0.0002,
        R=0.46, F_gamma=0.0954, C_shortening=0.42, C_lengthening=1, a=0.3,
        gamma_freq=g_stat, freq_to_activation=f2a_chain, dt=DT_UNIT, p=2)
    return MileusnicSpindle(bag1, bag2, chain, L0_TEST, 0.156), bag1, bag2, chain

sp_test, b1_t, b2_t, ch_t = make_spindle_test(G_DYN, G_STAT)

time_u = np.arange(0, T_TOTAL, DT_UNIT)
Ext_L = np.zeros_like(time_u)
for i, t in enumerate(time_u):
    if t <= T_RAMP_START:
        Ext_L[i] = START
    elif t < T_RAMP_START + T_MOVE:
        Ext_L[i] = START + (END-START)/T_MOVE * (t - T_RAMP_START)
    else:
        Ext_L[i] = END
dL_u = np.gradient(Ext_L, DT_UNIT)
d2L_u = np.gradient(dL_u, DT_UNIT)

ia_dyn_t, ia_stat_t, ia_tot_t = [], [], []
for i in range(len(time_u)):
    sp_test.update(L=Ext_L[i], dt=DT_UNIT, dL=dL_u[i], d2L=d2L_u[i])
    ia_dyn_t.append(b1_t.Ia_contrib)
    ia_stat_t.append(b2_t.Ia_contrib + ch_t.Ia_contrib)
    ia_tot_t.append(sp_test.Ia)
ia_dyn_t = np.array(ia_dyn_t); ia_stat_t = np.array(ia_stat_t)
ia_tot_t = np.array(ia_tot_t)

# --- B) notre backend: spindle du V0 avec le même mouvement ---
# dt=10 µs -> 20x plus de pas; le mouvement 20 ms est bien résolu
import gep_backend as gpb
MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
b = gpb.PyBackend(MODEL)
if b._model is None:
    b._model = b._build_model()
sp_v0 = b._model['spindle']['ExtSpindle']
intra = b._model['intrafusal']['ExtSpindle']
L0_v0 = sp_v0.L0                      # 0.34 m

DT_V0 = b.dic_model['globals_parameters']['dt']
time_v = np.arange(0, T_TOTAL, DT_V0)
# longueur mécanique (m) reproduisant le même profil en %L0... le fuseau V0
# normalise par SON L0; pour comparer les traces Ia il faut le même profil
# NORMALISÉ. On donne donc L = %L0 * L0_v0? Non: le test normalise aussi par
# SON L0 (passé=1). L'un et l'autre normalisent -> mêmes traces si on donne
# la même longueur relative au même L0 effectif. On utilise L0_v0 comme
# échelle commune.
L_v = np.interp(time_v, time_u, Ext_L * L0_v0)
dL_v = np.gradient(L_v, DT_V0)
d2L_v = np.gradient(dL_v, DT_V0)

# inversion de la sigmoïde gamma: freq cible -> I_set
# freq = sat * I^n / (I^n + I50^n)  =>  I = I50 * (f/(sat-f))^(1/n)
sat, I50, n_exp = b._gamma_freq_sat, b._gamma_I50, b._gamma_n
def iset_for_freq(f):
    return I50 * (f/(sat - f)) ** (1.0/n_exp)
iset_dyn = iset_for_freq(G_DYN)
iset_stat = iset_for_freq(G_STAT)
print(f"I_set pour gammaDyn={G_DYN} pps: {iset_dyn:.3f} | "
      f"gammaStat={G_STAT} pps: {iset_stat:.3f}")

# on fixe les fréquences directement sur les fibres (contourne les MN gamma)
ia_dyn_v, ia_stat_v, ia_tot_v = [], [], []
f_dyn, f_stat = G_DYN, G_STAT
for i in range(len(time_v)):
    intra['Bag1'].gamma_freq = f_dyn
    intra['Bag2'].gamma_freq = f_stat
    intra['Chain'].gamma_freq = f_stat
    sp_v0.update(L=L_v[i], dt=DT_V0, dL=dL_v[i], d2L=d2L_v[i])
    ia_dyn_v.append(sp_v0.dyn_fiber.Ia_contrib)
    ia_stat_v.append(sp_v0.bag2_fiber.Ia_contrib + sp_v0.chain_fiber.Ia_contrib)
    ia_tot_v.append(sp_v0.Ia)
ia_dyn_v = np.array(ia_dyn_v); ia_stat_v = np.array(ia_stat_v)
ia_tot_v = np.array(ia_tot_v)

# ---------------------------------------------------------------------------
# Comparaison (grille commune 1 kHz, fenêtre autour de la rampe)
# ---------------------------------------------------------------------------
gr = np.arange(T_RAMP_START - 0.5, T_RAMP_START + 1.0, 0.001)
tot_u_g = np.interp(gr, time_u, ia_tot_t)
tot_v_g = np.interp(gr, time_v, ia_tot_v)
ecart = np.abs(tot_u_g - tot_v_g).max()
print(f"\nécart max Ia total (grille 1 kHz): {ecart:.6g} "
      f"({100*ecart/max(np.ptp(tot_u_g), 1e-12):.2f}% de la dynamique)")

fig, axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
ax = axes[0]
ax.plot(gr, tot_u_g, 'b-', lw=1, label=f'Unit_test (dt=0.2ms)')
ax.plot(gr, tot_v_g, 'r--', lw=1, label=f'Backend V0 (dt=10µs)')
ax.set_ylabel('Ia total (pps)')
ax.set_title(f'Même étirement 0.95->1.08 L0 en 20ms @ t=2s — '
             f'gammaDyn={G_DYN} pps, gammaStat={G_STAT} pps — '
             f'écart max {ecart:.2e}')
ax.legend(); ax.grid(alpha=.3)

ax = axes[1]
ax.plot(gr, np.interp(gr, time_u, ia_dyn_t), 'b-', lw=1, label='Bag1 (dyn) unit_test')
ax.plot(gr, np.interp(gr, time_v, ia_dyn_v), 'r--', lw=1, label='Bag1 (dyn) V0')
ax.set_ylabel('Ia dynamique (Bag1)')
ax.legend(); ax.grid(alpha=.3)

ax = axes[2]
ax.plot(gr, np.interp(gr, time_u, ia_stat_t), 'b-', lw=1, label='Bag2+Chain (stat) unit_test')
ax.plot(gr, np.interp(gr, time_v, ia_stat_v), 'r--', lw=1, label='Bag2+Chain (stat) V0')
ax.set_ylabel('Ia statique (Bag2+Chain)')
ax.set_xlabel('temps (s)')
ax.legend(); ax.grid(alpha=.3)

fig.tight_layout()
# sortie ABSOLUE depuis la racine du dépôt (2 niveaux au-dessus de temporary_tools)
# incrément automatique: comparaison_unit_test_1.png, _2.png... si exists
_BASE = os.path.normpath(os.path.join(
    _RACINE, 'Simulations', 'mod52par_with_Ia_Ib', 'GEP',
    'CMAes_graine305', 'comparaison_unit_test'))
OUT = _BASE + '.png'
_n = 1
while os.path.exists(OUT):
    OUT = f"{_BASE}_{_n}.png"
    _n += 1
os.makedirs(os.path.dirname(OUT), exist_ok=True)
fig.savefig(OUT, dpi=110)
print("PNG:", OUT)
