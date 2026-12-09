#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""carte_comportements.py — Affiche la carte des comportements err<1 depuis
le fichier carte_reference_err1.json (163 graines, union des deux rGEP)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_comportements.png'

d = json.load(open(CARTE))
runs = d['all_runs']

amps = [f['bhv']['amplitude'] for f in runs]
speeds = [f['bhv']['max_speed'] for f in runs]
errs = [f['err'] for f in runs]

fig, ax = plt.subplots(figsize=(13, 8))
sc = ax.scatter(amps, speeds, c=errs, cmap='RdYlGn_r', s=55,
                edgecolors='k', linewidths=0.4, vmin=0.14, vmax=1.0)
plt.colorbar(sc, label='err (0.13 = meilleur)')

best = min(runs, key=lambda f: f['err'])
b = best['bhv']
ax.plot(b['amplitude'], b['max_speed'], '*', color='blue', markersize=20,
        markeredgecolor='k', label=f"best err={best['err']:.3f}")
ax.annotate(f"best: {b['amplitude']:.0f}°, {b['max_speed']:.0f}°/s",
            (b['amplitude'], b['max_speed']),
            textcoords="offset points", xytext=(12, 10), fontsize=9,
            color='blue')

ax.set_xlabel("amplitude du mouvement (°)", fontsize=11)
ax.set_ylabel("vitesse max (°/s)", fontsize=11)
ax.set_title(f"CARTE DES COMPORTEMENTS VALIDES (err<1) — modèle 52 paramètres\n"
             f"{len(runs)} graines, amplitudes {min(amps):.0f}-{max(amps):.0f}°, "
             f"vitesses {min(speeds):.0f}-{max(speeds):.0f}°/s", fontsize=12)
ax.grid(alpha=0.3)
ax.legend(loc='upper left', fontsize=10)
fig.tight_layout()
fig.savefig(OUT, dpi=130)
print("carte:", OUT)
