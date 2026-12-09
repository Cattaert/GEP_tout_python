#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_behaviour.py — Rejoue un comportement choisi dans le csv d'un rGEP
(colonne "num") et sauvegarde l'activité de TOUS les neurones du modèle
(pas 10 ms par défaut) dans GEPChart<NN>.csv + un graphe sur les 10 s.

Les paramètres réels du run sont lus dans le json résultat du rGEP
(family[num]["params"]) — le csv sert au repérage (numéro + métriques).

Usage :
    python run_behaviour.py --csv <famille.csv> --result <rgep_result.json> \
        --num 7 [--outdir DIR] [--pas-ms 10] [--no-graph]

Sorties (outdir, défaut = répertoire du csv) :
    GEPChart<NN>.csv : Time_ms + Vm de chaque neurone (mV) + Angle_deg +
                       tensions musculaires ; 1 ligne tous les 10 ms
    GEPChart<NN>.png : graphe de toutes les activités sur 10 s
"""
import argparse
import csv
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb

HERE = os.path.dirname(os.path.abspath(__file__))

# groupes pour le graphe (couleurs/échelles communes)
GROUPS = {
    "MN alpha":    ["FlxAlpha", "ExtAlpha"],
    "Pn":          ["FlxPn", "ExtPn"],
    "Gamma dyn":   ["FlxGammaDyn", "ExtGammaDyn"],
    "Gamma stat":  ["FlxGammaStat", "ExtGammaStat"],
    "PotMuscle":   ["FlxPotMuscle", "ExtPotMuscle"],
    "afférent Ia": ["FlxIa", "ExtIa"],
    "afférent Ib": ["FlxIb", "ExtIb"],
    "Golgi":       ["FlxGolgi", "ExtGolgi"],
    "Ib Int":      ["FlxIbInt", "ExtIbInt"],
    "Ia Int":      ["FlxIaInt", "ExtIaInt"],
    "Renshaw":     ["FlxRenshaw", "ExtRenshaw"],
    "PNPre":       ["FlxPNPre", "ExtPNPre"],
}


def load_params_from_result(result_path, num):
    """Paramètres réels du run 'num' depuis le json résultat du rGEP."""
    d = json.load(open(result_path))
    fam = d["family"]
    if not 0 <= num < len(fam):
        raise SystemExit(f"num {num} hors bornes (0..{len(fam)-1})")
    return fam[num]


def find_in_csv(csv_path, num):
    """Repère le run dans le csv (colonne num) et renvoie ses métriques."""
    with open(csv_path) as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    for r in rows:
        if r.get("num") and int(r["num"]) == num:
            return r
    print(f"AVERTISSEMENT: num {num} non trouvé dans le csv (info seulement)")
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--csv", default=None,
                    help="csv famille du run (optionnel: juste pour l'affichage)")
    ap.add_argument("--result", required=True, help="json résultat du rGEP")
    ap.add_argument("--num", type=int, required=True,
                    help="numéro du run (= index dans family du json)")
    ap.add_argument("--outdir", default=None, help="dossier des sorties")
    ap.add_argument("--pas-ms", type=float, default=10.0,
                    help="pas de sauvegarde en ms (défaut 10)")
    ap.add_argument("--model", default=os.path.join(
                        HERE, "..", "Simulations", "mod52IaIbNew",
                        "json", "V0.json"),
                    help="json du modèle (Simulations/<modele>/json/V0.json)")
    ap.add_argument("--jit", action="store_true",
                    help="simulation par le backend JIT numba (gain ~x100, "
                         "résultats identiques à ~1e-5 près)")
    ap.add_argument("--no-graph", action="store_true")
    args = ap.parse_args()

    outdir = args.outdir or os.path.dirname(os.path.abspath(args.csv))
    os.makedirs(outdir, exist_ok=True)

    row = find_in_csv(args.csv, args.num) if args.csv else None
    if row:
        print(f"csv  : run {args.num} err={row['err']} varmse={row['varmse']} "
              f"ampl={row['amplitude']}° speed={row['max_speed']}°/s")

    d = json.load(open(args.result))
    # structure all_runs (CMA/rGEP/seeds récents) avec fallback family (anciens)
    fam = d.get("all_runs", d.get("family"))
    if fam is None:
        raise SystemExit("ni 'all_runs' ni 'family' dans " + args.result)
    # recherche par sim_nb s'il existe, sinon par index
    entry = next((f for f in fam
                  if f.get("sim_nb") == args.num), None) or \
            (fam[args.num] if isinstance(args.num, int) and 0 <= args.num < len(fam)
             else None)
    if entry is None:
        raise SystemExit(f"run {args.num} introuvable (ni par sim_nb ni par index)")
    b = entry["bhv"]
    print(f"json: err={entry['err']:.3f} varmse={entry['varmse']:.3f} "
          f"coactP={entry['coactP']:.3f} ampl={b['amplitude']:.1f}° "
          f"speed={b['max_speed']:.0f}°/s")

    # simulation avec collecte de TOUS les neurones
    if args.jit:
        import jit_backend as jb
        b0 = gpb.PyBackend(args.model)
        st_ = jb.extract(b0, params=entry["params"])
        traj = jb.run_jit(st_, collect_every=1)   # collecte à CHAQUE pas
        print("simulation JIT terminée (collecte 100 kHz)")
    else:
        backend = gpb.PyBackend(args.model)
        backend.set_params(entry["params"])
        traj = backend.run(collect_all_neurons=True)
        print("simulation terminée")

    # rééchantillonnage à pas fixe
    t = traj["time"]
    dt_sim = t[1] - t[0]
    step = max(1, int(round((args.pas_ms / 1000.0) / dt_sim)))
    idx = np.arange(0, len(t), step)
    print(f"sauvegarde: {len(idx)} lignes (pas {step*dt_sim*1000:.1f} ms)")

    num_str = f"{args.num:02d}"
    out_csv = os.path.join(outdir, f"GEPChart{num_str}.csv")

    # ordre d'écriture: neurones par groupes, puis muscles et angle
    all_names = sorted(traj["vm_all"].keys())
    ordered = sum(GROUPS.values(), []) + \
        [n for n in all_names if n not in sum(GROUPS.values(), [])]
    ordered = [n for n in ordered if n in traj["vm_all"]]

    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["Time_ms"] + [f"Vm_{n}" for n in ordered] +
                   ["Angle_deg", "T_FlxMuscle_N", "T_ExtMuscle_N"])
        for i in idx:
            w.writerow([f"{t[i]*1000:.1f}"] +
                       [f"{traj['vm_all'][n][i]:.4f}" for n in ordered] +
                       [f"{traj['angle_deg'][i]:.3f}",
                        f"{traj['muscles']['FlxMuscle'][i]:.4f}",
                        f"{traj['muscles']['ExtMuscle'][i]:.4f}"])
    print("csv :", out_csv, f"({len(idx)} lignes x {len(ordered)} neurones)")

    if args.no_graph:
        return

    # ------------------ graphe multi-panneaux ----------------------------
    # groupes présents réellement dans vm_all (les spindles sont des organes,
    # pas des neurones -> groupe absent si vide)
    present = {g: [n for n in members if n in traj["vm_all"]]
               for g, members in GROUPS.items()}
    present = {g: m for g, m in present.items() if m}
    groups = list(present.items())
    n_groups = len(groups) + 1          # + mécanique
    fig, axes = plt.subplots(n_groups, 1,
                             figsize=(14, 2.1 * n_groups), sharex=True)
    tt = t[idx]
    for ax, (gname, members) in zip(axes, groups):
        for n in members:
            ax.plot(tt, traj["vm_all"][n][idx], lw=0.8, label=n)
        ax.set_ylabel(f"{gname}\nVm (mV)", fontsize=8)
        # PAS d'offset d'axe (Daniel 6 nov) : un « -0.010 » au-dessus d'un
        # offset -6.999e1 ressemble a un Vm ~ 0 mV (tres actif) alors que la
        # valeur reelle est -70.00 mV (silencieux).
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        ax.legend(loc="upper right", fontsize=6, ncol=2)
        ax.grid(alpha=0.3)
        if gname.startswith("Spindle"):
            ax.axvspan(0, 5.0, alpha=0.08, color="gray")   # SET période
    # panneau mécanique
    axm = axes[-1]
    axm.plot(tt, traj["angle_deg"][idx], "k-", lw=1.2, label="angle (°)")
    axm.plot(tt, traj["muscles"]["FlxMuscle"][idx], "r-", lw=0.8,
             label="T fléchisseur (N)")
    axm.plot(tt, traj["muscles"]["ExtMuscle"][idx], "b-", lw=0.8,
             label="T extenseur (N)")
    axm.set_ylabel("mécanique", fontsize=8)
    axm.legend(loc="upper right", fontsize=7)
    axm.grid(alpha=0.3)
    axm.set_xlabel("temps (s)")
    fig.suptitle(
        f"run {args.num} — err={entry['err']:.2f} varmse={entry['varmse']:.3f} "
        f"ampl={b['amplitude']:.1f}° speed={b['max_speed']:.0f}°/s — "
        f"backend {'JIT' if args.jit else 'RÉFÉRENCE'}", fontsize=11)
    fig.tight_layout()
    out_png = os.path.join(outdir, f"GEPChart{num_str}.png")
    fig.savefig(out_png, dpi=120)
    print("graphe :", out_png)


if __name__ == "__main__":
    main()
