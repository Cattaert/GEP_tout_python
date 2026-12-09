#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
explore_valides.py — Explorateur de mouvements valides (err<1) selon les
hypothèses physiologiques de Daniel (20 oct).

Les 4 hypothèses testées :
 H1. startangle ≈ 0° obligatoire (mouvements partant d'une autre position ->
     rejetés ; les pénalités le font déjà via start_angleP).
 H2. Pas de co-activation MN après stabilisation (fenêtre [6.5, 10] s).
 H3. Phase PRÉPARATOIRE (SET, 0-5 s) : le spindle Flx doit être chargé par le
     gamma STATIQUE (FlxGammaStat) -> l'afférent FlxIa décharge fort ; le
     FlxPn doit rester INACTIF (SET hyperpolarisant suffisant). Au GO,
     l'excitation supplémentaire de FlxPn libère le Pn -> FlxAlpha -> flexion.
     À mesure que la flexion progresse, FlxIa décroît (désafférentation) et
     l'activation FlxPn/FlxAlpha doit s'éteindre d'elle-même.
 H4. La flexion étire l'extenseur -> afférent ExtIa activée par la réponse
     DYNAMIQUE (gamma dynamique ExtGammaDyn) ; activation TRANSITOIRE qui
     disparaît à l'arrêt du mouvement.

Usage :
  python explore_valides.py --result <rgep_result.json> [--num N] [--corriger]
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

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = os.path.join(
    HERE, "..", "Simulations", "mod52par_with_Ia_Ib", "json", "V0.json")


def simulate(params, model=DEFAULT_MODEL):
    b = gpb.PyBackend(model)
    b.set_params(params)
    return b.run(collect_all_neurons=True)


def seg_mean(x, t, t0, t1):
    m = (t >= t0) & (t < t1)
    return float(np.mean(x[m])) if m.any() else 0.0


def depol(x):
    """Dépolarisation au-dessus du repos (-70 mV), mV."""
    return np.clip(x + 70.0, 0.0, None)


def coact_norm(mnA, mnB, t, t0, t1):
    """Co-activation = moyenne du min des activations normalisées des 2 MN."""
    m = (t >= t0) & (t < t1)
    aa = depol(mnA[m])
    ab = depol(mnB[m])
    if aa.max() <= 0 or ab.max() <= 0:
        return 0.0
    return float(np.mean(np.minimum(aa / aa.max(), ab / ab.max())))


# ---------------------------------------------------------------- diagnostics

def diagnose(traj):
    """Signatures quantitatives des 4 hypothèses de Daniel.
    Fenêtres : SET/préparatoire [0,5] s ; GO/flexion [5,6.5] s ;
    post-mouvement [6.5,10] s."""
    t = traj["time"]
    va = traj["vm_all"]
    sig = {}

    # --- H1 : départ à 0° (juste avant le GO)
    a_start = float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])
    sig["H1_startangle"] = a_start
    sig["H1_OK"] = abs(a_start) < 5.0

    # --- H2 : co-activation MN après stabilisation [6.5,10]
    sig["H2_coact_post"] = coact_norm(va["FlxAlpha"], va["ExtAlpha"], t, 6.5, 10.0)
    sig["H2_coact_GO"] = coact_norm(va["FlxAlpha"], va["ExtAlpha"], t, 5.0, 6.5)
    sig["H2_OK"] = sig["H2_coact_post"] < 0.05

    # --- H3 : afférence Ia fléchisseur
    ia_flx = depol(va["FlxIa"])                 # mV au-dessus de -70
    sig["H3_FlxIa_SET"] = seg_mean(ia_flx, t, 1.0, 5.0)
    sig["H3_FlxIa_flex"] = seg_mean(ia_flx, t, 5.0, 6.5)
    sig["H3_FlxIa_post"] = seg_mean(ia_flx, t, 8.0, 10.0)
    sig["H3_decroissance_OK"] = sig["H3_FlxIa_flex"] > sig["H3_FlxIa_post"] + 0.2
    pn = depol(va["FlxPn"])
    sig["H3_FlxPn_SET"] = seg_mean(pn, t, 1.0, 5.0)
    sig["H3_FlxPn_GO"] = seg_mean(pn, t, 5.0, 6.0)
    sig["H3_FlxPn_post"] = seg_mean(pn, t, 8.0, 10.0)
    sig["H3_FlxPn_libere_OK"] = sig["H3_FlxPn_GO"] > sig["H3_FlxPn_SET"] + 2.0
    sig["H3_extinction_OK"] = sig["H3_FlxPn_post"] < sig["H3_FlxPn_GO"] - 2.0
    sig["H3_OK"] = (sig["H3_decroissance_OK"] and sig["H3_FlxPn_libere_OK"]
                    and sig["H3_extinction_OK"])

    # --- H4 : afférence ExtIa, réponse dynamique transitoire pendant la flexion
    ia_ext = depol(va["ExtIa"])
    sig["H4_ExtIa_pre"] = seg_mean(ia_ext, t, 4.5, 5.0)
    sig["H4_ExtIa_pendant"] = seg_mean(ia_ext, t, 5.0, 6.5)
    sig["H4_ExtIa_post"] = seg_mean(ia_ext, t, 7.0, 10.0)
    pic = ia_ext[(t >= 5.0) & (t <= 7.0)]
    sig["H4_pic_dynamique"] = float(pic.max() - sig["H4_ExtIa_pre"]) if len(pic) else 0.0
    sig["H4_transitoire_OK"] = (sig["H4_pic_dynamique"] > 1.0
                                and abs(sig["H4_ExtIa_post"] - sig["H4_ExtIa_pre"]) < 1.0)

    return sig


