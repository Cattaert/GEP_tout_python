# -*- coding: utf-8 -*-
"""
Created on Tue Oct 20 15:20:12 2026
Version 4 (15 déc 2026) : la sélection des comportements SUR LA CARTE
(rejeux_carte.py) + l'export des sélectionnés vers x0 (CMA) ou seeds (rGEP)

@author: Daniel.Cattaert
"""

import os, sys, json
import numba
import numpy as np
import cma
import shutil

import matplotlib
matplotlib.use("Agg")            # sans écran ; plt.show() marche quand même
import matplotlib.pyplot as plt 

import argparse
import json
import csv
from pathlib import Path

import subprocess
import importlib
import runpy

import re
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox
from tkinter import ttk

import gep_backend as gpb

import explore_traj as et
from explore_traj import charge_run, sauve_traj, charge_npz, choisir_courbes
from explore_traj import trace
from run_x0 import main as run_x0
from explore_x0 import main as explore_x0
import rejeux_carte as rc
import creer_seeds as cs
import carte_comportements_param as comport_graph

global verbose
verbose = 0  # level of details printed in the console

GROUPES = et.def_groupes()
COURBES = et.def_courbes()

def read_model_dir():
    filename = "modeldir.txt"
    try:
        f = open(filename, 'r')
        directory = f.readline()
        f.close()
    except Exception as e:
        if (verbose > 2):
            print(e)
        directory = ""
    return directory


def save_model_dir(directory):
    """
    This procedure save the path of the directory in which we're working in
    animatlabSimDir.txt
    """
    filename = "modeldir.txt"
    fic = open(filename, 'w')
    fic.write(directory)
    fic.close()


def choose_RUNDIR(GEP):
    root = tk.Tk()
    root.withdraw()
    RUN_DIR = filedialog.askdirectory(parent=root,
                                      initialdir=GEP,
                                      title='Select run directory')
    root.destroy()
    return RUN_DIR


def choose_result_json_file(RUN_DIR):
    root = tk.Tk()
    root.withdraw()
    json_result = filedialog.askopenfilename(title="Choose result json file",
                                             filetypes=[
                                                ("Fichiers CSV", "*.json")
                                             ],
                                             initialdir=RUN_DIR
                                             )
    root.destroy()
    return json_result


def choose_x0(initialdir):
    root = tk.Tk()
    root.withdraw()
    x0_path = filedialog.askopenfilename(title="Choose x0 file",
                                             filetypes=[
                                                ("Fichiers CSV", "*.json")
                                             ],
                                             initialdir=initialdir
                                             )
    root.destroy()
    return x0_path


def get_incr_outname(DIR, ficname):
    pathname = DIR + "/" + ficname
    nom_fic = os.path.splitext(ficname)[0]
    n = 0
    while os.path.exists(pathname):
        n += 1
        pathname = DIR + "/" + f"{nom_fic}_{n}.png"
    return pathname    


def recuperer_valeurs(variables, valeurs_initiales=None):
    valeurs_initiales = valeurs_initiales or {}
    resultats = {}
    fenetre = tk.Tk()
    #fenetre.withdraw()
    fenetre.title("Saisie des variables")
    entrees = {}
    for ligne, nom in enumerate(variables):
        ttk.Label(fenetre, text=nom + " :").grid(
            row=ligne, column=0, sticky="e", padx=10, pady=5
        )
        entree = ttk.Entry(fenetre, width=30)
        entree.insert(0, str(valeurs_initiales.get(nom, "")))
        entree.grid(row=ligne, column=1, padx=10, pady=5)
        entrees[nom] = entree

    def valider():
        for nom, entree in entrees.items():
            resultats[nom] = entree.get()
        fenetre.destroy()

    ttk.Button(fenetre, text="Valider", command=valider).grid(
        row=len(variables), column=0, columnspan=2, pady=15
    )
    fenetre.mainloop()
    return resultats


def graph_comportements(RUN_DIR, err_thr):
    ampl_min = 10
    json_result = choose_result_json_file(RUN_DIR)
    result_path = os.path.split(json_result)[0]
    result_name = os.path.split(json_result)[-1]
    # compt_name = os.path.splitext(result_name)[0] + ".png"
    compt_name = "carte_comportements.png"
    DIR = result_path
    ficname = compt_name   
    out_png = get_incr_outname(DIR, ficname)
    comport_graph.main(json_result=json_result, out_png=out_png, mode="les2",
         err_thr=err_thr, ampl_min=ampl_min, afficher=True)
    
    

