#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
corrige_h1.py — Paquet 2 (mécanisme H3 validé) + recherche de ExtAlpha.I_set
pour ramener le startangle à 0° (H1).

Le paquet 2 (γstat↑, PnSET↓, PnGO↑, Ia→α↓, αSET↓ — 2 pas de 1) donne un
comportement dont le MÉCANISME est correct (H3 OK : FlxIa décroît, FlxPn
s'éteint) mais qui part de 43° au lieu de 0° (H1 KO).
On cherche ici la valeur de ExtAlpha.I_set (tonus de l'extenseur en
préparatoire) qui ramène le bras à 0° AVANT le GO, sans casser le mécanisme.

Usage :
  python corrige_h1.py [--pas 1.0] [--out h1_result.json]
"""
import argparse
import copy
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
from explore_valides import diagnose, resume_diag, simulate

HERE = os.path.dirname(os.path.abspath(__file__))
RESULT = os.path.join(HERE, "..", "Simulations", "mod52par_with_Ia_Ib",
                      "GEP", "rgep_multi20_result.json")

# ---- le paquet 2 (2 pas de 1 sur les 5 éléments) ----------------------------
PAQUET2 = {
    "FlxGammaStat.I_set": +2.0,
    "FlxPn.I_set": -2.0,
    "FlxPn_St2.CurrentOn": +2.0,
    "FlxIa_FlxAlpha.g_max": -2.0,
    "FlxAlpha.I_set": -2.0,
}


def startangle(traj):
    t = traj["time"]
    return float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pas", type=float, default=1.0,
                    help="pas de variation de ExtAlpha.I_set (défaut 1)")
    ap.add_argument("--max-steps", type=int, default=12)
    ap.add_argument("--out", default="h1_result.json")
    args = ap.parse_args()

    d = json.load(open(RESULT))
    fam = d["family"]
    entry = fam[305]
    print(f"graine de départ: run 305 err={entry['err']:.3f}")

    # paquet 2 appliqué à la graine
    base = copy.deepcopy(entry["params"])
    for k, v in PAQUET2.items():
        base[k] = base.get(k, 0.0) + v

    # référence : paquet 2 sans correction H1
    r0 = evaluate_worker((base, 5.0, 10.0, 100.0, 60.0))
    traj0 = simulate(base)
    sa0 = startangle(traj0)
    print(f"paquet 2 seul: err={r0['err']:.3f} varmse={r0.get('varmse'):.3f} "
          f"startangle={sa0:.1f}° (cible 0°)\n")

    # recherche progressive du ExtAlpha.I_set
    best_p, best_r, best_sa = base, r0, sa0
    p = copy.deepcopy(base)
    hist = []
    for step in range(1, args.max_steps + 1):
        # sens : si le bras part trop haut (>0), renforcer l'extenseur
        # (ExtAlpha.I_set+) pour le ramener vers 0 ; si trop bas, l'inverse
        sens = +1 if best_sa > 0 else -1
        p = copy.deepcopy(best_p)
        p["ExtAlpha.I_set"] = p.get("ExtAlpha.I_set", 0.0) + sens * args.pas
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r["bhv"]["amplitude"] > 10.0
        # critère : err globale + proximité du startangle 0
        score = r["err"] + abs(sa)
        best_score = best_r["err"] + abs(best_sa)
        tag = ""
        if vivant and score < best_score:
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        hist.append({"step": step, "ExtAlpha.I_set": p["ExtAlpha.I_set"],
                     "err": r["err"], "varmse": r.get("varmse"),
                     "startangle": sa, "amplitude": r["bhv"]["amplitude"]})
        print(f"  step {step}: ExtAlpha.I_set={p['ExtAlpha.I_set']:.2f} -> "
              f"startangle={sa:.1f}° err={r['err']:.3f} "
              f"ampl={r['bhv']['amplitude']:.0f}°{tag}", flush=True)
        if not vivant:
            print("  -> réseau mort, arrêt")
            break
        if abs(sa) < 1.0:
            print("  *** STARTANGLE ≈ 0 ATTEINT ***")
            break

    print(f"\n=== diagnostic final (ExtAlpha.I_set="
          f"{best_p['ExtAlpha.I_set']:.2f}) ===")
    trajF = simulate(best_p)
    resume_diag(diagnose(trajF))
    print(f"\nBILAN: départ err={entry['err']:.3f} -> paquet2+H1 "
          f"err={best_r['err']:.4f} varmse={best_r.get('varmse'):.4f} "
          f"coactP={best_r['coactP']:.3f} "
          f"ampl={best_r['bhv']['amplitude']:.1f}° startangle={best_sa:.1f}°")
    json.dump({"paquet2": PAQUET2, "ExtAlpha_I_set_final":
               best_p["ExtAlpha.I_set"], "err_final": best_r["err"],
               "varmse_final": best_r.get("varmse"),
               "startangle_final": best_sa,
               "params": best_p, "historique": hist},
              open(args.out, "w"), indent=1)
    print("sauvegardé:", args.out)


if __name__ == "__main__":
    main()
