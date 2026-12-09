#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
corrige_h2.py — Synapse FlxIbInt→ExtAlpha (excitatrice, true antagonists)
mise quasiment à 0 (demande Daniel, 25 oct) pour éviter l'activation de
l'extenseur en post-mouvement (H2: co-activation 0.946).

Le diagnostic a montré: FlxIbInt à −23.4 mV (activé par l'Ib du GTO fléchisseur
pendant la co-contraction) conduit vers ExtAlpha avec Veq=0 (excitateur) ->
ExtAlpha maintenu dépolarisé (-53.3 mV) en post-mouvement.

Balayage: g(FlxIbInt_ExtAlpha) = 1.50 (graine) -> 0 par pas de 0.3.
Mesures: err, varmse, H2 (co-act post), H3, startangle, amplitude.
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
    g0 = entry['params'].get('FlxIbInt_ExtAlpha.g_max', 0)
    print(f"graine de départ: run 305 err={entry['err']:.3f} "
          f"(FlxIbInt_ExtAlpha.g_max={g0:.3f})")

    best_p, best_r, best_sa = None, None, None
    results = []
    p = copy.deepcopy(entry['params'])
    for step in range(0, 6):
        if step > 0:
            p = copy.deepcopy(p)
            p['FlxIbInt_ExtAlpha.g_max'] = p.get('FlxIbInt_ExtAlpha.g_max',
                                                 1.5) - 0.3
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r['bhv']['amplitude'] > 10.0
        tag = ""
        if vivant and (best_r is None or r['err'] < best_r['err']):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        sig = diagnose(traj)
        gval = p.get('FlxIbInt_ExtAlpha.g_max',
                     p.get('FlxIb_ExtAlpha.g_max'))
        results.append({"g_FlxIbInt_ExtAlpha": gval,
                        "err": r['err'], "varmse": r.get('varmse'),
                        "startangle": sa,
                        "amplitude": r['bhv']['amplitude'],
                        "coactP": r['coactP'],
                        "H2_coact_post": sig['H2_coact_post']})
        print(f"  g(FlxIbInt→ExtAlpha)={gval:5.2f}: "
              f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
              f"coactP={r['coactP']:7.3f} "
              f"ampl={r['bhv']['amplitude']:5.1f}° startangle={sa:5.1f}° "
              f"H2={sig['H2_coact_post']:.3f}{tag}", flush=True)
        if not vivant:
            print("  -> réseau mort, arrêt")
            break
        if gval <= 0.05:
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
    json.dump({"g_final": best_p['FlxIbInt_ExtAlpha.g_max'],
               "err_final": best_r['err'],
               "params": best_p, "results": results,
               "diagnostic_final": sigF},
              open("/tmp/corrige_h2.json", "w"), indent=1)
    print("sauvegardé: /tmp/corrige_h2.json")


if __name__ == "__main__":
    main()