def graph_Map(RUN_DIR):
    json_result = choose_result_json_file(RUN_DIR)
    #CARTE_ERR1 = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/rgep_err1_suite_result.json'
    CARTE_ERR1 = json_result

    d = json.load(open(CARTE_ERR1))
    runs = d['all_runs']

    amps = [f['bhv']['amplitude'] for f in runs]
    speeds = [f['bhv']['max_speed'] for f in runs]
    errs = [f['err'] for f in runs]

    fig, ax = plt.subplots(figsize=(13, 8))
    # couleur = err (les meilleures en vert)
    sc = ax.scatter(amps, speeds, c=errs, cmap='RdYlGn_r', s=55,
                    edgecolors='k', linewidths=0.4, vmin=0.14, vmax=1.0)
    plt.colorbar(sc, label='err (0.14 = meilleur)')

    # la meilleure graine
    best = min(runs, key=lambda f: f['err'])
    b = best['bhv']
    ax.plot(b['amplitude'], b['max_speed'], '*', color='blue', markersize=20,
            markeredgecolor='k', label=f"best err={best['err']:.3f}")
    ax.annotate(f"best: {b['amplitude']:.0f}°, {b['max_speed']:.0f}°/s",
                (b['amplitude'], b['max_speed']),
                textcoords="offset points", xytext=(12, 10), fontsize=9,
                color='blue')

    ax.set_xlabel("amplitude du mouvement (°)", fontsize=11)
    ax.set_ylabel("vitesse max (°/s)", fontsize=11)
    ax.set_title(f"CARTE DES COMPORTEMENTS VALIDES (err<1) — modèle 52 paramètres\n"
                 f"{len(runs)} graines, amplitudes {min(amps):.0f}-{max(amps):.0f}°, "
                 f"vitesses {min(speeds):.0f}-{max(speeds):.0f}°/s", fontsize=12)
    ax.grid(alpha=0.3)
    ax.legend(loc='upper left', fontsize=10)
    fig.tight_layout()
    out = RUN_DIR + '/carte_comportements.png'
    fig.savefig(out, dpi=130)
    print("carte:", out)


def affiche_res_json(json_result):
    d = json.load(open(json_result))
    fam = d["all_runs"]
    print(os.path.split(json_result)[-1])
    for i, bhv in enumerate(fam):
        print(f"rg={i:3d}  "
              f"run={bhv['sim_nb']:3d}  "
              f"err={bhv['err']:7.3f}  "
              f"varmse={bhv['varmse']:7.3f}  "
              f"startangle={bhv['bhv']['startangle']:6.2f}")


def choose_run_number(json_result):
    d = json.load(open(json_result))
    fam = d["all_runs"]

    # classement par err croissante (toutes les entrées; filtre optionnel ici)
    ordre = sorted(range(len(fam)), key=lambda i: fam[i]["err"])

    lst_data, lst_num = [], []
    for i in ordre[:]:
        f = fam[i]
        b = f.get("bhv", {})
        sim_nb = f.get("sim_nb", i)          # numéro d'origine s'il existe
        lst_num.append(sim_nb)
        lst_data.append(
            f"sim_nb {sim_nb:3d} | err={f.get('err', float('nan')):.2f} "
            f"varmse={f.get('varmse', float('nan')):.3f} "
            f"ampl={b.get('amplitude', 0):.0f}° "
            f"speed={b.get('max_speed', 0):.0f}°/s")

    result = {"valeur": None}

    def valider(event=None):
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("No choice made", "Please select a run.")
            return
        result["valeur"] = lst_num[selection[0]]   # le sim_nb direct, pas de regex
        fenetre.destroy()

    fenetre = tk.Tk()
    fenetre.title("choose a run")
    fenetre.geometry("640x420")
    tk.Label(fenetre, text="Select a run :",
             font=("Arial", 11)).pack(pady=10)
    listbox = tk.Listbox(fenetre, selectmode=tk.BROWSE,
                         font=("Consolas", 11), height=15, width=80)
    listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
    for chaine in lst_data:
        listbox.insert(tk.END, chaine)
    tk.Button(fenetre, text="Valider", command=valider).pack(pady=10)
    listbox.bind("<Double-1>", valider)
    fenetre.bind("<Return>", valider)
    fenetre.mainloop()
    sim_nb = result["valeur"]   
    return  sim_nb    # None si fermé sans choisir


def get_run_by_sim_nb(json_result, sim_nb):
    """Retourne l'entrée de all_runs dont sim_nb == sim_nb (None si absent)."""
    d = json.load(open(json_result))
    for f in d["all_runs"]:
        if f.get("sim_nb") == sim_nb:
            return f

    return None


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
_SEL_MEMOIRE = {}

def def_groupes():
    GROUPES = {  # ordre d'affichage des panneaux; angle est toujours seul
        'MN alpha':     ['Vm FlxAlpha', 'Vm ExtAlpha'],
        'PN':           ['Vm FlxPn', 'Vm ExtPn'],
        'Afférents Ia': ['Vm FlxIa', 'Vm ExtIa'],
        'Afférents Ib': ['Vm FlxIb', 'Vm ExtIb'],
        'Tensions':     ['T Fléchisseur', 'T Extenseur'],
    }
    return GROUPES


# GROUPES = def_groupes()

