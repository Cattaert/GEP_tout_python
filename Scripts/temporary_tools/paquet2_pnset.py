#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
paquet2_pnset.py — Balayage de FlxPn.I_set (−2 à −12, pas de 2) sur la
configuration g(FlxIa→FlxPn)=9 (demande Daniel, 24 oct).

Contexte: g=9 satisfait H1 (startangle 0°) et garde le mouvement vivant
(95°, err 16.39) mais avec varmse dégradé (16.1) et co-activation
résiduelle (H2 0.946). Le SET préparatoire du FlxPn est le dernier levier:
renforcer son hyperpolarisation devrait supprimer le parasite préparatoire
sans toucher à l'excitation du GO (l'afférence).

Base du balayage: paquet 2 + g=9 (FlxPn.I_set déjà à -2 dans le paquet 2,
on descend par pas de 2 supplémentaires).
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
    base["FlxSpindle_FlxPn.g_max"] = 9.0     # configuration g=9 validée

    best_p, best_r, best_sa = None, None, None
    results = []
    p = copy.deepcopy(base)
    for step in range(0, 7):
        if step > 0:
            p = copy.deepcopy(p)
            p["FlxPn.I_set"] = p.get("FlxPn.I_set", 0.0) - 2.0
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and (best_r is None or r["err"] + abs(sa) <
                       best_r["err"] + abs(best_sa)):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        results.append({"FlxPn_I_set": p["FlxPn.I_set"], "err": r["err"],
                        "varmse": r.get("varmse"), "startangle": sa,
                        "amplitude": r["bhv"]["amplitude"],
                        "coactP": r["coactP"]})
        print(f"  FlxPn.I_set={p['FlxPn.I_set']:7.2f}: startangle={sa:6.1f}° "
              f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
              f"coactP={r['coactP']:.3f} "
              f"ampl={r['bhv']['amplitude']:5.1f}°{tag}", flush=True)
        if not vivant:
            print("  -> réseau mort, arrêt")
            break

    print("\n=== diagnostic du meilleur ===")
    trajF = simulate(best_p)
    sigF = diagnose(trajF)
    resume_diag(sigF)
    print(f"\nBILAN: départ err={entry['err']:.3f} (varmse "
          f"{entry['varmse']:.3f}, coactP {entry['coactP']:.3f}) -> "
          f"err={best_r['err']:.4f} (varmse {best_r.get('varmse'):.4f}, "
          f"coactP {best_r['coactP']:.3f}, "
          f"ampl={best_r['bhv']['amplitude']:.1f}°, startangle={best_sa:.1f}°)")
    json.dump({"best_FlxPn_I_set": best_p["FlxPn.I_set"],
               "best_err": best_r["err"], "best_startangle": best_sa,
               "params": best_p, "results": results,
               "diagnostic_final": sigF},
              open("/tmp/paquet2_pnset.json", "w"), indent=1)
    print("sauvegardé: /tmp/paquet2_pnset.json")


if __name__ == "__main__":
    main()
