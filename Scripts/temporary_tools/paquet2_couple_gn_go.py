#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
paquet2_couple_gn_go.py — Balayage du COUPLE (g_FlxIa→FlxPn ↓, FlxPn GO ↑)
(demande Daniel, 24 oct).

Problème: g(FlxIa→FlxPn) sert à la fois de source parasite du startangle (48°
si trop fort) et d'excitation du Pn au GO. Solution: réduire g ET augmenter
le GO de FlxPn conjointement, pour que:
  - en préparatoire, le Pn reste sous contrôle du SET (pas d'entrée Ia forte)
  - au GO, l'excitation descendante compense la perte de l'afférence.

Balayage: pour chaque g dans (11.25, 9, 7, 5, 3), GO de +0 à +6 par pas de 2.
On mesure startangle, err, et on diagnostique le meilleur.
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
from explore_valides import diagnose, resume_diag, simulate

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'

PAQUET2 = {
    "FlxGammaStat.I_set": +2.0, "FlxPn.I_set": -2.0,
    "FlxPn_St2.CurrentOn": +2.0, "FlxIa_FlxAlpha.g_max": -2.0,
    "FlxAlpha.I_set": -2.0,
}


def startangle(traj):
    t = traj["time"]
    return float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])


def main():
    d = json.load(open(RESULT))
    fam = d["family"]
    entry = fam[305]
    print(f"graine de départ: run 305 err={entry['err']:.3f}")

    base = copy.deepcopy(entry["params"])
    for k, v in PAQUET2.items():
        base[k] = base.get(k, 0.0) + v

    best = None    # (score, g, go, p, r, sa)
    results = []
    for g in (11.25, 9.0, 7.0, 5.0):
        for dgo in (0.0, 2.0, 4.0, 6.0):
            p = copy.deepcopy(base)
            p["FlxSpindle_FlxPn.g_max"] = g          # legacy name (alias)
            p["FlxPn_St2.CurrentOn"] = p.get("FlxPn_St2.CurrentOn", 0.0) + dgo
            r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
            traj = simulate(p)
            sa = startangle(traj)
            vivant = r["bhv"]["amplitude"] > 10.0
            score = r["err"] + abs(sa)
            tag = ""
            if vivant and (best is None or score < best[0]):
                best = (score, g, dgo, p, r, sa)
                tag = "  <-- meilleur"
            results.append({"g": g, "dgo": dgo, "err": r["err"],
                            "varmse": r.get("varmse"), "startangle": sa,
                            "amplitude": r["bhv"]["amplitude"],
                            "coactP": r["coactP"]})
            print(f"  g={g:6.2f} GO+{dgo:g}: startangle={sa:6.1f}° "
                  f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
                  f"ampl={r['bhv']['amplitude']:5.1f}°{tag}", flush=True)

    score, g_best, dgo_best, p_best, r_best, sa_best = best
    print(f"\n=== diagnostic du meilleur (g={g_best}, GO+{dgo_best}) ===")
    trajF = simulate(p_best)
    sigF = diagnose(trajF)
    resume_diag(sigF)
    print(f"\nBILAN: départ err={entry['err']:.3f} (varmse "
          f"{entry['varmse']:.3f}, coactP {entry['coactP']:.3f}) -> "
          f"err={r_best['err']:.4f} (varmse {r_best.get('varmse'):.4f}, "
          f"coactP {r_best['coactP']:.3f}, "
          f"ampl={r_best['bhv']['amplitude']:.1f}°, startangle={sa_best:.1f}°)")
    json.dump({"best_g": g_best, "best_dgo": dgo_best,
               "best_err": r_best["err"], "best_startangle": sa_best,
               "params": p_best,
               "results": results},
              open("/tmp/paquet2_couple.json", "w"), indent=1)
    print("sauvegardé: /tmp/paquet2_couple.json")


if __name__ == "__main__":
    main()
