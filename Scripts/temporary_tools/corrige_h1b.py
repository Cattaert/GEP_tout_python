#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
corrige_h1b.py — Paquet 2 + ExtPn.I_set hyperpolarisé.

Diagnostic 22 oct : dans le paquet 2, le ExtPn s'active dès la préparatoire
(−13 mV à t=4s, vs −65 mV dans la graine) -> ExtAlpha dépolarisé (−54 mV) ->
21 N d'extenseur -> bras à 48° avant le GO (H1 KO) et co-activation (H2 KO).
Cause: ExtPn.I_set = −0.23 (quasi nul) dans cette graine -> dès que
l'équilibre bouge, le ExtPn est libéré.

On ajoute donc au paquet 2 un 6e élément: ExtPn.I_set ↓ (par pas), et on
regarde si startangle revient à 0° tout en gardant H3 OK.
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
    print(f"graine de départ: run 305 err={entry['err']:.3f} "
          f"(ExtPn.I_set={entry['params'].get('ExtPn.I_set', 0):.2f}, "
          f"ExtPn GO={entry['params'].get('ExtPn_St2.CurrentOn', 0):.2f})")

    base = copy.deepcopy(entry["params"])
    for k, v in PAQUET2.items():
        base[k] = base.get(k, 0.0) + v

    # recherche progressive de ExtPn.I_set ↓
    best_p, best_r, best_sa = base, None, None
    p = copy.deepcopy(base)
    for step in range(1, 11):
        p = copy.deepcopy(p)
        p["ExtPn.I_set"] = p.get("ExtPn.I_set", 0.0) - 2.0
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and (best_r is None or r["err"] + abs(sa) <
                       best_r["err"] + abs(best_sa)):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        print(f"  ExtPn.I_set={p['ExtPn.I_set']:.2f}: startangle={sa:.1f}° "
              f"err={r['err']:.3f} varmse={r.get('varmse'):.3f} "
              f"ampl={r['bhv']['amplitude']:.0f}°{tag}", flush=True)
        if not vivant:
            print("  -> réseau mort, arrêt au dernier bon")
            break
        if abs(sa) < 1.0 and vivant:
            print("  *** STARTANGLE ≈ 0 ***")
            break

    print("\n=== diagnostic final ===")
    trajF = simulate(best_p)
    resume_diag(diagnose(trajF))
    if best_r is None:
        print("aucune configuration viable")
        return
    print(f"\nBILAN: départ err={entry['err']:.3f} -> err={best_r['err']:.4f} "
          f"varmse={best_r.get('varmse'):.4f} coactP={best_r['coactP']:.3f} "
          f"ampl={best_r['bhv']['amplitude']:.1f}° startangle={best_sa:.1f}°")
    json.dump({"ExtPn_I_set_final": best_p["ExtPn.I_set"],
               "err_final": best_r["err"], "startangle_final": best_sa,
               "params": best_p},
              open("/tmp/h1b_result.json", "w"), indent=1)
    print("sauvegardé: /tmp/h1b_result.json")


if __name__ == "__main__":
    main()
