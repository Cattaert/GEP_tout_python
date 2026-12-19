#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""carte_comportements.py — Construire la CARTE DES COMPORTEMENTS d'un rGEP
(paramétrable : le fichier result.json en entrée — Daniel 26 nov).

Usage Spyder :
  import carte_comportements as cc
  cc.main()                                        # le dialog de choix du json
  cc.main(json_result=r"...\rgep_1000_span1_10mecanismes.json")
  cc.main(json_result=r"...", out_png=r"...\carte.png", mode="densite")
  # afficher=True par défaut : le PNG s'ouvre dans Photos (Windows), AUCUNE
  # fenêtre matplotlib ni fenêtre Tk résiduelle (le fix 30 nov).

Usage console :
  python carte_comportements.py --json "...result.json" [--out "...png"]
        [--mode scatter|densite|les2] [--err-thr 1.0] [--ampl-min 10]

La carte : amplitude × vmax, la couleur = la durée (scatter) ou la densité
(hist2d pour les familles denses qui s'empilent), + la meilleure graine
marquée, + le titre complet (le nombre de valides, les gammes).
"""
import sys, os, json, argparse
from datetime import datetime

import numpy as np
import matplotlib
if os.name != "nt":                       # Windows: le backend interactif natif
    matplotlib.use("Agg")                 # Linux/serveur: le savefig seul

# au-delà de ce nombre de graines, les losanges ne s'affichent plus par défaut
# (en repartant d'un rGEP précédent, les « graines » recouvrent les points,
# Daniel 18 déc)
GRAINES_SEUIL = 20
import matplotlib.pyplot as plt


def charge_famille(json_result, err_thr=1.0, ampl_min=10.0):
    """Charger le result.json et retourner (les valides, la graine bhv ou None).

    La graine : le dict d["seed"] (les params) est cherché parmi les runs
    évalués (le 1er run d'un rGEP = la graine à l'identique) -> son bhv
    (amplitude, vmax) sert au losange d'origine sur la carte.
    """
    d = json.load(open(json_result))
    runs = d.get("all_runs", [])
    valides = [r for r in runs
               if r.get("err", 1e9) < err_thr
               and r.get("bhv", {}).get("amplitude", 0) > ampl_min]
    print(f"{os.path.basename(json_result)}: {len(runs)} runs, "
          f"{len(valides)} valides (err<{err_thr}, ampl>{ampl_min})")
    # la graine d'origine (le losange de la carte — la demande Daniel 1er déc)
    graine_bhv = None
    seed_params = d.get("seed")
    if isinstance(seed_params, dict):
        def _kp(p):
            return json.dumps(p, sort_keys=True)
        ks = _kp(seed_params)
        for r in runs:
            if r.get("params") and _kp(r["params"]) == ks:
                graine_bhv = r["bhv"]
                break
    # les graines d'un rGEP multi : les runs évalués EN PREMIER (les seeds sont
    # toujours évalués avant les extensions — le log « seeds évalués: N/N »).
    # Le json du rGEP ne stocke pas N : on le déduit du champ seeds_nb s'il
    # existe (rgep_python le stocke désormais), sinon on ne marque que la
    # graine d'origine d["seed"].
    graines_bhv = None
    seeds_nb = d.get("seeds_nb")
    if seeds_nb and isinstance(seeds_nb, int) and seeds_nb > 1:
        gr = [r.get("bhv") for r in runs[:seeds_nb]
              if r.get("bhv", {}).get("amplitude") is not None]
        if len(gr) > 1:
            graines_bhv = gr
    return valides, graine_bhv, graines_bhv


def carte(valides, out_png=None, mode="les2", titre_source="", afficher=False,
          graine_bhv=None, graines_bhv=None, afficher_graines=None):
    """La carte: scatter (la couleur = err) et/ou densité (hist2d).
    graine_bhv : le bhv de LA graine d'origine -> le losange orange (le retour
    des anciennes versions, la demande Daniel 1er déc).
    graines_bhv : une LISTE de bhv (les graines d'un rGEP multi-graines) ->
    un losange orange par graine (la demande Daniel 17 déc).
    afficher_graines : forcer l'affichage (True) ou le masquage (False) des
    losanges ; None (défaut) = automatique — masqués quand ils sont nombreux
    (> GRAINES_SEUIL : en repartant d'un rGEP précédent, les « graines »
    recouvrent les points, Daniel 18 déc)."""
    if not valides:
        print("AUCUN comportement valide à cartographier.")
        return None
    amps = np.array([r["bhv"]["amplitude"] for r in valides])
    vms = np.array([r["bhv"]["max_speed"] for r in valides])
    durs = np.array([r["bhv"]["duration"] for r in valides])
    errs = np.array([r["err"] for r in valides])

    best = min(valides, key=lambda r: r["err"])
    b_amp = best["bhv"]["amplitude"]
    b_vmax = best["bhv"]["max_speed"]

    if mode == "scatter":
        fig, axes = plt.subplots(1, 1, figsize=(9, 6.5))
        axes = [axes]
    elif mode == "densite":
        fig, axes = plt.subplots(1, 1, figsize=(9, 6.5))
        axes = [axes]
    else:   # les2
        fig, axes = plt.subplots(1, 2, figsize=(15, 6.2))

    sous_titre = (f"{len(valides)} comportements valides — "
                  f"amplitudes {amps.min():.1f}–{amps.max():.1f}°, "
                  f"vmax {vms.min():.0f}–{vms.max():.0f}°/s, "
                  f"durées {durs.min():.2f}–{durs.max():.2f} s")
    fig.suptitle((titre_source + "\n" if titre_source else "") + sous_titre,
                 fontsize=10)

    # le scatter: la couleur = err (la demande Daniel 30 nov : à la place de la durée)
    if mode in ("scatter", "les2"):
        ax = axes[0]
        # 'viridis_r' : le JAUNE = err faible (les meilleurs comportements
        # repérables immédiatement), le violet foncé = err élevé
        sc = ax.scatter(amps, vms, c=errs, cmap="viridis_r", s=22, alpha=0.7)
        plt.colorbar(sc, ax=ax, label="err (le jaune = le mieux)")
        ax.plot(b_amp, b_vmax, "*", color="blue", markersize=16,
                markeredgecolor="k", label=f"best err={best['err']:.4f}")
        afficher_les = (afficher_graines if afficher_graines is not None
                        else len(graines_bhv or []) <= GRAINES_SEUIL)
        if graines_bhv and afficher_les:
            # LES LOSANGES des graines d'origine (rGEP multi-graines,
            # la demande Daniel 17 déc) : un losange orange par graine —
            # masqués quand ils sont nombreux (la reprise d'un rGEP précédent,
            # Daniel 18 déc : ils recouvrent les points)
            for gb in graines_bhv:
                if gb and gb.get("amplitude") is not None:
                    ax.plot(gb["amplitude"], gb["max_speed"], "D",
                            color="orange", markersize=9,
                            markeredgecolor="k")
            ax.plot([], [], "D", color="orange", markersize=9,
                    markeredgecolor="k",
                    label=f"les graines ({len(graines_bhv)})")
        elif graine_bhv and afficher_graines is not False:
            # LE LOSANGE d'origine (les anciennes versions): la graine du rGEP
            ax.plot(graine_bhv["amplitude"], graine_bhv["max_speed"], "D",
                    color="orange", markersize=9, markeredgecolor="k",
                    label=f"la graine ({graine_bhv['amplitude']:.2f}°, "
                          f"{graine_bhv['max_speed']:.0f}°/s)")
        ax.legend(loc="upper right", fontsize=8)
        ax.set_xlabel("Amplitude (°)"); ax.set_ylabel("vmax (°/s)")
        ax.set_title("Amplitude × vmax, couleur = err")
        ax.grid(alpha=0.3)

    # la densité: hist2d (pour les familles denses qui s'empilent)
    if mode in ("densite", "les2"):
        ax = axes[-1]
        # le fond GRIS (fix Daniel 30 nov : le 'hot' sur fond noir rendait les
        # zones vides illisibles) : la colormap 'hot' tronquée à 0,8 (le blanc
        # exclu) + le set_bad gris pour les cellules vides -> toutes les
        # couleurs de hot restent visibles sur le gris
        _cmap = matplotlib.colormaps["hot"].copy()
        _cmap.set_bad(color="0.25")            # les cellules vides = gris clair
        # l'échelle LIMITÉE 1-500 (Daniel 19 déc : quelques cellules dépassent
        # 5000 et écrasent tout le reste) + les cellules > 500 en BLANC
        _cmap.set_over(color="white")
        h = ax.hist2d(amps, vms, bins=[30, 30], cmap=_cmap, cmin=1,
                      vmin=1, vmax=500)

        cb = plt.colorbar(h[3], ax=ax, label="nombre de comportements")
        cb.extendrect = True
        ax.set_facecolor("0.25")               # le fond de l'axe en gris foncé
        ax.plot(b_amp, b_vmax, "*", color="cyan", markersize=16,
                markeredgecolor="k")
        # les losanges des graines ne sont PAS reportés sur la densité
        # (Daniel 17 déc : inutile, la densité se lit seule)
        ax.set_xlabel("Amplitude (°)"); ax.set_ylabel("vmax (°/s)")
        ax.set_title(f"Densité amplitude × vmax ({len(valides)} points)")

    # les MÊMES étendues x/y pour les 2 panneaux (la demande Daniel 30 nov) :
    # la comparaison directe scatter <-> densité sans changement d'échelle
    if len(axes) > 1:
        x0 = min(amps.min(), axes[0].get_xlim()[0]); x1 = max(amps.max(), axes[0].get_xlim()[1])
        y0 = min(vms.min(), axes[0].get_ylim()[0]); y1 = max(vms.max(), axes[0].get_ylim()[1])
        mx = (x1 - x0) * 0.04; my = (y1 - y0) * 0.04
        for ax in axes:
            ax.set_xlim(x0 - mx, x1 + mx)
            ax.set_ylim(y0 - my, y1 + my)

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    if out_png:
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        fig.savefig(out_png, dpi=110)
        print("PNG:", out_png)
    plt.close(fig)                       # PAS de fenêtre matplotlib résiduelle
    if afficher and os.name == "nt":
        os.startfile(out_png)            # Photos de Windows
    return out_png


def _dialog_fichier():
    """Le dialog de choix du result.json — SANS fenêtre Tk fantôme.

    Sur Windows : le dialog natif via ctypes (comdlg32) — aucun Tk, donc
    aucune petite fenêtre résiduelle (le bug constaté par Daniel, 30 nov).
    Ailleurs : le dialog Tk avec une création/destroy propre.
    """
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        buf = ctypes.create_unicode_buffer(260)
        ofn = wintypes.OPENFILENAMEW()
        ofn.lStructSize = ctypes.sizeof(ofn)
        ofn.hwndOwner = None
        ofn.lpstrFilter = "JSON (*.json)\0*.json\0Tous les fichiers\0*.*\0"
        ofn.lpstrFile = buf
        ofn.nMaxFile = 260
        ofn.lpstrTitle = "Choisir le fichier result.json du rGEP"
        ofn.Flags = 0x00080000 | 0x00000800   # OFN_EXPLORER | OFN_FILEMUSTEXIST
        if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
            return buf.value
        return ""
    # les autres plateformes : le dialog Tk propre (withdraw + update + destroy)
    import tkinter as tk
    from tkinter import filedialog
    rac = tk.Tk(); rac.withdraw()
    try:
        rac.update_idletasks()
        res = filedialog.askopenfilename(
            title="Choisir le fichier result.json du rGEP",
            filetypes=[("JSON", "*.json")])
    finally:
        rac.destroy()
    return res


def main(json_result=None, out_png=None, mode="les2", err_thr=1.0,
         ampl_min=10.0, titre_source="", afficher=True, afficher_graines=None):
    """Le point d'entrée : le dialog si json_result est absent, sinon direct."""
    if json_result is None:
        json_result = _dialog_fichier()
        if not json_result:
            print("aucun fichier choisi")
            return
    valides, graine_bhv, graines_bhv = charge_famille(json_result, err_thr, ampl_min)
    if out_png is None:
        out_png = os.path.splitext(json_result)[0] + "_carte_comportements.png"
    # CONVENTION 6.4 RÉVISÉE (Daniel 15 déc) : le fichier s'appelle
    # result.json et porte le champ run_dir (+ model) — le titre lit ces
    # champs au format « run_dir/model » (l'ordre Daniel 17 déc) ;
    # fallback : le nom du répertoire parent, puis le nom du fichier.
    titre = ""
    try:
        d = json.load(open(json_result))
        run_dir = d.get("run_dir", "")
        model = d.get("model", "")
        if run_dir and model:
            titre = f"{run_dir}/{model}"
        elif run_dir:
            titre = run_dir
        elif model:
            titre = model
    except Exception:
        pass
    if not titre:
        titre = os.path.basename(os.path.dirname(os.path.abspath(json_result)))
    carte(valides, out_png=out_png, mode=mode,
          titre_source=titre, afficher=afficher, graine_bhv=graine_bhv,
          graines_bhv=graines_bhv, afficher_graines=afficher_graines)
    return out_png


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="La carte des comportements d'un rGEP (paramétrable)")
    ap.add_argument("--json", required=True,
                    help="le fichier result.json du rGEP")
    ap.add_argument("--out", default=None,
                    help="le PNG de sortie (défaut: <json>_carte_comportements.png)")
    ap.add_argument("--mode", default="les2", choices=["scatter", "densite", "les2"],
                    help="scatter / densite (hist2d) / les2 (défaut)")
    ap.add_argument("--err-thr", type=float, default=1.0,
                    help="le seuil de validité (défaut 1.0)")
    ap.add_argument("--ampl-min", type=float, default=10.0,
                    help="l'amplitude minimale (défaut 20° — exclut les morts)")
    ap.add_argument("--afficher", action="store_true",
                    help="ouvrir le PNG après la création (Windows)")
    a = ap.parse_args()
    ag = {"oui": True, "non": False, "auto": None}[a.graines]
    main(json_result=a.json, out_png=a.out, mode=a.mode,
         err_thr=a.err_thr, ampl_min=a.ampl_min, afficher=a.afficher,
         afficher_graines=ag)
