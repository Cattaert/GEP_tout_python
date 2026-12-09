#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
corrige_h2b.py — Réduction très forte de FlxIa→FlxIaInt (demande Daniel,
25 oct): l'inhibition autogène via FlxIaInt ne fonctionnerait que pour les
très fortes tensions musculaires (mécanisme de protection). En préparatoire
et en post, le FlxIa (afférent spindle) est modéré -> il ne devrait PAS
activer FlxIaInt.

Le diagnostic (diag_post_mouvement) a montré:
  FlxIaInt_FlxAlpha g_max=3.90, inhibiteur (Veq=-90) mais FERMÉ (FlxIaInt
  à -71.1 mV en post). En revanche ExtSpindle_ExtIaInt g_max=9.97 alimente
  ExtIaInt qui inhibe FlxIaInt (réciproque).

Ici on réduit FlxIa→FlxIaInt (l'entrée autogène fléchissante) et on observe:
 - H2/H3 (co-activation, extinction)
 - le comportement global (la réduction peut changer la dynamique Flx)
Balayage: g(FlxIa→FlxIaInt) = 8.24 (graine: FlxSpindle_FlxIaInt) -> 0 par pas.
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
from explore_valides import diagnose, resume_diag, simulate

RESULT = '../Simulations/mod52par_with_Ia_Ib/GEP/rgep_multi20_result.json'


def startangle(traj):
    t = traj["time"]
    return float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])


def main():
    d = json.load(open(RESULT))
    fam = d["family"]
    entry = fam[305]
    g0 = entry['params'].get('FlxSpindle_FlxIaInt.g_max', 0)
    print(f"graine de départ: run 305 err={entry['err']:.3f} "
          f"(FlxSpindle_FlxIaInt.g_max={g0:.3f})")

    best_p, best_r, best_sa = None, None, None
    results = []
    p = copy.deepcopy(entry['params'])
    for step in range(0, 6):
        if step > 0:
            p = copy.deepcopy(p)
            p['FlxSpindle_FlxIaInt.g_max'] = p.get('FlxSpindle_FlxIaInt.g_max',
                                                   g0) - g0 / 5.0
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r['bhv']['amplitude'] > 10.0
        tag = ""
        if vivant and (best_r is None or r['err'] < best_r['err']):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        sig = diagnose(traj)
        results.append({"g_FlxIa_FlxIaInt": p['FlxSpindle_FlxIaInt.g_max'],
                        "err": r['err'], "varmse": r.get('varmse'),
                        "startangle": sa,
                        "amplitude": r['bhv']['amplitude'],
                        "coactP": r['coactP'],
                        "H2_coact_post": sig['H2_coact_post']})
        print(f"  g(FlxIa→FlxIaInt)={p['FlxSpindle_FlxIaInt.g_max']:5.2f}: "
              f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
              f"coactP={r['coactP']:7.3f} "
              f"ampl={r['bhv']['amplitude']:5.1f}° startangle={sa:5.1f}° "
              f"H2={sig['H2_coact_post']:.3f}{tag}", flush=True)
        if not vivant:
            print("  -> réseau mort, arrêt")
            break
        if p['FlxSpindle_FlxIaInt.g_max'] <= 0.1:
            print("  *** synapse quasi nulle atteinte ***")
            break

    print("\n=== diagnostic final du meilleur ===")
    trajF = simulate(best_p)
    sigF = diagnose(trajF)
    resume_diag(sigF)
    print(f"\nBILAN: départ err={entry['err']:.3f} (varmse "
          f"{entry['varmse']:.3f}, coactP {entry['coactP']:.3f}) -> "
          f"err={best_r['err']:.4f} (varmse {best_r.get('varmse'):.4f}, "
          f"coactP {best_r['coactP']:.3f}, "
          f"ampl={best_r['bhv']['amplitude']:.1f}°, "
          f"startangle={best_sa:.1f}°)")
    json.dump({"g_final": best_p['FlxSpindle_FlxIaInt.g_max'],
               "err_final": best_r['err'],
               "params": best_p, "results": results,
               "diagnostic_final": sigF},
              open("/tmp/corrige_h2b.json", "w"), indent=1)
    print("sauvegardé: /tmp/corrige_h2b.json")


if __name__ == "__main__":
    main()
