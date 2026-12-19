#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""explore_x0.py — Explorateur interactif de parametres sur un x0.

Principe (Daniel 8 nov):
  1. charge un x0 json (52 parametres) et un modele V0
  2. liste les parametres avec leurs valeurs courantes
  3. on selectionne un parametre, on saisit une nouvelle valeur, "Appliquer"
  4. bouton RUN: simulation + metriques GEP + figure groupee (Flx orange/Ext bleu)
  5. on recommence avec d'autres valeurs... bouton Quitter pour arreter

Boutons: Appliquer / RUN / Restaurer x0 original / Sauver x0 (json incremente) /
         Sauver figure+CSV a chaque run (case) / Quitter.

Usage Spyder:
  import explore_x0 as ex
  ex.main()                      # x0_v7_ok sur mod52IaIbNew_IaG5_pm5 par defaut
  ex.main(x0=r"...\\x0.json", model=r"...\\V0.json", jit=False)

Console:
  python explore_x0.py --x0 x0.json [--model V0.json] [--reference]
"""
import os
import sys
import json
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = _HERE
_RACINE = os.path.normpath(os.path.join(_HERE, '..'))

import numpy as np
import matplotlib
matplotlib.use("TkAgg")          # fenetre interactive tkinter
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

DEFAULT_X0 = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew_IaG5_pm5', 'GEP', 'x0_v7_ok.json')
DEFAULT_MODEL = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew_IaG5_pm5', 'json', 'V0.json')

# groupes affiches (ordre des panneaux); angle toujours seul.
# Chaque trace de ces groupes est individuellement selectionnable.
GROUPES = [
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

# traces cochees par defaut (angle + les 5 groupes de base)
DEFAUT_TRACES = {'angle', 'Vm FlxAlpha', 'Vm ExtAlpha', 'Vm FlxPn', 'Vm ExtPn',
                 'Vm FlxIa', 'Vm ExtIa', 'Vm FlxIb', 'Vm ExtIb',
                 'T Fléchisseur', 'T Extenseur'}


# ---------------------------------------------------------------------------
# Simulation et metriques (sans GUI, testable separement)
# ---------------------------------------------------------------------------

def charge_params(x0_path):
    """Charge un x0 json (plat ou {'params': ...}) -> dict 52 parametres."""
    d = json.load(open(x0_path))
    params = d.get("params", d)
    if len(params) != 52:
        raise SystemExit(f"x0: {len(params)} parametres au lieu de 52 — {x0_path}")
    return dict(params)


def simuler(params, model_path, jit=True):
    """Simulation -> (traj, backend)."""
    import gep_backend as gpb
    if jit:
        import jit_backend as jb
        b0 = gpb.PyBackend(model_path)
        st = jb.extract(b0, params=params)
        traj = jb.run_jit(st, collect_every=1)
        return traj, "JIT"
    b = gpb.PyBackend(model_path)
    b.set_params(dict(params))
    traj = b.run(collect_all_neurons=True)
    return traj, "REFERENCE"


def metriques(traj):
    """Metriques GEP completes."""
    import gep_metrics as gm
    opt = dict(gm.GEP_PARAMS)
    opt["xCoactPenality1"] = opt["xCoactPenality2"] = 100.0
    return gm.getbehavElts(traj, opt)


def sous_echantillonner(traj, pas_ms=10.0):
    """Retourne (tt, {section/nom: y}) sous-echantillonne a pas_ms."""
    t = np.asarray(traj["time"])
    dt = t[1] - t[0]
    step = max(1, int(round((pas_ms / 1000.0) / dt)))
    idx = np.arange(0, len(t), step)
    tt = t[idx]
    courbes = {"angle": np.asarray(traj["angle_deg"])[idx]}
    for n, arr in traj["vm_all"].items():
        courbes["Vm " + n] = np.asarray(arr)[idx]
    courbes["Ia FlxSpindle"] = np.asarray(traj["ia"]["FlxSpindle"])[idx]
    courbes["Ia ExtSpindle"] = np.asarray(traj["ia"]["ExtSpindle"])[idx]
    courbes["Ib GTO Flx"] = np.asarray(traj["ib"]["Flx"])[idx]
    courbes["Ib GTO Ext"] = np.asarray(traj["ib"]["Ext"])[idx]
    courbes["T Fléchisseur"] = np.asarray(traj["muscles"]["FlxMuscle"])[idx]
    courbes["T Extenseur"] = np.asarray(traj["muscles"]["ExtMuscle"])[idx]
    return tt, courbes


def couleur(nom):
    if 'Flx' in nom or 'Flé' in nom:
        return 'tab:orange'
    if 'Ext' in nom:
        return 'tab:blue'
    return 'k'


def dessiner(fig, tt, courbes, titre, groupes=None, template=None):
    """Figure groupee: angle seul + un panneau par groupe.

    groupes: liste (titre, [noms]); None = tous les GROUPES + angle.
    template: liste [i, t, angle] du template minimum jerk ADAPTE
              (getbehavElts["template"]) — trace en pointille sur le panneau
              angle (Daniel 11 nov: angle + template sur le meme graphe).
    """
    fig.clf()
    if groupes is None:
        groupes = [('angle', ['angle'])] + list(GROUPES)
    panneaux = [(t_, m_) for t_, m_ in groupes if m_]
    n = len(panneaux)
    ncol = 2 if n > 1 else 1
    nrow = int(np.ceil(n / ncol))
    axes = fig.subplots(nrow, ncol, squeeze=False, sharex=True)
    for k, (titre_g, membres) in enumerate(panneaux):
        ax = axes[k // ncol][k % ncol]
        unite = ''
        for nom in membres:
            y = courbes[nom]
            if nom == 'angle':
                unite = '°'
                # template minimum jerk adapte, superpose au meme graphe
                if template:
                    tpl_t = [float(row[1]) for row in template]
                    tpl_a = [float(row[2]) for row in template]
                    ax.plot(tpl_t, tpl_a, 'k--', lw=1.1,
                            label='template min jerk')
            elif nom.startswith('Vm '):
                unite = 'mV'
            elif nom.startswith('T '):
                unite = 'N'
            ax.plot(tt, y, lw=0.9, color=couleur(nom), label=nom)
        ax.set_title(titre_g, fontsize=10)
        ax.set_ylabel(unite, fontsize=9)
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        if len(membres) > 1:
            ax.legend(loc='lower right', fontsize=8)
        ax.grid(alpha=.3)
        ax.axvline(5.0, color="gray", ls="--", lw=0.7)
    for ax in axes[-1]:
        ax.set_xlabel('t (s)')
    fig.suptitle(titre, fontsize=10)
    fig.tight_layout(rect=[0, 0, 1, 0.96])


def sauver_csv(traj, out_csv, pas_ms=10.0):
    import csv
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


def sauver_npz(traj, meta, out_npz):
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


# ---------------------------------------------------------------------------
# Interface tkinter
# ---------------------------------------------------------------------------

class Explorateur:
    def __init__(self, root, x0_path, model_path, jit=True, sauver_runs=True):
        self.root = root
        self.x0_path = os.path.abspath(x0_path)
        self.model_path = os.path.abspath(model_path)
        self.jit = tk.BooleanVar(value=jit)
        self.sauver_runs = tk.BooleanVar(value=sauver_runs)
        self.params_original = charge_params(self.x0_path)
        self.params = dict(self.params_original)
        self.n_run = 0
        self.dernier_traj = None
        self.dernier_meta = None
        self.dernier_res = None
        self.en_cours = False

        outdir = os.path.join(os.path.dirname(os.path.dirname(self.model_path)),
                              "GEP", "x0_runs")
        self.outdir = outdir

        self._construire()

    # ---------------- UI ----------------
    def _construire(self):
        self.root.title("Explorateur x0 — " + os.path.basename(self.model_path))
        self.root.geometry("1180x760")

        # --- haut: fichiers et backend ---
        haut = ttk.Frame(self.root)
        haut.pack(fill="x", padx=6, pady=4)
        ttk.Label(haut, text="x0:").grid(row=0, column=0, sticky="w")
        self.e_x0 = ttk.Entry(haut)
        self.e_x0.insert(0, self.x0_path)
        self.e_x0.grid(row=0, column=1, sticky="we", padx=4)
        ttk.Button(haut, text="...", width=3,
                   command=self._choisir_x0).grid(row=0, column=2)
        ttk.Label(haut, text="modèle:").grid(row=1, column=0, sticky="w")
        self.e_model = ttk.Entry(haut)
        self.e_model.insert(0, self.model_path)
        self.e_model.grid(row=1, column=1, sticky="we", padx=4)
        ttk.Button(haut, text="...", width=3,
                   command=self._choisir_model).grid(row=1, column=2)
        haut.columnconfigure(1, weight=1)
        ttk.Radiobutton(haut, text="JIT (rapide)", variable=self.jit,
                        value=True).grid(row=0, column=3, padx=8)
        ttk.Radiobutton(haut, text="Référence (lent)", variable=self.jit,
                        value=False).grid(row=1, column=3, padx=8)
        ttk.Checkbutton(haut, text="Sauver figure+CSV à chaque run",
                        variable=self.sauver_runs).grid(row=0, column=4,
                                                        rowspan=2, padx=8)

        # --- milieu gauche: liste des parametres ---
        milieu = ttk.Frame(self.root)
        milieu.pack(fill="both", expand=True, padx=6, pady=4)
        gg = ttk.LabelFrame(milieu, text="Paramètres (double-clic = éditer la valeur)")
        gg.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.lb_params = tk.Listbox(gg, font=("Consolas", 10), width=52)
        sb = ttk.Scrollbar(gg, orient="vertical", command=self.lb_params.yview)
        self.lb_params.configure(yscrollcommand=sb.set)
        self.lb_params.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        sb.pack(side="left", fill="y", pady=4)
        self.lb_params.bind("<Double-1>", self._editer_param)

        gf = ttk.LabelFrame(milieu, text="Valeur du paramètre sélectionné")
        gf.pack(side="left", fill="both", expand=True)
        ttk.Label(gf, text="Paramètre:").pack(anchor="w", padx=6, pady=(6, 0))
        self.l_param = ttk.Label(gf, text="—", font=("Consolas", 10, "bold"))
        self.l_param.pack(anchor="w", padx=10)
        ttk.Label(gf, text="Nouvelle valeur:").pack(anchor="w", padx=6, pady=(8, 0))
        self.e_valeur = ttk.Entry(gf, font=("Consolas", 11))
        self.e_valeur.pack(fill="x", padx=10)
        self.e_valeur.bind("<Return>", lambda e: self.appliquer())
        ttk.Button(gf, text="Appliquer", command=self.appliquer).pack(pady=6)
        self.b_run = ttk.Button(gf, text="RUN (simulation + figure)",
                                command=self.run)
        self.b_run.pack(fill="x", padx=10, pady=(10, 2))
        ttk.Button(gf, text="Restaurer x0 original",
                   command=self.restaurer).pack(fill="x", padx=10, pady=2)
        ttk.Button(gf, text="Sauver x0 (json incrémenté)",
                   command=self.sauver_x0).pack(fill="x", padx=10, pady=2)
        ttk.Button(gf, text="QUITTER", command=self.quitter).pack(fill="x",
                                                                  padx=10, pady=(10, 8))

        # --- traces affichees (selecteur complet) ---
        gt = ttk.LabelFrame(self.root, text="Traces affichées")
        gt.pack(fill="x", padx=6, pady=(0, 4))
        self.sel_traces = {}
        toutes_traces = ['angle'] + [m for _, membres in GROUPES for m in membres]
        for nom in toutes_traces:
            self.sel_traces[nom] = tk.BooleanVar(value=nom in DEFAUT_TRACES)
        self.l_nb_traces = ttk.Label(gt, text="")
        self.l_nb_traces.pack(side="left", padx=8)
        ttk.Button(gt, text="Choisir les traces…",
                   command=self._choisir_traces).pack(side="left", padx=8, pady=2)
        self._maj_nb_traces()

        # --- bas: metriques ---
        gm_ = ttk.LabelFrame(self.root, text="Métriques GEP")
        gm_.pack(fill="x", padx=6, pady=(0, 4))
        self.t_metriques = tk.Text(gm_, height=5, font=("Consolas", 9),
                                   state="disabled")
        self.t_metriques.pack(fill="x", padx=4, pady=4)

        # --- figure embarquee ---
        self.fig = plt.figure(figsize=(11.5, 6.2))
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=4)

        self._remplir_liste()
        self._status("Prêt. Double-clic sur un paramètre pour l'éditer, puis RUN.")

    def _maj_nb_traces(self):
        n = sum(1 for v in self.sel_traces.values() if v.get())
        self.l_nb_traces.config(text=f"{n}/{len(self.sel_traces)} traces sélectionnées")

    def _choisir_traces(self):
        fen = tk.Toplevel(self.root)
        fen.title("Traces à afficher")
        fen.geometry("460x640")
        cvs = tk.Canvas(fen)
        sb = ttk.Scrollbar(fen, orient="vertical", command=cvs.yview)
        inner = ttk.Frame(cvs)
        inner.bind("<Configure>",
                   lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
        cvs.create_window((0, 0), window=inner, anchor="nw")
        cvs.configure(yscrollcommand=sb.set)
        cvs.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        sb.pack(side="left", fill="y", pady=6)

        barre = ttk.Frame(fen)
        barre.pack(fill="x", padx=6, pady=4)

        def tout(val):
            for v in self.sel_traces.values():
                v.set(val)

        ttk.Button(barre, text="Tout cocher",
                   command=lambda: tout(True)).pack(side="left", padx=4)
        ttk.Button(barre, text="Tout décocher",
                   command=lambda: tout(False)).pack(side="left", padx=4)
        ttk.Button(barre, text="Défaut", command=self._traces_defaut).pack(
            side="left", padx=4)

        # angle
        ttk.Checkbutton(inner, text="angle (articulation)",
                        variable=self.sel_traces["angle"]).pack(anchor="w", pady=(6, 2))
        # sections par groupe
        for g, membres in GROUPES:
            ttk.Separator(inner).pack(fill="x", padx=4, pady=3)
            ttk.Label(inner, text=g, font=("Arial", 9, "bold")).pack(anchor="w")
            for nom in membres:
                ttk.Checkbutton(inner, text=nom,
                                variable=self.sel_traces[nom]).pack(anchor="w", padx=16)

        btns = ttk.Frame(fen)
        btns.pack(fill="x", pady=6)

        def valider():
            self._maj_nb_traces()
            fen.destroy()

        ttk.Button(btns, text="OK", command=valider).pack(pady=4)
        fen.transient(self.root)
        fen.grab_set()

    def _traces_defaut(self):
        for nom, v in self.sel_traces.items():
            v.set(nom in DEFAUT_TRACES)
        self._maj_nb_traces()

    def _status(self, txt):
        self.root.title("Explorateur x0 — " + txt)

    def _choisir_x0(self):
        chemin = filedialog.askopenfilename(
            initialfile=self.e_x0.get(), defaultextension=".json",
            filetypes=[("JSON", "*.json")], title="Choisir le x0")
        if chemin:
            self.e_x0.delete(0, tk.END)
            self.e_x0.insert(0, chemin)

    def _choisir_model(self):
        chemin = filedialog.askopenfilename(
            initialfile=self.e_model.get(), defaultextension=".json",
            filetypes=[("JSON", "*.json")], title="Choisir le modèle V0")
        if chemin:
            self.e_model.delete(0, tk.END)
            self.e_model.insert(0, chemin)

    def _remplir_liste(self):
        self.lb_params.delete(0, tk.END)
        for k in sorted(self.params):
            self.lb_params.insert(tk.END, f"{k} = {self.params[k]:.4f}")

    def _editer_param(self, event=None):
        sel = self.lb_params.curselection()
        if not sel:
            return
        ligne = self.lb_params.get(sel[0])
        nom = ligne.split(" = ")[0]
        self.l_param.config(text=nom)
        self.e_valeur.delete(0, tk.END)
        self.e_valeur.insert(0, f"{self.params[nom]:.6f}")
        self.e_valeur.focus_set()

    def appliquer(self):
        sel = self.lb_params.curselection()
        if not sel:
            messagebox.showinfo("Sélection", "Sélectionne d'abord un paramètre "
                                             "(simple-clic puis double-clic).")
            return
        nom = self.lb_params.get(sel[0]).split(" = ")[0]
        try:
            val = float(self.e_valeur.get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Valeur", "Valeur numérique attendue.")
            return
        self.params[nom] = val
        i = sel[0]
        self.lb_params.delete(i)
        self.lb_params.insert(i, f"{nom} = {val:.4f}")
        self.lb_params.selection_set(i)
        self._status(f"{nom} = {val:.4f} appliqué (pas encore simulé)")

    def restaurer(self):
        self.params = dict(self.params_original)
        self._remplir_liste()
        self._status("x0 original restauré")

    def sauver_x0(self):
        # le répertoire PROPOSÉ = le répertoire GEP du modèle courant
        # (<racine>/Simulations/<modele>/GEP) — la demande Daniel 18 déc :
        # les x0 fabriqués vivent à côté des résultats du modèle ;
        gep_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(self.model_path))),
            "GEP")
        os.makedirs(gep_dir, exist_ok=True)
        # le nom : x0_explore_<n>.json avec incrément (jamais d'écrasement —
        # le nom court, la demande Daniel 18 déc : éviter les chemins trop longs)
        n, base = 1, "x0_explore"
        chemin = os.path.join(gep_dir, f"{base}_{n}.json")
        while os.path.exists(chemin):
            n += 1
            chemin = os.path.join(gep_dir, f"{base}_{n}.json")
        chemin = filedialog.asksaveasfilename(
            initialdir=gep_dir,
            initialfile=os.path.basename(chemin),
            defaultextension=".json", filetypes=[("JSON", "*.json")],
            title="Sauver le x0 courant")
        if not chemin:
            return
        json.dump(self.params, open(chemin, "w"), indent=1)
        self._status("x0 sauvé: " + chemin)

    def quitter(self):
        self.root.quit()
        self.root.destroy()

    # ---------------- simulation ----------------
    def run(self):
        if self.en_cours:
            return
        self.en_cours = True
        self.b_run.config(state="disabled")
        self._status("Simulation en cours (" +
                     ("JIT" if self.jit.get() else "référence") + ")...")
        self.root.update_idletasks()
        try:
            model = self.e_model.get()
            traj, backend = simuler(self.params, model, jit=self.jit.get())
            res = metriques(traj)
            self.dernier_traj, self.dernier_meta = traj, {
                "x0": self.x0_path, "model": model, "backend": backend}
            self.dernier_res = res

            self.n_run += 1
            groupes_actifs = []
            if self.sel_traces["angle"].get():
                groupes_actifs.append(('angle', ['angle']))
            for g, membres in GROUPES:
                sel = [m for m in membres if self.sel_traces[m].get()]
                if sel:
                    groupes_actifs.append((g, sel))
            titre = (f"run #{self.n_run} — backend {backend} — "
                     f"ok={res['ok']} err={res['err']:.2f} "
                     f"CMA_err={res['CMA_err']:.1f} varmse={res['varmse']:.2f} "
                     f"coactP={res['coactpenality']:.2f} — "
                     f"ampl={res['endangle']:.1f}° vmax={res['max_speed']:.1f}°/s")
            tt, courbes = sous_echantillonner(traj)
            dessiner(self.fig, tt, courbes, titre, groupes=groupes_actifs,
                     template=res.get("template"))
            self.canvas.draw()
            self.derniers_groupes = groupes_actifs

            txt = (f"RUN #{self.n_run} — backend {backend}\n"
                   f"ok={res['ok']}  err={res['err']:.2f}  CMA_err={res['CMA_err']:.2f}\n"
                   f"varmse={res['varmse']:.3f}  coactP={res['coactpenality']:.3f}  "
                   f"mse_cible={res['mse_cible']:.1f}\n"
                   f"amplitude={res['endangle']:.1f}°  vmax={res['max_speed']:.1f}°/s  "
                   f"durée={res['duration']:.2f}s  endMvt2T={res['endMvt2T']:.2f}s\n"
                   f"pénalités: " + ", ".join(
                       f"{k}={v:.2f}" for k, v in res['otherpenality'].items()
                       if isinstance(v, (int, float))) + "\n")
            self.t_metriques.config(state="normal")
            self.t_metriques.delete("1.0", "end")
            self.t_metriques.insert("1.0", txt)
            self.t_metriques.config(state="disabled")

            if self.sauver_runs.get():
                self._sauver_run(traj, backend, res)
            self._status(f"RUN #{self.n_run} terminé.")
        except Exception as exc:
            messagebox.showerror("Erreur de simulation", str(exc))
            self._status("Erreur: " + str(exc))
        finally:
            self.en_cours = False
            self.b_run.config(state="normal")

    def _sauver_run(self, traj, backend, res):
        os.makedirs(self.outdir, exist_ok=True)
        base = os.path.join(self.outdir, f"run{self.n_run:03d}_{backend.lower()}")
        png = base + ".png"
        tt, courbes = sous_echantillonner(traj)
        groupes = getattr(self, "derniers_groupes", None)
        titre = (f"run #{self.n_run} — backend {backend} — "
                 f"err={res['err']:.2f} CMA_err={res['CMA_err']:.1f} — "
                 f"ampl={res['endangle']:.1f}°")
        dessiner(self.fig, tt, courbes, titre, groupes=groupes,
                 template=res.get("template"))
        self.fig.savefig(png, dpi=110)
        sauver_csv(traj, base + ".csv")
        self.canvas.draw()
        print("sauvé:", png)


def main(x0=DEFAULT_X0, model=DEFAULT_MODEL, jit=True, sauver_runs=True):
    root = tk.Tk()
    app = Explorateur(root, x0, model, jit=jit, sauver_runs=sauver_runs)
    root.mainloop()
    return app


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Explorateur interactif de x0")
    ap.add_argument("--x0", default=DEFAULT_X0)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--reference", action="store_true",
                    help="backend reference par defaut (sinon JIT)")
    args = ap.parse_args()
    main(x0=args.x0, model=args.model, jit=not args.reference)
