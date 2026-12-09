#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
corrige_h1d.py — Cause racine du startangle 48° (22 oct, fin de diagnostic):
EN PRÉPARATOIRE, les deux SET (FlxAlpha.I_set=-5.16, ExtAlpha.I_set=-3.56)
laissent les deux MN au-dessus du seuil des PotMuscles (-60 mV) ->
co-contraction T_Flx=20.6 N + T_Ext=21.3 N -> le GTO extenseur décharge
(59 pps) -> ExtIb actif -> ExtPn dépolarisé (-13 mV) -> chaîne PN extenseur
-> entretient la co-contraction. Le bras s'équilibre à 48°.

Correction: hyperpolariser les DEUX MN en préparatoire (αSET Flx et Ext
ensemble, par pas symétriques) pour que leurs tensions préparatoires tombent
sous le seuil des PotMuscles -> GTO silencieux -> plus de boucle.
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

    best_p, best_r, best_sa = None, None, None
    p = copy.deepcopy(base)
    for step in range(0, 13):
        if step > 0:
            p = copy.deepcopy(p)
            # les deux MN hyperpolarisés symétriquement (pas de 1 chacun)
            p["FlxAlpha.I_set"] = p.get("FlxAlpha.I_set", 0.0) - 1.0
            p["ExtAlpha.I_set"] = p.get("ExtAlpha.I_set", 0.0) - 1.0
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and (best_r is None or r["err"] + abs(sa) <
                       best_r["err"] + abs(best_sa)):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        print(f"  step {step}: αSET Flx={p['FlxAlpha.I_set']:.1f} "
              f"Ext={p['ExtAlpha.I_set']:.1f} -> startangle={sa:6.1f}° "
              f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
              f"ampl={r['bhv']['amplitude']:5.1f}°{tag}", flush=True)
        if not vivant:
            print("  -> réseau mort, arrêt")
            break
        if abs(sa) < 1.0 and vivant:
            print("  *** STARTANGLE ≈ 0 ***")
            break

    print("\n=== diagnostic final ===")
    trajF = simulate(best_p)
    resume_diag(diagnose(trajF))
    if best_r:
        print(f"\nBILAN: départ err={entry['err']:.3f} -> "
              f"err={best_r['err']:.4f} varmse={best_r.get('varmse'):.4f} "
              f"coactP={best_r['coactP']:.3f} "
              f"ampl={best_r['bhv']['amplitude']:.1f}° "
              f"startangle={best_sa:.1f}°")
    json.dump({"params": best_p,
               "err_final": best_r["err"] if best_r else None,
               "startangle_final": best_sa},
              open("/tmp/h1d_result.json", "w"), indent=1)
    print("sauvegardé: /tmp/h1d_result.json")


if __name__ == "__main__":
    main()
