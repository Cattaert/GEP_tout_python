#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
corrige_h1c.py — La vraie cause du startangle 48° (diagnostic 22 oct):
ExtGammaDyn.I_set = 16.2 dans la graine -> l'afférent ExtIa est active en
préparatoire (réponse "statique" du gamma dyn en SET continu) -> ExtPn
dépolarisé (-13 mV) -> ExtPNPre -> ExtAlpha -> co-contraction 20+21 N ->
bras à 48° avant le GO.

Physiologiquement (H4 de Daniel), le gamma DYNAMIQUE extenseur ne doit PAS
être en SET continu fort: il ne sert qu'à rendre la réponse ExtIa
TRANSITOIRE pendant le mouvement. On le réduit donc, par pas, en cherchant
startangle -> 0 tout en gardant H3 OK et le mouvement vivant.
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
          f"(ExtGammaDyn.I_set={entry['params'].get('ExtGammaDyn.I_set', 0):.2f})")

    base = copy.deepcopy(entry["params"])
    for k, v in PAQUET2.items():
        base[k] = base.get(k, 0.0) + v

    best_p, best_r, best_sa = None, None, None
    p = copy.deepcopy(base)
    for step in range(0, 13):
        if step > 0:
            p = copy.deepcopy(p)
            p["ExtGammaDyn.I_set"] = p.get("ExtGammaDyn.I_set", 0.0) - 2.0
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        traj = simulate(p)
        sa = startangle(traj)
        vivant = r["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and (best_r is None or r["err"] + abs(sa) <
                       best_r["err"] + abs(best_sa)):
            best_p, best_r, best_sa = p, r, sa
            tag = "  <-- gardé"
        print(f"  ExtGammaDyn.I_set={p['ExtGammaDyn.I_set']:7.2f}: "
              f"startangle={sa:6.1f}° err={r['err']:8.3f} "
              f"varmse={r.get('varmse'):8.3f} "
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
    json.dump({"ExtGammaDyn_I_set_final":
               best_p["ExtGammaDyn.I_set"] if best_p else None,
               "err_final": best_r["err"] if best_r else None,
               "startangle_final": best_sa, "params": best_p},
              open("/tmp/h1c_result.json", "w"), indent=1)
    print("sauvegardé: /tmp/h1c_result.json")


if __name__ == "__main__":
    main()
