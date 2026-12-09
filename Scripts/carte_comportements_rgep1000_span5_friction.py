#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""carte_comportements_rgep1000_span5_friction.py — Carte des comportements
valides (err<1) du rGEP 1000 span 5 friction (1387 valides, 14 nov, modele
mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65Friction). Depart multi-seeds
= les 1364 graines valides du span 0.1; les 23 NOUVEAUX comportements emergés
grace a la friction sont marques en violet. Meme format que la carte span 0.1.
"""
import sys, os, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = ('/home/hermes/projects/GEP/Architecture_GEP_python/Simulations/'
        'mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65Friction/GEP')
FRIC = '/home/hermes/projects/GEP/rgep_1000_span5_friction.json'
SPAN01 = ('/home/hermes/projects/GEP/Architecture_GEP_python/Simulations/'
          'mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65/GEP/rgep_1000_span01.json')
OUT = f'{BASE}/carte_comportements_rgep1000_span5_friction.png'

d = json.load(open(FRIC))
d0 = json.load(open(SPAN01))
runs = sorted(d['all_runs'], key=lambda f: f['err'])

def sig(r):
    b = r['bhv']
    return (round(b['amplitude'], 2), round(b['max_speed'], 1), round(b['duration'], 3))
sigs0 = set(sig(r) for r in d0['all_runs'])
new = [r for r in d['all_runs'] if sig(r) not in sigs0]

amps = [f['bhv']['amplitude'] for f in runs]
speeds = [f['bhv']['max_speed'] for f in runs]
errs = [f['err'] for f in runs]
durs = [f['bhv']['duration'] for f in runs]

fig, (ax, ax2) = plt.subplots(1, 2, figsize=(17, 8))

# --- carte principale: amplitude x vmax, coloree par err ---
sc = ax.scatter(amps, speeds, c=errs, cmap='RdYlGn_r', s=90,
                edgecolors='k', linewidths=0.5, vmin=0.0, vmax=0.5)
plt.colorbar(sc, ax=ax, label='err (0.069 = meilleur)')

best = runs[0]
b = best['bhv']
ax.plot(b['amplitude'], b['max_speed'], '*', color='blue', markersize=22,
        markeredgecolor='k', label=f"best sim {best['sim_nb']} err={best['err']:.4f}")
ax.annotate(f"best: {b['amplitude']:.0f}°, {b['max_speed']:.0f}°/s",
            (b['amplitude'], b['max_speed']),
            textcoords="offset points", xytext=(12, 10), fontsize=9, color='blue')

# les 23 nouveaux comportements (friction)
na = [r['bhv']['amplitude'] for r in new]
ns = [r['bhv']['max_speed'] for r in new]
ax.scatter(na, ns, facecolors='none', edgecolors='purple', s=260,
           linewidths=2.0, label=f"{len(new)} nouveaux (friction)")

ax.set_xlabel("amplitude du mouvement (°)", fontsize=11)
ax.set_ylabel("vitesse max (°/s)", fontsize=11)
ax.set_title(f"rGEP 1000 span 5 FRICTION — 1387 valides — amplitudes {min(amps):.0f}-{max(amps):.0f}°, "
             f"vitesses {min(speeds):.0f}-{max(speeds):.0f}°/s", fontsize=12)
ax.grid(alpha=0.3)
ax.legend(loc='upper left', fontsize=10)

# --- carte secondaire: amplitude x duree, coloree par err ---
sc2 = ax2.scatter(amps, durs, c=errs, cmap='RdYlGn_r', s=90,
                  edgecolors='k', linewidths=0.5, vmin=0.0, vmax=0.5)
plt.colorbar(sc2, ax=ax2, label='err')
ax2.plot(b['amplitude'], b['duration'], '*', color='blue', markersize=22,
         markeredgecolor='k')
nd = [r['bhv']['duration'] for r in new]
ax2.scatter(na, nd, facecolors='none', edgecolors='purple', s=260, linewidths=2.0)
ax2.set_xlabel("amplitude du mouvement (°)", fontsize=11)
ax2.set_ylabel("durée (s)", fontsize=11)
ax2.set_title("amplitude × durée — la friction étend la gamme : 70-109° (vs 79-102), 206-377°/s (vs 255-345)",
              fontsize=11)
ax2.grid(alpha=0.3)

fig.suptitle("CARTE DES COMPORTEMENTS VALIDES (err<1) — rGEP 1000 span 5 FRICTION\n"
             "modèle Tau83_Geom10mm_TfixVrest65 + friction 0.01/1N/1 — départ 1364 graines span 0.1 — 13369 sims",
             fontsize=13, fontweight='bold')
fig.tight_layout(rect=(0, 0, 1, 0.90))
fig.savefig(OUT, dpi=130)
print("carte:", OUT)
print("nouveaux marques:", len(new))