def resume_diag(sig):
    print("--- Diagnostic des hypothèses de Daniel ---")
    print(f"H1 départ ≈0°       : startangle={sig['H1_startangle']:.1f}° "
          f"{'OK' if sig['H1_OK'] else '** REJET (ne part pas de 0) **'}")
    print(f"H2 co-act post-mvt  : {sig['H2_coact_post']:.3f} "
          f"{'OK' if sig['H2_OK'] else '** co-activation résiduelle **'}")
    print(f"H3 FlxIa prépa      : {sig['H3_FlxIa_SET']:.2f} mV "
          f"| décroissance flexion: {'OK' if sig['H3_decroissance_OK'] else 'KO'}")
    print(f"H3 FlxPn libéré GO  : {'OK' if sig['H3_FlxPn_libere_OK'] else 'KO'} "
          f"| extinction post: {'OK' if sig['H3_extinction_OK'] else 'KO'} "
          f"| H3 global: {'OK' if sig['H3_OK'] else 'KO'}")
    print(f"H4 ExtIa dynamique  : pic={sig['H4_pic_dynamique']:.2f} mV "
          f"{'transitoire OK' if sig['H4_transitoire_OK'] else 'NON transitoire (KO)'}")


# ------------------------------------------------------------------ correctifs

CORRECTIFS = {
    # H3 : charger le spindle fléchisseur en préparatoire (gamma statique)
    "gamma_stat_flx":  {"FlxGammaStat.I_set": None},
    # H3 : régler le SET hyperpolarisant de FlxPn
    "pn_flx_set":      {"FlxPn.I_set": None},
    # H3 : excitation GO de FlxPn
    "pn_flx_go":       {"FlxPn_St2.CurrentOn": None},
    # H4 : réponse dynamique transitoire ExtIa
    "gamma_dyn_ext":   {"ExtGammaDyn.I_set": None},
}

RECETTE = {"FlxGammaStat.I_set": 15.0, "FlxPn.I_set": -15.0,
           "ExtGammaDyn.I_set": 15.0}


def applique(params, modifs):
    p = copy.deepcopy(params)
    p.update(modifs)
    return p


