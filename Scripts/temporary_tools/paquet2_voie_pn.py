#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
paquet2_voie_pn.py — Paquet 2 + FlxIa→FlxPn.g_max réduit (≤5, cf.
diag_chaine_pn: au-delà, la décharge spontanée du spindle Flx (-63.3 mV >
seuil -65) active la chaîne Pn→PNPre→Alpha en préparatoire et le bras part).

Objectif (Daniel): réunir les 3 conditions
  - startangle ≈ 0° (H1)
  - H3 OK (FlxIa décroît, FlxPn libéré au GO puis éteint)
  - err qui baisse vs la graine (14.124)
Balayage de g(FlxIa_FlxPn) autour de 5, GO normaux de la graine.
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
          f"(FlxSpindle_FlxPn.g_max="
          f"{entry['params'].get('FlxSpindle_FlxPn.g_max', 0):.2f} -> alias "
          f"FlxIa_FlxPn)")

    base = copy.deepcopy(entry["params"])
    for k, v in PAQUET2.items():
        base[k] = base.get(k, 0.0) + v

    best_p, best_r, best_sa = None, None, None
    results = []
    for g in (11.25, 7.0, 5.0, 3.0, 1.0, 0.0):
        p = copy.deepcopy(base)
        # noms legacy de la graine (alias dans set_params)
        p["FlxSpindle_FlxPn.g_max"] = g
        p["FlxSpindle_FlxAlpha.g_max"] = min(
            p.get("FlxSpindle_FlxAlpha.g_max", 0.2), 0.2)  # directe négligeable
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and (best_r is None or r["err"] < best_r["err"]):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        results.append({"g_FlxIa_FlxPn": g, "err": r["err"],
                        "varmse": r.get("varmse"), "startangle": sa,
                        "amplitude": r["bhv"]["amplitude"],
                        "coactP": r["coactP"]})
        print(f"  g(FlxIa→FlxPn)={g:6.2f}: startangle={sa:6.1f}° "
              f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
              f"coactP={r['coactP']:.3f} "
              f"ampl={r['bhv']['amplitude']:5.1f}°{tag}", flush=True)

    print("\n=== diagnostic du meilleur ===")
    trajF = simulate(best_p)
    sigF = diagnose(trajF)
    resume_diag(sigF)
    print(f"\nBILAN: départ err={entry['err']:.3f} (varmse "
          f"{entry['varmse']:.3f}, coactP {entry['coactP']:.3f}) -> "
          f"err={best_r['err']:.4f} (varmse {best_r.get('varmse'):.4f}, "
          f"coactP {best_r['coactP']:.3f}, "
          f"ampl={best_r['bhv']['amplitude']:.1f}°, startangle={best_sa:.1f}°)")
    json.dump({"results": results, "best_params": best_p,
               "best_err": best_r["err"], "best_startangle": best_sa,
               "diagnostic_final": sigF},
              open("/tmp/paquet2_voiepn.json", "w"), indent=1)
    print("sauvegardé: /tmp/paquet2_voiepn.json")


if __name__ == "__main__":
    main()
