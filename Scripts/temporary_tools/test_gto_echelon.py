#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_gto_echelon.py — Réponse du GTO à un échelon de force 0 -> 30 N -> 0,
comparée à la spec Fig. 5 Mileusnic (Daniel): l'Ib suit l'intensité de la
tension AVEC ADAPTATION (burst initial puis niveau statique ~30 pps),
et retombe à 0 quand la force disparaît (pas de plateau parasite).

Variantes: mileusnic (origine) / mileusnic+tau_max+lissage / suivi.
"""
import sys, os
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.normpath(os.path.join(_HERE, '..'))
_RACINE = os.path.normpath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _SCRIPTS)
os.chdir(_SCRIPTS)
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from MyProj.slr_components.components import GolgiTendonOrgan

DT = 1e-5
DUREE = 8.0
n = int(DUREE / DT)
t = np.arange(n) * DT

# profil de force: 0 (0-1s) -> rampe 30N en 0.1s -> palier 30N (jusqu'à 4s)
# -> 0 brutal -> 0 (4-8s)
T = np.zeros(n)
T[(t >= 1.0) & (t < 1.1)] = 30.0 * (t[(t >= 1.0) & (t < 1.1)] - 1.0) / 0.1
T[t >= 1.1] = 30.0
T[t >= 4.0] = 0.0

def run(tau_max=None, lissage=1, mode="mileusnic", tau_follow=0.05):
    g = GolgiTendonOrgan(dt=DT, tau_max=tau_max, lissage_dTdt=lissage,
                         mode=mode, tau_follow=tau_follow)
    Ib = np.zeros(n)
    for i in range(n):
        Ib[i] = g.update(T[i])
    return Ib

ib_orig = run()
ib_corr = run(tau_max=0.5, lissage=500)
ib_suivi = run(mode="suivi", tau_follow=0.05)

def bilan(Ib, label):
    i_on = int(1.1 / DT)                # fin de montée
    i_ad = int(2.5 / DT)                # après adaptation
    i_off = int(4.5 / DT)               # après extinction
    print(f"{label:28s}: pic montée={Ib[int(1.0/DT):i_on].max():7.1f} pps | "
          f"adapté (2.5-4s)={Ib[i_ad:int(4.0/DT)].mean():7.1f} | "
          f"après extinction (4.5-5s)={Ib[i_off:int(5.0/DT)].mean():7.2f} pps")
    return Ib

print("=== échelon 0 -> 30 N (1-4 s) -> 0 ===")
print("spec Fig.5 Mileusnic (Daniel): burst initial puis adaptation ~30 pps,")
print("retour à 0 quand la force disparaît")
b1 = bilan(ib_orig, "mileusnic origine")
b2 = bilan(ib_corr, "mileusnic + tau_max 0.5 + lis 5ms")
b3 = bilan(ib_suivi, "suivi tau 50 ms")

fig, axes = plt.subplots(2, 1, figsize=(13, 8), sharex=True)
ax = axes[0]
ax.plot(t, T, 'k-', lw=1.5, label='force imposée (N)')
ax.set_ylabel('T (N)'); ax.legend(fontsize=9); ax.grid(alpha=.3)
ax.set_title("Réponse GTO à un échelon de force 0->30 N->0 — spec Fig. 5 Mileusnic")
ax = axes[1]
ax.plot(t, ib_orig, 'g-', lw=1, alpha=.7, label='mileusnic origine')
ax.plot(t, ib_corr, 'b-', lw=1.2, label='mileusnic + tau_max 0.5 + lissage 5ms')
ax.plot(t, ib_suivi, 'r--', lw=1.2, label='suivi tau 50 ms')
ax.set_ylabel('Ib (pps)'); ax.set_xlabel('t (s)')
ax.legend(fontsize=9); ax.grid(alpha=.3)
fig.tight_layout()
OUT = os.path.join(_RACINE, 'Simulations', 'mod52IaIbNew', 'GEP',
                   'test_gto_echelon.png')
os.makedirs(os.path.dirname(OUT), exist_ok=True)
_n = 1
while os.path.exists(OUT):
    OUT = OUT.replace(f"_{_n-1}.png" if _n > 1 else ".png", f"_{_n}.png")
    _n += 1
fig.savefig(OUT, dpi=110)
print("PNG:", OUT)
