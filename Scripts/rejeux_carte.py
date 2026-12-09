#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rejeux_carte.py — Sélection des comportements SUR LA CARTE, puis rejeu de
chacun avec les courbes choisies (comme « choisir courbes » d'explore_traj).

Principe :
  1. la carte des comportements (amplitude, vmax) s'affiche dans une fenêtre
     TKINTER NATIVE (canvas matplotlib embarqué) : un CLIC sur un point le
     sélectionne (cercle rouge), un nouveau clic le désélectionne ;
  2. le bouton « Terminer » valide la sélection ;
  3. la fenêtre « courbes à tracer » (celle d'explore_traj : groupes +
     courbes individuelles) est proposée UNE FOIS pour tous les rejeux ;
  4. chaque comportement sélectionné est REJOUÉ (JIT, modèle déduit du
     result.json) puis :
       - le graphe des courbes choisies est sauvé en PNG
         (traj_sim<sim_nb>.png, ouvert dans Photos) ;
       - le traj complet est sauvé en .npz (chart<sim_nb>.npz) ;
  5. la liste des sim_nb sélectionnés est sauvée (selection_carte.json).

Usage Spyder :
  import rejeux_carte as rc
  rc.main()                      # -> dialog fichier + carte interactive
  rc.main(json_result=r"...\rGEP_...\result.json")
  # ou par étapes :
  sim_nbs = rc.choisir_sur_carte(json_result)
  rc.rejouer_selection(json_result, sim_nbs, courbes=None)  # courbes=None -> dialog

NOTE backend (le 4 déc) : la carte vit dans une fenêtre tkinter native avec un
canvas FigureCanvasTkAgg embarqué — PAS de plt.show(), donc aucun problème de
backend pyplot (Agg verrouillé, fenêtre « Figure 1 » fantôme…). Le dessin
matplotlib est le même, seule la fenêtre change.
"""
import sys, os, json, argparse

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import numpy as np
import matplotlib
matplotlib.use("Agg")                  # pyplot reste non-interactif (PNG only)
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

import explore_traj as et
import carte_comportements_param as ccp

# err et amplitude min pour apparaître sur la carte (les VALIDES seulement)
ERR_THR = 1.0
AMPL_MIN = 0.0


# ---------------------------------------------------------------------------
# La carte interactive (fenêtre tkinter native)
# ---------------------------------------------------------------------------

def _charge_valides(json_result, err_thr=ERR_THR, ampl_min=AMPL_MIN):
    """Les runs valides (err<err_thr, ok, amplitude>ampl_min) du result.json."""
    d = json.load(open(json_result))
    runs = d.get("all_runs", [])
    valides = [r for r in runs
               if r.get("err", 1e9) < err_thr
               and r.get("bhv", {}).get("ok")
               and r.get("bhv", {}).get("amplitude", 0) > ampl_min]
    print(f"{os.path.basename(json_result)}: {len(runs)} runs, "
          f"{len(valides)} valides affichables")
    # la graine d'origine (le losange) : le dict d["seed"] retrouvé parmi les runs
    graine_bhv = None
    seed_params = d.get("seed")
    if isinstance(seed_params, dict):
        ks = json.dumps(seed_params, sort_keys=True)
        for r in runs:
            if r.get("params") and json.dumps(r["params"], sort_keys=True) == ks:
                graine_bhv = r.get("bhv")
                break
    return valides, graine_bhv


def choisir_sur_carte(json_result, err_thr=ERR_THR, ampl_min=AMPL_MIN,
                      titre=None, taille=(1050, 800)):
    """La carte interactive dans une fenêtre tkinter : clic = sélection.

    Retourne la liste des sim_nb sélectionnés (ordre croissant).
    Bouton « Terminer » : valider. Touche 'c' sur la carte : tout effacer.
    (Fenêtre tkinter native + FigureCanvasTkAgg : PAS de plt.show(), donc
    aucun piège de backend pyplot — le fix des fenêtres fantômes de Daniel.)
    """
    valides, graine_bhv = _charge_valides(json_result, err_thr, ampl_min)
    if not valides:
        print("aucun comportement valide à afficher")
        return []

    import tkinter as tk
    from tkinter import messagebox
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

    amps = np.array([r["bhv"]["amplitude"] for r in valides])
    vmax = np.array([r["bhv"]["max_speed"] for r in valides])
    errs = np.array([r["err"] for r in valides])

    root = tk.Tk()
    root.title("choisir les comportements à rejouer")
    root.geometry(f"{taille[0]}x{taille[1]}")

    # ---- la figure matplotlib (canvas embarqué) ----
    fig = Figure(figsize=(9.5, 7.0), dpi=100)
    ax = fig.add_subplot(111)
    fig.patch.set_facecolor("0.25")          # le fond gris foncé (Daniel 1 déc)
    ax.set_facecolor("0.25")
    sc = ax.scatter(amps, vmax, c=errs, cmap="viridis_r", s=14,
                    picker=5, zorder=2)      # le jaune = le mieux (err faible)
    if graine_bhv and graine_bhv.get("amplitude"):
        ax.scatter([graine_bhv["amplitude"]], [graine_bhv["max_speed"]],
                   marker="D", s=140, facecolors="none", edgecolors="w",
                   linewidths=1.6, zorder=4, label="graine d'origine")
    # la surbrillance de la sélection (cercles rouges)
    hl, = ax.plot([], [], "o", ms=13, mfc="none", mec="red", mew=1.8,
                  ls="none", zorder=3)

    ax.set_xlabel("amplitude (°)", color="w", fontsize=11)
    ax.set_ylabel("vitesse max (°/s)", color="w", fontsize=11)
    ax.tick_params(colors="w")
    for s in ax.spines.values():
        s.set_color("0.7")
    ax.grid(alpha=.25, color="0.6")
    cb = fig.colorbar(sc, ax=ax)
    cb.set_label("err", color="w")
    cb.ax.tick_params(colors="w")
    if graine_bhv:
        ax.legend(loc="lower right", facecolor="0.25", labelcolor="w")
    titre = titre or os.path.basename(json_result)
    ax.set_title(f"{titre}\nclic = sélectionner/désélectionner — "
                 f"'c' = effacer", color="w", fontsize=10)

    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=1)

    sel = set()                                # les indices sélectionnés
    result = {"sim_nbs": None}

    def maj_highlight():
        if sel:
            hl.set_data(amps[sorted(sel)], vmax[sorted(sel)])
        else:
            hl.set_data([], [])
        ax.set_xlabel(f"amplitude (°) — {len(sel)} sélectionné(s)",
                      color="w", fontsize=11)
        canvas.draw_idle()

    def on_pick(event):
        for i in event.ind:
            if i in sel:
                sel.discard(i)
            else:
                sel.add(i)
        maj_highlight()

    def on_key(event):
        if event.key == "c":
            sel.clear()
            maj_highlight()

    def valider():
        if not sel:
            if not messagebox.askyesno(
                    "Aucune sélection",
                    "Aucun comportement sélectionné.\nTerminer quand même ?"):
                return
        result["sim_nbs"] = sorted(valides[i].get("sim_nb", i) for i in sel)
        root.destroy()

    canvas.mpl_connect("pick_event", on_pick)
    canvas.mpl_connect("key_press_event", on_key)

    # ---- la barre de boutons ----
    fr = tk.Frame(root)
    fr.pack(side=tk.BOTTOM, fill=tk.X)
    tk.Label(fr, text="clic gauche = choisir/déchoisir — 'c' = tout effacer",
             fg="gray40").pack(side=tk.LEFT, padx=10)
    tk.Button(fr, text="Terminer", command=valider, width=14,
              font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=10, pady=4)
    tk.Button(fr, text="Effacer", command=lambda: (sel.clear(),
                                                   maj_highlight()),
              width=10).pack(side=tk.RIGHT, padx=4, pady=4)

    canvas.draw_idle()
    root.mainloop()
    sim_nbs = result["sim_nbs"] or []
    print(f"sélection validée : {len(sim_nbs)} comportement(s)")
    return sim_nbs


# ---------------------------------------------------------------------------
# Le rejeu des sélectionnés
# ---------------------------------------------------------------------------

def _model_impose(json_result):
    """Le V0.json du modèle : DÉDUIT du chemin du result.json, et si la
    déduction échoue (result hors d'un arbre Simulations/<modèle>/GEP/) on
    DEMANDE le fichier — JAMAIS de fallback silencieux vers DEFAULT_MODEL
    (le piège historique : rejouer un run fv avec le modèle parent donne
    des courbes fausses sans erreur visible, Daniel 30 nov)."""
    m = et._deduire_model(json_result)
    if not os.path.exists(m) or os.path.abspath(m) == os.path.abspath(et.DEFAULT_MODEL):
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk(); root.withdraw()
        m = filedialog.askopenfilename(
            title="V0.json du modèle du result (la déduction a échoué)",
            initialdir=os.path.dirname(os.path.abspath(json_result)),
            filetypes=[("V0 json", "V0*.json"), ("json", "*.json")])
        root.destroy()
        if not m:
            raise SystemExit("modèle non fourni — rejeu annulé "
                             "(rejouer un run avec le mauvais modèle = "
                             "courbes fausses sans erreur visible)")
    return m


def rejouer_selection(json_result, sim_nbs, courbes=None, jit=True,
                      outdir=None, sauver_npz=True):
    """Rejoue chaque sim_nb sélectionné, trace les courbes, sauve PNG + npz.

    courbes=None : la fenêtre « courbes à tracer » d'explore_traj est
    proposée une seule fois (la même sélection pour tous les rejeux).
    outdir par défaut : <rGEP>/rejeux_carte/ (à côté du result.json).
    Retourne la liste des (sim_nb, png, npz).
    """
    if not sim_nbs:
        print("rien à rejouer")
        return []
    if courbes is None:
        courbes = et.choisir_courbes()
        if courbes is None:
            print("aucune courbe choisie — fin")
            return []
    if outdir is None:
        outdir = os.path.join(os.path.dirname(os.path.abspath(json_result)),
                              "rejeux_carte")
    os.makedirs(outdir, exist_ok=True)
    model = _model_impose(json_result)   # le V0 du modèle du run, JAMAIS d'autre
    faits = []
    for k, sn in enumerate(sim_nbs, 1):
        print(f"\n=== rejeu {k}/{len(sim_nbs)} : sim_nb {sn} ===")
        try:
            traj, meta = et.charge_run(json_result, sn, model, jit=jit)
        except SystemExit as exc:
            print(f"  sim_nb {sn} introuvable — passé")
            continue
        png = os.path.join(outdir, f"traj_sim{sn}.png")
        et.trace(traj, courbes, meta, out_png=png)   # ferme la fig + Photos (nt)
        npz = et.sauve_traj(traj, meta, outdir) if sauver_npz else None
        faits.append((sn, png, npz))
    # la liste de la sélection (le journal du choix)
    jsel = os.path.join(outdir, "selection_carte.json")
    json.dump({"json_result": os.path.abspath(json_result),
               "model": os.path.abspath(model),
               "courbes": courbes, "sim_nbs": list(sim_nbs),
               "rejoues": [f[0] for f in faits]},
              open(jsel, "w"), indent=1)
    print(f"\n{len(faits)} rejeu(x) dans {outdir}")
    print("sélection sauvée:", jsel)
    return faits


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(json_result=None, err_thr=ERR_THR, ampl_min=AMPL_MIN, courbes=None,
         jit=True, sauver_npz=True):
    if json_result is None:
        json_result = ccp._dialog_fichier()    # le dialog natif (pas de Tk ghost)
        if not json_result:
            print("aucun fichier choisi — fin")
            return []
    sim_nbs = choisir_sur_carte(json_result, err_thr, ampl_min)
    if not sim_nbs:
        print("aucun comportement sélectionné — fin")
        return []
    return rejouer_selection(json_result, sim_nbs, courbes=courbes,
                             jit=jit, sauver_npz=sauver_npz)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--json", help="le result.json (sinon dialog fichier)")
    ap.add_argument("--err-thr", type=float, default=ERR_THR)
    ap.add_argument("--ampl-min", type=float, default=AMPL_MIN)
    ap.add_argument("--no-npz", action="store_true",
                    help="ne pas sauver les .npz (PNG seuls)")
    ap.add_argument("--no-jit", action="store_true",
                    help="backend RÉFÉRENCE (plus lent)")
    a = ap.parse_args()
    main(json_result=a.json, err_thr=a.err_thr, ampl_min=a.ampl_min,
         jit=not a.no_jit, sauver_npz=not a.no_npz)