# --------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--result", required=True, help="json résultat rGEP/CMA")
    ap.add_argument("--num", type=int, default=None,
                    help="index du run de départ (défaut: best varmse)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--corriger", action="store_true",
                    help="applique la recette physiologique H3/H4 puis affine")
    ap.add_argument("--out", default="explore_valides_result.json")
    args = ap.parse_args()

    d = json.load(open(args.result))
    fam = d["family"]
    idx = int(np.argmin([f["varmse"] for f in fam])) if args.num is None \
        else args.num
    entry = fam[idx]
    b = entry["bhv"]
    print(f"graine de départ: run {idx} err={entry['err']:.3f} "
          f"varmse={entry['varmse']:.3f} coactP={entry['coactP']:.3f} "
          f"ampl={b['amplitude']:.1f}° speed={b['max_speed']:.0f}°/s")

    print("\n=== 1) simulation de la graine + diagnostic ===")
    traj = simulate(entry["params"], args.model)
    sig0 = diagnose(traj)
    resume_diag(sig0)

    if not args.corriger:
        return

    print("\n=== 2) recette physiologique H3+H4 — réglage PROGRESSIF ===")
    print("    (les valeurs fortes tuent le mouvement: on augmente petit à "
          "petit en gardant le réseau vivant)")
    # On part de la graine et on pousse chaque levier par petits pas,
    # en ne gardant que les pas qui gardent le mouvement vivant (ampl>10°)
    # et qui améliorent err ou le diagnostic.
    p2 = copy.deepcopy(entry["params"])
    leviers = [  # (param, sens physiologique souhaité, pas)
        ("FlxGammaStat.I_set", +1, 1.0),    # charger le spindle Flx (H3)
        ("FlxPn.I_set",        -1, 1.0),    # renforcer l'inhibition SET (H3)
        ("ExtGammaDyn.I_set",  +1, 1.0),    # réponse dyn ExtIa (H4)
    ]
    r2 = evaluate_worker((p2, 5.0, 10.0, 100.0, 60.0))
    best_p, best_r = p2, r2
    print(f"départ: err={r2['err']:.3f} ampl={r2['bhv']['amplitude']:.1f}°")
    for levier, sens, pas in leviers:
        for step in range(1, 9):        # jusqu'à +8 en pas de 1
            pk = copy.deepcopy(best_p)
            pk[levier] = pk.get(levier, 0.0) + sens * pas
            rk = evaluate_worker((pk, 5.0, 10.0, 100.0, 60.0))
            vivant = rk["bhv"]["amplitude"] > 10.0
            tag = ""
            if vivant and rk["err"] < best_r["err"]:
                best_p, best_r = pk, rk
                tag = "  <-- gardé"
            print(f"  {levier} {sens*pas:+g} (step {step}): "
                  f"err={rk['err']:.2f} ampl={rk['bhv']['amplitude']:.0f}°{tag}",
                  flush=True)
            if not vivant:
                print(f"    -> réseau mort à ce niveau, on revient au dernier bon")
                break

    print("\n=== 3) diagnostic final du meilleur ===")
    trajF = simulate(best_p)
    resume_diag(diagnose(trajF))
    print(f"\nmeilleur: err={best_r['err']:.4f} varmse={best_r.get('varmse'):.4f} "
          f"coactP={best_r['coactP']:.3f} "
          f"ampl={best_r['bhv']['amplitude']:.1f}°")

    # ---- 4) PAIRES COUPLÉES SET↓ + GO↑ (suggestion Daniel 21 oct) ----
    # Le mécanisme de libération exige de creuser L'ÉCART GO - SET : si
    # modifier un seul levier casse l'équilibre, on modifie les DEUX en
    # même temps (SET plus inhibiteur en préparatoire, GO plus excitateur,
    # même amplitude de pas) pour élargir l'écart de libération du Pn.
    print("\n=== 4) paires couplées SET↓ + GO↑ (écart de libération) ===")
    paire_p, paire_r = best_p, best_r
    best_coupled_p, best_coupled_r = best_p, best_r
    for step in range(1, 11):        # jusqu'à ±10 par pas de 1
        pk = copy.deepcopy(paire_p)
        pk["FlxPn.I_set"] = pk.get("FlxPn.I_set", 0.0) - 1.0
        pk["FlxPn_St2.CurrentOn"] = pk.get("FlxPn_St2.CurrentOn", 0.0) + 1.0
        rk = evaluate_worker((pk, 5.0, 10.0, 100.0, 60.0))
        vivant = rk["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and rk["err"] < best_coupled_r["err"]:
            best_coupled_p, best_coupled_r = pk, rk
            tag = "  <-- gardé"
        paire_p = pk            # on continue depuis ce point (couplage strict)
        print(f"  paire {step}: FlxPn SET-1/GO+1 -> "
              f"err={rk['err']:.2f} ampl={rk['bhv']['amplitude']:.0f}° "
              f"varmse={rk.get('varmse'):.2f}{tag}", flush=True)
        if not vivant:
            print("    -> réseau mort: on s'arrête au dernier bon")
            break

    print("\n=== 5) diagnostic final de la meilleure paire ===")
    trajF = simulate(best_coupled_p)
    sigF = diagnose(trajF)
    resume_diag(sigF)
    print(f"\nBILAN: départ err={entry['err']:.3f} (varmse {entry['varmse']:.3f}) "
          f"-> couplé err={best_coupled_r['err']:.4f} "
          f"(varmse {best_coupled_r.get('varmse'):.4f}, "
          f"coactP {best_coupled_r['coactP']:.3f}, "
          f"ampl={best_coupled_r['bhv']['amplitude']:.1f}°)")
    json.dump({"start_idx": idx, "start_err": entry["err"],
               "meilleur_err": best_coupled_r["err"],
               "params": best_coupled_p, "diagnostic_initial": sig0,
               "diagnostic_final": sigF},
              open(args.out, "w"), indent=1)
    print("sauvegardé:", args.out)

    # ---- 6) PAQUET COUPLÉ à 5 éléments (remarques Daniel 22 oct) ----
    # Le mécanisme [FlxGammaStat↑ + FlxPn hyperpolarisé] ne contrôle FlxAlpha
    # VIA LE Pn que si la voie directe FlxIa->FlxAlpha est négligeable OU si
    # FlxAlpha est maintenu hyperpolarisé (les deux réglés dans le SET).
    # On pilote donc ENSEMBLE, par pas croissants :
    #   FlxGammaStat.I_set ↑        (charger le spindle Flx, H3)
    #   FlxPn.I_set ↓               (hyperpolariser FlxPn en SET, H3)
    #   FlxPn_St2.CurrentOn ↑       (GO plus excitateur, écart de libération)
    #   FlxIa_FlxAlpha.g_max ↓      (voie directe négligeable, H3)
    #   FlxAlpha.I_set ↓            (maintenir FlxAlpha hyperpolarisé, H3)
    # Tous du même pas, en ne gardant que les paquets qui gardent le réseau
    # vivant ET améliorent err. Chaque palier est testé puis on continue.
    print("\n=== 6) paquet couplé 5 éléments (contrôle via le Pn exclusivement) ===")
    pkg_p, pkg_r = best_coupled_p, best_coupled_r
    best_pkg_p, best_pkg_r = pkg_p, pkg_r
    directions = {  # (param, sens)
        "FlxGammaStat.I_set": +1,
        "FlxPn.I_set": -1,
        "FlxPn_St2.CurrentOn": +1,
        "FlxIa_FlxAlpha.g_max": -1,
        "FlxAlpha.I_set": -1,
    }
    for step in range(1, 11):
        pk = copy.deepcopy(pkg_p)
        for k, s in directions.items():
            pk[k] = pk.get(k, 0.0) + s * 1.0
        rk = evaluate_worker((pk, 5.0, 10.0, 100.0, 60.0))
        vivant = rk["bhv"]["amplitude"] > 10.0
        tag = ""
        if vivant and rk["err"] < best_pkg_r["err"]:
            best_pkg_p, best_pkg_r = pk, rk
            tag = "  <-- gardé"
        pkg_p = pk
        print(f"  paquet {step} (γstat↑ PnSET↓ PnGO↑ Ia→α↓ αSET↓): "
              f"err={rk['err']:.2f} ampl={rk['bhv']['amplitude']:.0f}° "
              f"varmse={rk.get('varmse'):.2f}{tag}", flush=True)
        if not vivant:
            print("    -> réseau mort: arrêt au dernier bon")
            break

    print("\n=== 7) diagnostic final du meilleur paquet ===")
    trajP = simulate(best_pkg_p)
    sigP = diagnose(trajP)
    resume_diag(sigP)
    print(f"\nBILAN FINAL: départ err={entry['err']:.3f} (varmse "
          f"{entry['varmse']:.3f}, coactP {entry['coactP']:.3f}) -> "
          f"paquet err={best_pkg_r['err']:.4f} (varmse "
          f"{best_pkg_r.get('varmse'):.4f}, coactP {best_pkg_r['coactP']:.3f}, "
          f"ampl={best_pkg_r['bhv']['amplitude']:.1f}°)")
    json.dump({"start_idx": idx, "start_err": entry["err"],
               "meilleur_err": best_pkg_r["err"],
               "params": best_pkg_p, "diagnostic_initial": sig0,
               "diagnostic_final": sigP},
              open(args.out, "w"), indent=1)
    print("sauvegardé:", args.out)


if __name__ == "__main__":
    main()