def run_and_graph_x0(x0=None, model=None, jit=True):
    import tkinter as tk
    from tkinter import ttk
    rac = tk.Tk()
    rac.withdraw()
    sel = {}
    d = tk.Toplevel(rac); d.title("Traces a afficher"); d.geometry("460x640")
    
    cvs = tk.Canvas(d); sb = ttk.Scrollbar(d, orient="vertical",
                                           command=cvs.yview)
    inner = ttk.Frame(cvs)
    inner.bind("<Configure>",
               lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
    cvs.create_window((0, 0), window=inner, anchor="nw")
    cvs.configure(yscrollcommand=sb.set)
    cvs.pack(side="left", fill="both", expand=True)
    sb.pack(side="left", fill="y")
    # la selection precedente memorisee (sinon le defaut)
    for nom in ["angle"] + [m for _, mem in GROUPES_COMPLETS for m in mem]:
        sel[nom] = tk.BooleanVar(value=_SEL_MEMOIRE.get(nom,
                                                        nom in DEFAUT_TRACES))
    for nom in ["angle"] + [m for _, mem in GROUPES_COMPLETS for m in mem]:
        ttk.Checkbutton(inner, text=nom,
                        variable=sel[nom]).pack(anchor="w", padx=8)
    def valider():
        d.destroy()
    ttk.Button(d, text="OK", command=valider).pack(pady=6)
    d.grab_set()
    rac.wait_window(d)     # bloquant jusqu a la fermeture; repetable a l infini
    traces = {n for n, v in sel.items() if v.get()}
    for nom, v in sel.items():
        _SEL_MEMOIRE[nom] = v.get()     # memoriser pour le prochain appel
    groupes = {g for g, mem in GROUPES_COMPLETS 
               if any(m in traces for m in mem)}
    # print("selected traces", sorted(traces))
    run_x0(x0=x0, model=model if model else MODEL,
           jit=jit, groupes=groupes, traces=traces, afficher=True)
    rac.destroy()    

"""
def run_and_graph_x0(x0=None, model=None, jit=True):
    import tkinter as tk
    from tkinter import ttk
    rac = tk.Tk()
    rac.withdraw()
    sel = {}
    d = tk.Toplevel(rac); d.title("Traces a afficher"); d.geometry("460x640")
    cvs = tk.Canvas(d); sb = ttk.Scrollbar(d, orient="vertical",
                                           command=cvs.yview)
    inner = ttk.Frame(cvs)
    inner.bind("<Configure>",
               lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
    cvs.create_window((0, 0), window=inner, anchor="nw")
    cvs.configure(yscrollcommand=sb.set)
    cvs.pack(side="left", fill="both", expand=True)
    sb.pack(side="left", fill="y")
    for nom in ["angle"] + [m for _, mem in GROUPES_COMPLETS for m in mem]:
        sel[nom] = tk.BooleanVar(value=(nom in DEFAUT_TRACES))
    for nom in ["angle"] + [m for _, mem in GROUPES_COMPLETS for m in mem]:
        ttk.Checkbutton(inner, text=nom,
                        variable=sel[nom]).pack(anchor="w", padx=8)
    def valider():
        d.destroy()
        rac.quit()
    ttk.Button(d, text="OK", command=valider).pack(pady=6)
    d.grab_set(); rac.mainloop()
    traces = {n for n, v in sel.items() if v.get()}
    print("selected traces", traces)
    rac.destroy()
    groupes = {g for g, mem in GROUPES_COMPLETS 
               if any(m in traces for m in mem)}
    run_x0(x0=x0, model=model, jit=True, groupes=groupes,
           traces=traces, afficher=True)
"""


def run_bhv(json_result, sim_nb, model=r"..\Simulations\mod52IaIbNew\json\V0.json"):
    run = get_run_by_sim_nb(json_result, sim_nb)
    print(f"sim_nb {sim_nb}: err={run['err']:.3f} "
          f"ampl={run['bhv']['amplitude']:.1f}° "
          f"speed={run['bhv']['max_speed']:.1f}°/s")

    if 'jit_backend' in sys.modules:
        import jit_backend as jb
    import gep_backend as gpb
    b0 = gpb.PyBackend(model)
    st = jb.extract(b0, params=run['params'])
    traj = jb.run_jit(st, collect_every=1)   # collecte 100 kHz, ~2 s

    print("clés de la trajectoire:", sorted(traj.keys()))
    plt.plot(traj["time"], traj["angle_deg"])
    plt.xlabel("t (s)"); plt.ylabel("angle coude (°)")
    plt.title(f"sim_nb {sim_nb} (err={run['err']:.3f})")
    plt.show()
    return traj        # traj["vm_all"]["FlxAlpha"] etc. pour l'exploration


# ============================================================================
# lancer un CMAes à partir ce v0.json
# ============================================================================
sigma = 0.03
workers = 24
nb_runs = 1000

def V0_from_resultjson(json_result):
    """
Inutile car si on change le v0.json (modèle), les paramètres sont ceux issus du
best d'une précédente session CMAes et localisée dans SCRIPT dans le fichier
cmaes_best_params.json
    """
    result_name = os.path.split(json_result)[-1]
    result_path = os.path.split(json_result)[0]
    json_result_name = os.path.splitext(result_name)[0]
    out_name = "V0_" + json_result_name + "_run0"
    v0_out = result_path + "/" + out_name
    cmd = (f'"{sys.executable}" "{os.path.join(SCRIPTS, "creer_v0_depuis_run.py")}" '
           f'--result "{json_result}" --num 0 --out "{v0_out}"')
    print("lancement:", cmd)
    r = subprocess.run(cmd, shell=True, cwd=SCRIPTS)  # ← c'était absent
    print("terminé, code", r.returncode)
    return v0_out


def x0_from_result_json(json_result):
    """
    Ce script permet de changer le fichier cmaes_best_params.json dans SCRIPTS
    """
    x0_name = "x0_run0.json"
    x0_path_name = RUN_DIR + "/" + x0_name
    d = json.load(open(json_result))
    json.dump(d["all_runs"][0]["params"], 
              open(x0_path_name, "w"), indent=1)
    return x0_path_name


# ============================================================================
#                               CMAes
# ============================================================================
# ligne de commande dans console Anaconda
# python cmaes_python.py --nb-runs 2000 --sigma 0.02 --pop 24 --workers 24 --jit --out ..\Simulations\mod52par_with_Ia_Ib\GEP\CMAes_station3\cmaes_result.json

for mod in ("cma", "numpy"):
    try:
        importlib.import_module(mod)
    except ImportError:
        sys.exit(f"PRÉREQUIS MANQUANT: {mod} -> conda install {mod}")
try:
    importlib.import_module("numba")
    jit_ok = True
except ImportError:
    jit_ok = False
    print("ATTENTION: numba absent -> lancement SANS --jit (x100 plus lent)")


def get_newCMAes_dir_name(GEP, sigma, nb_runs):
    base = f"CMAes_station_sigma{sigma}_runs{nb_runs}"
    DIROUT = os.path.join(GEP, base)
    n = 0
    while os.path.exists(DIROUT):
        n += 1
        DIROUT = GEP + "/" + f"{base}_{n}"
    os.makedirs(DIROUT)
    return DIROUT    
    

def launch_CMAesNB(sigma, nb_runs, workers, x0_path_name):
    """Non-bloquant (Popen). --model AJOUTÉ (le bug du DEFAULT_MODEL : l'ancien
    modèle mod52par_with_Ia_Ib était utilisé silencieusement — le même bug que
    le launch_rGEP avant le fix). pop paramétrable."""
    DIROUT = get_newCMAes_dir_name(GEP, sigma, nb_runs)
    out_json = os.path.join(DIROUT, "cmaes_result.json")
    cmd = [sys.executable, os.path.join(SCRIPTS, "cmaes_python.py"),
           "--model", MODEL,
           "--nb-runs", str(nb_runs), "--sigma", str(sigma),
           "--pop", "12", "--workers", str(workers), "--jit",
           "--out", out_json, "--x0", x0_path_name]
    print("lancement:", " ".join(cmd), flush=True)
    subprocess.Popen(cmd, cwd=SCRIPTS)   # non_blocant, progression no, visible
    print("terminé ->", out_json)
    return DIROUT


def launch_CMAesB(sigma, nb_runs, workers, x0_path_name, jit=True):
    """Bloquant (run), la sortie affichée en direct. --model AJOUTÉ."""
    DIROUT = get_newCMAes_dir_name(GEP, sigma, nb_runs)
    out_json = os.path.join(DIROUT, "cmaes_result.json")
    cmd = [sys.executable, os.path.join(SCRIPTS, "cmaes_python.py"),
           "--model", MODEL,
           "--nb-runs", str(nb_runs), "--sigma", str(sigma),
           "--pop", "12", "--workers", str(workers),
           "--out", out_json, "--x0", x0_path_name]
    if jit and jit_ok:
        cmd.append("--jit")
    print("lancement:", " ".join(cmd), flush=True)
    # run BLOQUANT, sortie AFFICHÉE en direct dans la console:
    r = subprocess.run(cmd, cwd=SCRIPTS) # cwd=SCRIPTS résout le modèle relatif
    print("terminé, code", r.returncode, "->", out_json)
    return DIROUT


def launch_CMAes_from_best_run(json_result):
    """Lancer un CMAes depuis le best d'un result.json (le x0 extrait du run 0).
    MODEL passé aux launch (le fix du DEFAULT_MODEL)."""
    x0_path_name = x0_from_result_json(json_result)
    launch_CMAesB(sigma, nb_runs, workers, x0_path_name, jit=True)



# ============================================================================
# Préparer un fichier de graines multi (ex: toutes les err<15 de la famille):
# ============================================================================
def get_newseed_dir_name(GEP):
    filenames= os.listdir(GEP) # get all files' and folders' names in GEP
    result = []
    for filename in filenames: # loop through all the files and folders
        # check object is a folder or not
        if os.path.isdir(os.path.join(os.path.abspath(GEP), filename)):
            result.append(filename)
    result.sort()
    lst_seeds_folders = []
    for folder in result:
        if folder[:4] == "seed":
            lst_seeds_folders.append(folder)            
    lst_seeds_folders.sort()
    print(lst_seeds_folders)
    seedsdirNb = len(lst_seeds_folders)
    if seedsdirNb<10:
        tx= "0"
    else:
        tx = ""
    nbtxt = str(seedsdirNb)
    newSeedsFolder_name = "seeds" + tx +nbtxt
    SEEDS = GEP + "/" + newSeedsFolder_name
    if not os.path.exists(SEEDS):
        os.makedirs(SEEDS)
    return SEEDS

def create_seeds_from_x0(GEP):
    from tkinter import filedialog
    src = filedialog.askdirectory(title="Répertoire des x0_*.json")
    # dst = filedialog.askdirectory(title="Répertoire destination (seeds_NN)")
    dst = get_newseed_dir_name(GEP)
    seed_with_nb = os.path.split(dst)[-1]
    name = seed_with_nb + "_errthr1.json"
    #create_seeds(src=src, dst=dst, name=name, source="series of X0 from " + src)
    cs.main(src=src, dst=dst, name=name)
    SEEDS = dst
    seeds_file_name = SEEDS + "/" + name
    return SEEDS, seeds_file_name
    
    
def build_seeds_file(json_result, GEP, err_thr=15):
    """Les graines (params) des valides (err<err_thr) d'un result.json -> un
    fichier multi {"seeds": [...]} dans le répertoire du result + une copie
    dans un nouveau répertoire seeds_NN de GEP."""
    SEEDS = get_newseed_dir_name(GEP)
    d = json.load(open(json_result))
    fam = d["all_runs"]
    seeds = [f["params"] for f in fam if f["err"] < err_thr]
    # le nom du run : le champ run_dir du json (convention 6.4 révisée),
    # sinon le répertoire parent du fichier
    run_dir = d.get("run_dir") or os.path.split(os.path.split(json_result)[0])[-1]
    save_dir = os.path.split(json_result)[0]
    seeds_file_name = f"seeds_{run_dir}_err{err_thr:g}.json"
    seeds_json = save_dir + "/" + seeds_file_name
    json.dump({"seeds": seeds,
        "source": f"graines err<{err_thr} de {run_dir} ({os.path.basename(json_result)})"},
        open(seeds_json, "w"),
        indent=1)
    print(f"{seeds_file_name}: {len(seeds)} graines")
    shutil.copy(seeds_json, os.path.join(SEEDS, seeds_file_name))
    return SEEDS, os.path.join(SEEDS, seeds_file_name)

def choose_seeds_file(RUN_DIR):
    root = tk.Tk()
    root.withdraw()
    seeds_file_name = filedialog.askopenfilename(title="Choose seeds file",
                                             filetypes=[
                                                ("Fichiers CSV", "*.json")
                                             ],
                                             initialdir=RUN_DIR
                                             )
    root.destroy()
    SEEDS = os.path.split(seeds_file_name)[0]
    return SEEDS, seeds_file_name
    

# ============================================================================
# Lancer un rGEP multi-graines (gros budget -> plutôt en console)
# ============================================================================
err_thr = 1
span = 5
nb_extends = 10
def get_newrGEP_dir_name(SEEDS, GEP, err_thr, span, nb_extends):
    dir_seed_name = os.path.split(SEEDS)[-1]
    dir_GEPname = "rGEP_" + dir_seed_name + "_span" + str(span)
    dir_GEPname +=  "_err" + str(err_thr) + "_" + str(nb_extends) + "ext"
    DIROUT = GEP + "/" + dir_GEPname
    if not os.path.exists(DIROUT):
        os.makedirs(DIROUT)
    else:
        dir_GEPname = dir_GEPname + "_"
        lst_gep_folders = []
        for folder in GEP:
            if folder[:len(dir_GEPname)] == dir_GEPname:
                lst_gep_folders.append(folder)            
        lst_gep_folders.sort()
        gepDirNb = len(lst_gep_folders)
        nbtxt = str(gepDirNb)
        new_dir_GEPname = dir_GEPname + nbtxt
        DIROUT = GEP + "/" + new_dir_GEPname
        os.makedirs(DIROUT)
    return DIROUT


def launch_rGEP(MODEL, seeds_file_name, GEP, err_thr, span, nb_extends,
                jit=True):
    SEEDS = os.path.split(seeds_file_name)[0]
    DIROUT = get_newrGEP_dir_name(SEEDS, GEP, err_thr, span, nb_extends)
    # CONVENTION 6.4 RÉVISÉE (Daniel 15 déc) : result.json simplement (le json
    # porte run_dir + model pour les titres des figures)
    OUTJSON = DIROUT + "/result.json"
    cmd = (f'"{sys.executable}" rgep_python.py '
           f'--model "{MODEL}" '
           f'--x0 "{seeds_file_name}" '
           f'--err-thr "{err_thr}" --span "{span}" --nb-extend "{nb_extends}" '
           f'--workers 12 '
           f'--out "{OUTJSON}" ')
    if jit:
        cmd += '--jit '
    print("lancement:", cmd)
    subprocess.run(cmd, shell=True, cwd=SCRIPTS)
    return DIROUT




# ============================================================================
#   Sélection des comportements SUR LA CARTE (rejeux_carte) — v4
# ============================================================================

def choisir_et_rejouer(RUN_DIR, json_result=None):
    """La carte interactive : clic = sélection des comportements, Terminer ->
    le dialog « courbes à tracer » une fois -> le rejeu de chacun (PNG + npz).
    RUN_DIR : le répertoire du run (le result.json y est cherché si absent)."""
    if json_result is None:
        json_result = choose_result_json_file(RUN_DIR)
        if not json_result:
            print("aucun result choisi — fin")
            return None
    # la carte + le dialog des courbes + les rejeux (PNG traj_sim<sn>.png,
    # npz chart<sn>.npz, le journal selection_carte.json dans <RUN_DIR>/rejeux_carte)
    faits = rc.main(json_result=json_result)
    return faits


def selection_vers_x0(RUN_DIR, json_result=None, x0_dir=None):
    """La carte interactive -> les PARAMÈTRES des comportements sélectionnés
    écrits dans un fichier x0 (format {param: valeur}) pour le CMA.
    Retourne le chemin du x0 écrit."""
    if json_result is None:
        json_result = choose_result_json_file(RUN_DIR)
        if not json_result:
            print("aucun result choisi — fin")
            return None
    sim_nbs = rc.choisir_sur_carte(json_result)
    if not sim_nbs:
        print("aucun comportement sélectionné")
        return None
    # lire les params des sélectionnés
    d = json.load(open(json_result))
    runs = {r.get("sim_nb"): r for r in d.get("all_runs", [])}
    selection = [runs[sn] for sn in sim_nbs if sn in runs]
    if not selection:
        print("sim_nb introuvables dans le result")
        return None
    if x0_dir is None:
        x0_dir = GEP
    if len(selection) == 1:
        x0_name = f"x0_sel{selection[0].get('sim_nb')}.json"
        x0_path = os.path.join(x0_dir, x0_name)
        json.dump(selection[0]["params"], open(x0_path, "w"), indent=1)
        print(f"x0 écrit ({len(selection[0]['params'])} params):", x0_path)
    else:
        x0_name = "x0_multi_" + "_".join(str(r.get('sim_nb')) for r in selection[:3])
        if len(selection) > 3:
            x0_name += f"_et{len(selection)-3}"
        x0_name += ".json"
        x0_path = os.path.join(x0_dir, x0_name)
        json.dump({"x0s": [r["params"] for r in selection],
                   "source": f"sélection sur carte de {len(selection)} comportements "
                             f"de {d.get('run_dir', '?')}"},
                  open(x0_path, "w"), indent=1)
        print(f"x0 multi écrit ({len(selection)} jeux):", x0_path)
    return x0_path


def selection_vers_seeds(RUN_DIR, json_result=None, GEP_DIR=None):
    """La carte interactive -> les PARAMÈTRES des comportements sélectionnés
    en fichier seeds multi {"seeds": [...]} (pour le rGEP)."""
    if json_result is None:
        json_result = choose_result_json_file(RUN_DIR)
        if not json_result:
            print("aucun result choisi — fin")
            return None
    sim_nbs = rc.choisir_sur_carte(json_result)
    if not sim_nbs:
        print("aucun comportement sélectionné")
        return None
    d = json.load(open(json_result))
    runs = {r.get("sim_nb"): r for r in d.get("all_runs", [])}
    seeds = [runs[sn]["params"] for sn in sim_nbs if sn in runs]
    if not seeds:
        print("sim_nb introuvables dans le result")
        return None
    dest = GEP_DIR or GEP
    SEEDS = get_newseed_dir_name(dest)
    name = f"seeds_carte_{'_'.join(str(s) for s in sim_nbs[:4])}{'_et' + str(len(sim_nbs)-4) if len(sim_nbs) > 4 else ''}.json"
    seeds_json = os.path.join(SEEDS, name)
    json.dump({"seeds": seeds,
               "source": f"sélection sur carte de {len(seeds)} comportements "
                         f"de {d.get('run_dir', '?')} ({os.path.basename(json_result)})"},
              open(seeds_json, "w"), indent=1)
    print(f"seeds écrit ({len(seeds)} graines):", seeds_json)
    return SEEDS, seeds_json



# ============================================================================
# Tests des Affernces Ia Ib et contrôle par Gamma des Ia
# ============================================================================
ramp_speed = 300
ramp_apmlitude = 100
conditions = "ref,stat0,dyn0,statx2,dynx2"

def get_newramp_dir_name(RUN_DIR):
    nom_ramp = f'ramp_Speed{str(ramp_speed)}_Amp{str(ramp_apmlitude)}'
    RAMP_DIR = RUN_DIR + "/rampes/" + nom_ramp
    n = 0
    while os.path.exists(RAMP_DIR):
        n += 1
        RAMP_DIR = RUN_DIR + "/rampes/" + f"{nom_ramp}_{n}"
    os.makedirs(RAMP_DIR)
    return RAMP_DIR    


def launch_test_afferents():
    RAMP_DIR =get_newramp_dir_name(RUN_DIR)
    cmd = (f'"{sys.executable}" rampes_gamma.py '
           f'--vitesse "{ramp_speed}" '
           f'--amplitude "{ramp_apmlitude}" '
           f'--conditions "{conditions}" '
           f'--outdir "{RAMP_DIR}"')
    r = subprocess.run(cmd, cwd=SCRIPTS)


def execute_ramp_test_Luca(modeldir):
    
    chemin_json = Path(modeldir) / "json" / "V0.json"
    
    mvt_dur = 2
    ExtGammaDyn_Frq = 50
    ExtGammaStat_Frq = 50
    FlxFammaDyn_Frq = 50
    FlxGammaStat_Frq = 50
    
    nom_fic = (f'gammaControl_Mvtdur{str(mvt_dur)}'
               f'_ExtGD{str(ExtGammaDyn_Frq)}_ExtGS{str(ExtGammaStat_Frq)}'
               f'_FlxGD{str(FlxFammaDyn_Frq)}_FlxGS{str(FlxGammaStat_Frq)}'
               )
    nom_fichier = nom_fic + ".png"
    dossier_tests = Path(modeldir) / "Tests"
    path_test = os.path.join(dossier_tests, nom_fichier)
    n = 0
    while os.path.exists(path_test):
        n += 1
        path_test = os.path.join(dossier_tests, f"{nom_fic}_{n}.png")
    
    nom_fichier = f"{nom_fic}_{n}.png"
    dossier_unit_test = Path(r"\labo\Simulations\_Py3_Simuls\GEP\GEP_Tout_Python_DC\Scripts\MyProj\Unit_test")
    script = dossier_unit_test / "spindleDC.py"
    dossier_tests = Path(modeldir) / "Tests"
    dossier_tests.mkdir(parents=True, exist_ok=True)
    
    entrees = "\n".join([
        str(mvt_dur),           # durée du mouvement en s
        str(ExtGammaDyn_Frq),   # gamma dynamique extenseur
        str(ExtGammaStat_Frq),     # gamma statique extenseur
        str(FlxFammaDyn_Frq),     # gamma dynamique fléchisseur
        str(FlxGammaStat_Frq),     # gamma statique fléchisseur
    ]) + "\n"
    environnement = os.environ.copy()
    environnement["PYTHONPATH"] = (
        str(Path(modeldir).parents[1] / "Scripts" / "MyProj" / "slr_components")
        + os.pathsep
        + environnement.get("PYTHONPATH", "")
    )
    resultat = subprocess.run(
        [sys.executable, str(script),
         str(dossier_tests), nom_fichier, str(chemin_json)],
        input=entrees,
        text=True,
        capture_output=True,
        env=environnement
    )
    print(resultat.stdout)
    print(resultat.stderr)
    if resultat.returncode != 0:
        raise RuntimeError(f"spindleDC.py a échoué avec le code {resultat.returncode}")
    
    
        
   
# ==========================================================================
#                                   MAIN
# ==========================================================================
if __name__ == '__main__':
    previoussimdir = read_model_dir()
    root = tk.Tk()
    root.withdraw()
    modeldir = filedialog.askdirectory(parent=root,
                                       initialdir=previoussimdir,
                                       title='Select model directory')
    root.destroy()
    if len(modeldir ) > 0:
        print("You chose %s" % modeldir)
        
    if modeldir != "":
        save_model_dir(modeldir)
    modeldir = read_model_dir()
        
    SIM = os.path.split(modeldir)[0]
    MODEL_ROOT = os.path.split(SIM)[0]
    SCRIPTS = MODEL_ROOT + "/Scripts"
    MODEL = modeldir + "/json/V0.json"
    GEP =  modeldir + "/GEP"
    RUN_DIR = GEP
    NOM_RUN = os.path.split(RUN_DIR)[-1]
    FAMILY = RUN_DIR + "/" + NOM_RUN + "_family.csv"
    RESULT = RUN_DIR + "/result.json"
    
    sys.path.insert(0,SCRIPTS)
    #os.chdir(SCRIPTS)
    sys.path.insert(0,"c:\\labo\\simulations\\_py3_simuls\\gep\\gep_tout_python_dc\\scripts")

    MYPROJ = SCRIPTS + "/MyProj"
    SLR_COMPONENTS = MYPROJ + "/slr_components"
    COMPONENTS = MYPROJ + "/slr_components/components"
    UNIT_TEST = MYPROJ + "/Unit_test"
    sys.path.insert(0,SLR_COMPONENTS)
    sys.path.insert(0,UNIT_TEST)
    
    
    backend = gpb.PyBackend(modeldir + '/json/V0.json')
    ajustables = backend.get_adjustable_params()
    print(f"{len(ajustables)} ajustables")
    
    #import explore_traj
    
    err_thr = 1
    ampl_min = 0
    
    """
    #=========================================================================
    # to run a specific behvior, launch the following commands
    #=========================================================================
    RUN_DIR = choose_RUNDIR(GEP)
    NOM_RUN = os.path.split(RUN_DIR)[-1]
    FAMILY = RUN_DIR + "/" + NOM_RUN + "_family.csv"
    RESULT = RUN_DIR + "/result.json"
    DIR = RUN_DIR + "/chartGraphs"
    json_result = choose_result_json_file(RUN_DIR)
    courbes = choisir_courbes()
    sim_nb = None
    
    sim_nb = choose_run_number(json_result)
    
    
    traj, meta = charge_run(json_result, sim_nb=sim_nb, model=MODEL,
                            jit=True, top=50)
    pathname = get_incr_outname(DIR, f"traj_sim{meta['sim_nb']}.png")
    fig = trace(traj, courbes, meta, out_png=pathname)
    
    
    
    #=========================================================================
    #           improve x0 (for CMAes)
    #=========================================================================
    x0_path_name = choose_x0(GEP)
    run_and_graph_x0(x0=x0_path_name, model=MODEL, jit=True)
    
    x0_path_name = choose_x0(GEP)
    explore_x0(x0=x0_path_name, model=MODEL, jit=True)
    
    
    #=========================================================================   
    # to run a cmaes from a X0. DIROUT is created automatically
    #=========================================================================    
    x0_path_name = choose_x0(GEP)
    variables_cmaes = ["sigma", "nb_runs"]
    valeurs_cmaes = recuperer_valeurs(variables_cmaes,
                                {"sigma": 0.01,  "nb_runs": 1000})
    print(valeurs_cmaes)
    sigma = float(valeurs_cmaes)["sigma"]
    nb_runs = int(valeurs_cmaes)["nb_runsa"]
    DIROUT_cmaes = launch_CMAesB(sigma, nb_runs, workers,
                                 x0_path_name, jit=True)
    
    
    #=========================================================================
    #        create seeds from x0  or from result_json (for rGEP)
    #=========================================================================
    # to create a seeds file (json) in its directory, from selected x0
    SEEDS, seeds_file_name = create_seeds_from_x0(GEP)
    
    
    # to create a seeds file (json) in its directory, from a result json file
    json_result = choose_result_json_file(RUN_DIR)
    SEEDS, seeds_file_name = build_seeds_file(json_result, GEP)

    
    #=========================================================================   
    # to run a rGEP from a seeds. DIROUT is created automatically
    #=========================================================================
    SEEDS, seeds_file_name = choose_seeds_file(RUN_DIR)
    variables = ["err_thr", "span", "nb_extends"]
    valeurs = recuperer_valeurs(
        variables,
        {"err_thr": 1, "span": 0.5, "nb_extends": 300})
    print(valeurs)
    err_thr = float(valeurs["err_thr"])
    span = float(valeurs["span"])
    nb_extends = int(valeurs["nb_extends"])
    DIROUT = launch_rGEP(MODEL, seeds_file_name, GEP, err_thr, span,
                         nb_extends, jit=True)
    RUN_DIR = DIROUT
    
    
    # to build the behaviour map
    RUN_DIR = choose_RUNDIR(GEP)
    graph_comportements(RUN_DIR, err_thr)
    
    
        
    #=========================================================================
    #    v4 : sélection des comportements SUR LA CARTE (rejeux_carte)
    #=========================================================================
    courbes = choisir_courbes()
    RUN_DIR = choose_RUNDIR(GEP)
    json_result = choose_result_json_file(RUN_DIR)
    sim_nbs = rc.choisir_sur_carte(json_result, err_thr, ampl_min)
    print(f'{len(sim_nbs)} behaviors selected')
    rc.rejouer_selection(json_result, sim_nbs, courbes=courbes,
                             jit=True, sauver_npz=True)
    
    # la carte interactive -> le rejeu des sélectionnés (PNG + npz + journal)
    faits = choisir_et_rejouer(RUN_DIR)
    
    # la carte interactive -> les PARAMÈTRES des sélectionnés en x0 (pour CMA)
    x0_path = selection_vers_x0(RUN_DIR)
    
    # la carte interactive -> les PARAMÈTRES sélectionnés en seeds (pour rGEP)
    SEEDS, seeds_file_name = selection_vers_seeds(RUN_DIR)
    
    
    """