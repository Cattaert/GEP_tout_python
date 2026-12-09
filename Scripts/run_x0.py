#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_x0.py — Rejoue une simulation depuis un x0 json (52 parametres) et produit:
  1. les metriques GEP completes (ok, err, CMA_err, varmse, coactP, amplitude...)
  2. un CSV (Time_ms + Vm de tous les neurones + Angle + Tensions)
  3. une figure groupee (angle seul, groupes Flx orange / Ext bleu, backend titre)
  4. optionnel: le traj complet en .npz

UsageSpyder:
  import run_x0 as rx
  rx.main()                                # x0 et model demandes par defaut
  rx.main(x0=r"...\\x0_v7_ok.json", jit=False)
  # ou programmatique:
  traj, meta = rx.charge_x0(r"...\\x0_v7_ok.json", model=r"...\\V0.json", jit=True)
  rx.trace(traj, meta, out_png=r"...\\ma_figure.png")

Le backend (REFERENCE ou JIT) est inscrit dans meta et dans le titre de la figure.
"""
import sys, os, json, csv
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = _HERE                      # le script vit dans Scripts/
_RACINE = os.path.normpath(os.path.join(_HERE, '..'))

import numpy as np
import os
import matplotlib
if os.name != "nt":                  # Windows (DELL): le backend interactif (les figures s'affichent);
    matplotlib.use("Agg")            # Linux/serveur: Agg (le savefig seul)
import matplotlib.pyplot as plt

# Les 12 groupes complets (27 traces) — meme nomenclature que explore_x0.py
# (le run_and_graph n'affiche que les groupes choisis: --groupes ou le dialog)
GROUPES_COMPLETS = [
    ('MN alpha',     ['Vm FlxAlpha', 'Vm ExtAlpha']),
    ('MN gamma',     ['Vm FlxGammaDyn', 'Vm ExtGammaDyn',
                      'Vm FlxGammaStat', 'Vm ExtGammaStat']),
    ('Int Ib',       ['Vm FlxIbInt', 'Vm ExtIbInt']),
    ('Int Ia',       ['Vm FlxIaInt', 'Vm ExtIaInt']),
    ('Renshaw',      ['Vm FlxRenshaw', 'Vm ExtRenshaw']),
    ('PN',           ['Vm FlxPn', 'Vm ExtPn']),
    ('PNPre',        ['Vm FlxPNPre', 'Vm ExtPNPre']),
    ('Afférents Ia', ['Vm FlxIa', 'Vm ExtIa']),
    ('Afférents Ib', ['Vm FlxIb', 'Vm ExtIb']),
    ('Spindles Ia',  ['Ia FlxSpindle', 'Ia ExtSpindle']),
    ('GTO Ib',       ['Ib GTO Flx', 'Ib GTO Ext']),
    ('Tensions',     ['T Fléchisseur', 'T Extenseur']),
]
GROUPES = dict(GROUPES_COMPLETS)     # compatibilite: le dict pour les lookups
DEFAUT_TRACES = {'angle', 'Vm FlxAlpha', 'Vm ExtAlpha', 'Vm FlxPn', 'Vm ExtPn',
                 'Vm FlxIa', 'Vm ExtIa', 'Vm FlxIb', 'Vm ExtIb',
                 'T Fléchisseur', 'T Extenseur'}
_SEL_MEMOIRE = {}   # la selection persiste entre les appels du dialog (Daniel 24 nov)

DEFAULT_X0 = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew_IaG5_pm5', 'GEP', 'x0_v7_ok.json')
DEFAULT_MODEL = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew_IaG5_pm5', 'json', 'V0.json')


def def_groupes():
    GROUPES = {  # ordre d'affichage des panneaux; angle est toujours seul
        'MN alpha':     ['Vm FlxAlpha', 'Vm ExtAlpha'],
        'PN':           ['Vm FlxPn', 'Vm ExtPn'],
        'Afférents Ia': ['Vm FlxIa', 'Vm ExtIa'],
        'Afférents Ib': ['Vm FlxIb', 'Vm ExtIb'],
        'Tensions':     ['T Fléchisseur', 'T Extenseur'],
    }
    return GROUPES


GROUPES = def_groupes()


def charge_x0(x0=DEFAULT_X0, model=DEFAULT_MODEL, jit=True):
    """Rejoue la simulation du x0 et retourne (traj, meta).

    jit=True  : backend numba (gain ~x100).
    jit=False : backend de reference numpy (plus lent, ~60-90 s/sim).
    """
    import gep_backend as gpb
    d = json.load(open(x0))
    params = d.get("params", d)          # accepte le format plat ou {"params": ...}
    if len(params) != 52:
        raise SystemExit(f"x0: {len(params)} parametres au lieu de 52 — verifier le fichier")
    if jit:
        import jit_backend as jb
        b0 = gpb.PyBackend(model)
        st = jb.extract(b0, params=params)
        traj = jb.run_jit(st, collect_every=1)
        backend = "JIT"
    else:
        b = gpb.PyBackend(model)
        b.set_params(dict(params))
        traj = b.run(collect_all_neurons=True)
        backend = "REFERENCE"
    meta = {"x0": os.path.abspath(x0), "model": os.path.abspath(model),
            "backend": backend, "params": params}
    return traj, meta


def metriques(traj):
    """Metriques GEP completes sur le traj."""
    import gep_metrics as gm
    opt = dict(gm.GEP_PARAMS)
    opt["xCoactPenality1"] = opt["xCoactPenality2"] = 100.0
    res = gm.getbehavElts(traj, opt)
    return res


def sauve_csv(traj, out_csv, pas_ms=10.0):
    """CSV: Time_ms + Vm de tous les neurones + Angle + Tensions."""
    t = np.asarray(traj["time"])
    dt = t[1] - t[0]
    step = max(1, int(round((pas_ms / 1000.0) / dt)))
    idx = np.arange(0, len(t), step)
    noms = sorted(traj["vm_all"].keys())
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["Time_ms"] + [f"Vm_{n}" for n in noms] +
                   ["Angle_deg", "T_FlxMuscle_N", "T_ExtMuscle_N"])
        for i in idx:
            w.writerow([f"{t[i]*1000:.1f}"] +
                       [f"{traj['vm_all'][n][i]:.4f}" for n in noms] +
                       [f"{traj['angle_deg'][i]:.4f}",
                        f"{traj['muscles']['FlxMuscle'][i]:.4f}",
                        f"{traj['muscles']['ExtMuscle'][i]:.4f}"])
    return len(idx)


def sauve_npz(traj, meta, out_npz):
    """Traj complet en npz (meme format que explore_traj.sauve_traj)."""
    arrays = {"time": traj["time"],
              "angle": traj["angle"], "angle_deg": traj["angle_deg"]}
    for n_name, arr in traj["vm_all"].items():
        arrays[f"vm_all/{n_name}"] = arr
    arrays["ia/FlxSpindle"] = traj["ia"]["FlxSpindle"]
    arrays["ia/ExtSpindle"] = traj["ia"]["ExtSpindle"]
    arrays["ib/Flx"] = traj["ib"]["Flx"]
    arrays["ib/Ext"] = traj["ib"]["Ext"]
    arrays["muscles/FlxMuscle"] = traj["muscles"]["FlxMuscle"]
    arrays["muscles/ExtMuscle"] = traj["muscles"]["ExtMuscle"]
    np.savez_compressed(out_npz, _meta_json=json.dumps(
        {k: v for k, v in meta.items() if k != "params"}), **arrays)


def trace(traj, meta, res=None, out_png=None, pas_ms=10.0,
          groupes=None, traces=None, afficher=False):
    """Figure groupee: angle seul + un panneau par groupe (Flx orange, Ext bleu).
    groupes : liste de noms de groupes a afficher (None = les 5 de base)
    traces  : ensemble des noms de traces (None = angle + les groupes choisis)"""
    t = np.asarray(traj["time"])
    dt = t[1] - t[0]
    step = max(1, int(round((pas_ms / 1000.0) / dt)))
    idx = np.arange(0, len(t), step)
    tt = t[idx]

    def courbe(section, nom):
        # le mapping complet nom -> section (les 27 traces: Daniel 24 nov)
        if nom == "angle":
            y = traj["angle_deg"]
        elif nom.startswith("Vm "):
            y = traj["vm_all"][nom[3:]]
        elif nom == "T Fléchisseur":
            y = traj["muscles"]["FlxMuscle"]
        elif nom == "T Extenseur":
            y = traj["muscles"]["ExtMuscle"]
        elif nom.startswith("Ia "):
            y = traj["ia"][nom[3:]]
        elif nom.startswith("Ib GTO "):
            y = traj["ib"][nom[7:]]
        elif nom.startswith("Ib "):
            y = traj["ib"][nom[3:]]
        else:
            y = traj[section][nom]
        return np.asarray(y)[idx]

    def couleur(nom):
        if 'Flx' in nom or 'Flé' in nom:
            return 'tab:orange'
        if 'Ext' in nom:
            return 'tab:blue'
        return 'k'

    if traces is not None:
        # les groupes deduits des traces cochees (sinon les groupes hors du
        # defaut disparaitraient: le bug du dialog Daniel 24 nov)
        groupes_choisis = {g for g, membres in GROUPES_COMPLETS
                           if any(m in traces for m in membres)}
    else:
        groupes_choisis = set(groupes) if groupes else {
            'MN alpha', 'PN', 'Afférents Ia', 'Afférents Ib', 'Tensions'}
    panneaux = []
    if traces is None or 'angle' in traces:
        panneaux.append(('angle', ['angle']))
    for g, membres in GROUPES_COMPLETS:
        if g in groupes_choisis:
            membres_f = [m for m in membres
                         if traces is None or m in traces]
            if membres_f:
                panneaux.append((g, membres_f))

    n = len(panneaux)
    ncol = 2 if n > 1 else 1
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(7 * ncol, 3.4 * nrow),
                             squeeze=False, sharex=True)
    for k, (titre, membres) in enumerate(panneaux):
        ax = axes[k // ncol][k % ncol]
        unite = ''
        for nom in membres:
            if nom == 'angle':
                y = courbe('angle_deg', 'angle')
                unite = '°'
            else:
                section = 'vm_all' if nom.startswith('Vm ') else 'muscles'
                base = nom.replace('Vm ', '').replace('T ', '')
                cle = {'T Fléchisseur': 'FlxMuscle', 'T Extenseur': 'ExtMuscle'}.get(nom, base)
                y = courbe(section, cle)
                if nom.startswith('Vm '):
                    unite = 'mV'
                elif nom.startswith('T ') or 'GTO' in nom:
                    unite = 'N'
                elif nom.startswith(('Ia ', 'Ib ')):
                    unite = 'pps'
                else:
                    unite = ''
            ax.plot(tt, y, lw=0.9, color=couleur(nom), label=nom)
        ax.set_title(titre, fontsize=10)
        ax.set_ylabel(unite, fontsize=9)
        # pas d'offset d'axe (Daniel 6 nov): evite le « -0.010 » trompeur
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        if len(membres) > 1:
            ax.legend(loc='lower right', fontsize=8)
        ax.grid(alpha=.3)
        ax.axvline(5.0, color="gray", ls="--", lw=0.7)
    for ax in axes[-1]:
        ax.set_xlabel('t (s)')

    backend = meta.get("backend", "?")
    if res:
        fig.suptitle(f"x0 {os.path.basename(meta.get('x0', '?'))} — backend {backend} — "
                     f"ok={res['ok']} err={res['err']:.2f} CMA_err={res['CMA_err']:.1f} "
                     f"varmse={res['varmse']:.2f} coactP={res['coactpenality']:.2f} — "
                     f"ampl={res['endangle']:.1f}° vmax={res['max_speed']:.1f}°/s",
                     fontsize=10)
    else:
        fig.suptitle(f"x0 {os.path.basename(meta.get('x0', '?'))} — backend {backend}",
                     fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    if out_png:
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        fig.savefig(out_png, dpi=110)
        print("PNG:", out_png)
        if afficher and os.name == "nt":
            os.startfile(out_png)   # l ouverture dans le visualiseur Windows:
    plt.close(fig)                  # la figure fermee: pas d accumulation en memoire
    return fig                      # independante, fermee quand tu veux, le script continue


def main(x0=DEFAULT_X0, model=DEFAULT_MODEL, outdir=None, jit=False,
         pas_ms=10.0, npz=False, groupes=None, traces=None, dialog=False,
         afficher=False):
    """Rejoue le x0: metriques + CSV + figure (+ npz si npz=True).
    outdir par defaut: <model>/GEP/x0_runs/ (incremente si le fichier existe)."""
    traj, meta = charge_x0(x0, model, jit=jit)
    res = metriques(traj)
    b = res
    print(f"ok={b['ok']} | err={b['err']:.2f} CMA_err={b['CMA_err']:.2f} "
          f"varmse={b['varmse']:.3f} coactP={b['coactpenality']:.3f}")
    print(f"ampl={b['endangle']:.1f} deg vmax={b['max_speed']:.1f} deg/s "
          f"duree={b['duration']:.2f}s endMvt2T={b['endMvt2T']:.2f}s")
    print("penalites:", {k: round(v, 2) for k, v in b['otherpenality'].items()})

    if outdir is None:
        outdir = os.path.join(os.path.dirname(os.path.dirname(meta["model"])),
                              "GEP", "x0_runs")
    os.makedirs(outdir, exist_ok=True)
    nom = os.path.splitext(os.path.basename(x0))[0] + "_" + meta["backend"].lower()

    def _increment(chemin, ext):
        base = os.path.join(chemin, nom)
        out = base + ext
        n = 1
        while os.path.exists(out):
            out = f"{base}_{n}{ext}"
            n += 1
        return out

    out_csv = _increment(outdir, ".csv")
    n_lignes = sauve_csv(traj, out_csv, pas_ms)
    print("CSV:", out_csv, f"({n_lignes} lignes)")

    out_png = _increment(outdir, ".png")
    trace(traj, meta, res, out_png=out_png, pas_ms=pas_ms,
          groupes=groupes, traces=traces, afficher=afficher)

    if npz:
        out_npz = _increment(outdir, ".npz")
        sauve_npz(traj, meta, out_npz)
        print("NPZ:", out_npz)
    return traj, meta, res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Rejoue un x0: metriques + CSV + figure")
    ap.add_argument("--x0", default=DEFAULT_X0, help="json du x0 (52 params, plat ou {'params':...})")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="json du modele V0")
    ap.add_argument("--outdir", default=None, help="dossier de sortie (defaut <model>/GEP/x0_runs)")
    ap.add_argument("--jit", action="store_true", help="backend JIT numba (rapide)")
    ap.add_argument("--pas-ms", type=float, default=10.0)
    ap.add_argument("--npz", action="store_true", help="sauve aussi le traj complet en npz")
    ap.add_argument("--groupes", default=None,
                    help="groupes a afficher, separes par virgule (defaut: MN alpha,PN,Afferents Ia,Afferents Ib,Tensions)")
    ap.add_argument("--traces", default=None,
                    help="traces exactes a afficher, separees par virgule (priorite sur --groupes)")
    ap.add_argument("--dialog", action="store_true",
                    help="dialog de selection des traces (comme explore_x0)")
    ap.add_argument("--afficher", action="store_true",
                    help="afficher la fenetre de la figure apres le savefig (Windows)")
    args = ap.parse_args()
    groupes = [g.strip() for g in args.groupes.split(",")] if args.groupes else None
    traces = set(t.strip() for t in args.traces.split(",")) if args.traces else None
    if args.dialog:
        # le dialog du explore_x0: la selection avant le run
        import tkinter as tk
        from tkinter import ttk
        rac = tk.Tk(); rac.withdraw()
        sel = {}
        d = tk.Toplevel(rac); d.title("Traces a afficher"); d.geometry("460x640")
        cvs = tk.Canvas(d); sb = ttk.Scrollbar(d, orient="vertical", command=cvs.yview)
        inner = ttk.Frame(cvs)
        inner.bind("<Configure>", lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
        cvs.create_window((0, 0), window=inner, anchor="nw")
        cvs.configure(yscrollcommand=sb.set); cvs.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        for nom in ["angle"] + [m for _, mem in GROUPES_COMPLETS for m in mem]:
            sel[nom] = tk.BooleanVar(value=(nom in DEFAUT_TRACES))
        for nom in ["angle"] + [m for _, mem in GROUPES_COMPLETS for m in mem]:
            ttk.Checkbutton(inner, text=nom, variable=sel[nom]).pack(anchor="w", padx=8)
        def valider():
            d.destroy()
        ttk.Button(d, text="OK", command=valider).pack(pady=6)
        d.grab_set()
        rac.wait_window(d)   # bloquant jusqu a la fermeture; repetable a l infini
        traces = {n for n, v in sel.items() if v.get()}
        groupes = None
    main(x0=args.x0, model=args.model, outdir=args.outdir, jit=args.jit,
         pas_ms=args.pas_ms, npz=args.npz, groupes=groupes, traces=traces,
         dialog=False, afficher=args.afficher)
