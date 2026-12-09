#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""carte_comportements_rgep12h25.py — Carte des comportements valides
(err<1) du rGEP 1000 span 5 + friction (1387 valides, rate 1000 Hz) du 12 nov (21 graines, modele
mod52_Ia_G5_pm5_Tau83_Geom5mm_Aff-63). Meme format que carte_comportements.py:
amplitude vs vmax, coloree par err, best en etoile + la graine 12h25 reperee.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = ('/home/hermes/projects/GEP/Architecture_GEP_python/Simulations/'
        'mod52_Ia_G5_pm5_Tau83_Geom5mm_Aff-63/GEP/CMAes_x0_v7_ok_261112_12h25')
CARTE = '/tmp/aff/rgep_friction_rate1000.json'
OUT = f'{BASE}/carte_comportements_friction_rate1000.png'

d = json.load(open(CARTE))
runs = sorted(d['all_runs'], key=lambda f: f['err'])

amps = [f['bhv']['amplitude'] for f in runs]
speeds = [f['bhv']['max_speed'] for f in runs]
errs = [f['err'] for f in runs]
durs = [f['bhv']['duration'] for f in runs]

fig, (ax, ax2) = plt.subplots(1, 2, figsize=(17, 8))

# --- carte principale: amplitude x vmax, coloree par err ---
sc = ax.scatter(amps, speeds, c=errs, cmap='RdYlGn_r', s=90,
                edgecolors='k', linewidths=0.5, vmin=0.0, vmax=0.5)
plt.colorbar(sc, ax=ax, label='err (0.028 = meilleur)')

best = runs[0]
b = best['bhv']
ax.plot(b['amplitude'], b['max_speed'], '*', color='blue', markersize=22,
        markeredgecolor='k', label=f"best sim {best['sim_nb']} err={best['err']:.4f}")
ax.annotate(f"best: {b['amplitude']:.0f}°, {b['max_speed']:.0f}°/s",
            (b['amplitude'], b['max_speed']),
            textcoords="offset points", xytext=(12, 10), fontsize=9, color='blue')

# la graine de Daniel 12h25 = sim 1
seed = [r for r in runs if r['sim_nb'] == 1]
if seed:
    s = seed[0]['bhv']
    ax.plot(s['amplitude'], s['max_speed'], 'D', color='purple', markersize=10,
            markeredgecolor='k', label=f"graine 18h48 (sim 1) err={seed[0]['err']:.3f}")
    ax.annotate("graine 12h25", (s['amplitude'], s['max_speed']),
                textcoords="offset points", xytext=(10, -16), fontsize=9,
                color='purple')

ax.set_xlabel("amplitude du mouvement (°)", fontsize=11)
ax.set_ylabel("vitesse max (°/s)", fontsize=11)
ax.set_title(f"CARTE DES COMPORTEMENTS VALIDES (err<1) — rGEP 1000 span 5 + friction (1387 valides, rate 1000 Hz)\n"
             f"modèle Tau83_Geom5mm_Aff-63 — graine 12h25 — {len(runs)} graines, "
             f"amplitudes {min(amps):.0f}-{max(amps):.0f}°, "
             f"vitesses {min(speeds):.0f}-{max(speeds):.0f}°/s", fontsize=12)
ax.grid(alpha=0.3)
ax.legend(loc='upper left', fontsize=10)

# --- carte secondaire: amplitude x duree, coloree par err ---
sc2 = ax2.scatter(amps, durs, c=errs, cmap='RdYlGn_r', s=90,
                  edgecolors='k', linewidths=0.5, vmin=0.0, vmax=0.5)
plt.colorbar(sc2, ax=ax2, label='err')
ax2.plot(b['amplitude'], b['duration'], '*', color='blue', markersize=22,
         markeredgecolor='k')
if seed:
    s = seed[0]['bhv']
    ax2.plot(s['amplitude'], s['duration'], 'D', color='purple', markersize=10,
             markeredgecolor='k')
ax2.set_xlabel("amplitude du mouvement (°)", fontsize=11)
ax2.set_ylabel("durée (s)", fontsize=11)
ax2.set_title("amplitude × durée — la strategie couvre 79-102 degres, 255-345 deg/s, durees 0.50-0.55 s a la ms",
              fontsize=11)
ax2.grid(alpha=0.3)

fig.tight_layout()
fig.savefig(OUT, dpi=130)
print("carte:", OUT)
