# -*- coding: utf-8 -*-
"""
Created on Tue Oct 20 15:20:12 2026

@author: Daniel.Cattaert
"""

import os, sys, json
import numba
import numpy as np
import cma
import matplotlib
import shutil
import matplotlib.pyplot as plt 

import argparse
import json
import csv
from pathlib import Path

import subprocess
import importlib

import re
import tkinter as tk
from tkinter import filedialog
from tkinter import messagebox

import gep_backend as gpb


global verbose
verbose = 0  # level of details printed in the console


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


def graph_bhvMap(RUN_DIR):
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
    out = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_comportements.png'
    fig.savefig(out, dpi=130)
    print("carte:", out)



def choose_number(liste, message="choose a run number :"):
    """Affiche une liste numérotée et retourne l'élément choisi."""

    if not liste:
        print("Empty list.")
        return None
    print("\nListe available :")
    for i, element in enumerate(liste, start=1):
        print(f"{i:3d}. {element}")
    while True:
        reponse = input(message).strip()
        try:
            numero = int(reponse)
        except ValueError:
            print("Enter an integer, please!!!.")
            continue
        if 1 <= numero <= len(liste):
            return liste[numero - 1], numero
        print(f"Numéro invalide. Entrez un nombre entre 1 et {len(liste)}.")


def exec_run(num):
    parser = argparse.ArgumentParser(
        description="Exécute une simulation à partir d'un fichier CSV."
    )

    parser.add_argument(
        "--csv",
        type=Path,
        required=True,
        help="Fichier CSV d'entrée contenant les paramètres."
    )

    parser.add_argument(
        "--result",
        type=Path,
        required=True,
        help="Fichier JSON de sortie contenant les résultats."
    )

    parser.add_argument(
        "--num",
        type=int,
        required=True,
        help="Numéro de la ligne ou de la condition à simuler."
    )

    args = parser.parse_args()

    # Les arguments sont maintenant disponibles ici :
    print(f"Fichier CSV : {args.csv}")
    print(f"Fichier résultat : {args.result}")
    print(f"Numéro : {args.num}")

    # Exemple : vérifier que le fichier d'entrée existe
    if not args.csv.exists():
        raise FileNotFoundError(f"Fichier CSV introuvable : {args.csv}")

    # Exemple : lire le CSV et sélectionner la ligne num
    with open(args.csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not (0 <= args.num < len(rows)):
        raise IndexError(
            f"--num doit être compris entre 0 et {len(rows) - 1}"
        )

    parameters = rows[args.num]
    print("Paramètres sélectionnés :", parameters)

    # Ici, vous lanceriez votre simulation avec parameters
    # trajectory = backend.run(...)
    # result = {...}

    # Exemple : écrire un résultat JSON
    result = {
        "csv_file": str(args.csv),
        "row_number": args.num,
        "parameters": parameters,
        "status": "simulation_placeholder",
    }

    with open(args.result, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"Résultats écrits dans : {args.result}")



    

"""
def choose_run_number(json_result):
    d = json.load(open(json_result))
    fam = d["family"]
    # les 16 graines strictement valides (varmse<1), classées par err:
    
    #strict = sorted((f for f in fam if f["varmse"] < 1),
    #                key=lambda f: f["err"])
    #for i, f in enumerate(fam):
    #    if f in strict[:10]:
    #        b = f["bhv"]
    #        print(f"run {i}: err={f['err']:.2f} varmse={f['varmse']:.3f} "
    #              f"ampl={b['amplitude']:.0f}° speed={b['max_speed']:.0f}°/s")
    
    strict =  sorted((i for i, f in enumerate(fam) if f["varmse"] < 1),
                     key=lambda i: fam[i]["err"])
    lst_run = []
    lst_data = []
    for rang, i in enumerate(strict[:10], start=1):
        f = fam[i]
        b = f["bhv"]
        lst_run.append(i)
        lst_data.append(f"run {i}: "
                        f"err={f['err']:.2f} "
                        f"varmse={f['varmse']:.3f} "
                        f"ampl={b['amplitude']:.0f}° "
                        f"speed={b['max_speed']:.0f}°/s")
        print(
            f"run {i}: "
            f"err={f['err']:.2f} "
            f"varmse={f['varmse']:.3f} "
            f"ampl={b['amplitude']:.0f}° "
            f"speed={b['max_speed']:.0f}°/s"
        )
    number, i = choose_number(lst_run)
    print(lst_data[i-1])
    return number
"""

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


def build_fam(json_result):
    d = json.load(open(json_result))
    fam = d["all_runs"]
    # les 16 graines strictement valides (varmse<1), classées par err:
    strict =  sorted((i for i, f in enumerate(fam) if f["varmse"] < 10),
                     key=lambda i: fam[i]["err"])
    lst_run = []
    lst_data = []
    for rang, i in enumerate(strict[:10], start=1):
        f = fam[i]
        b = f["bhv"]
        lst_run.append(i)
        lst_data.append(f"run {i}: "
                        f"err={f['err']:.2f} "
                        f"varmse={f['varmse']:.3f} "
                        f"ampl={b['amplitude']:.0f}° "
                        f"speed={b['max_speed']:.0f}°/s")
    result = {"valeur": None}


def choose_run_number(json_result):
    d = json.load(open(json_result))
    fam = d["all_runs"]
    # les 16 graines strictement valides (varmse<1), classées par err:
    strict =  sorted((i for i, f in enumerate(fam) if f["varmse"] < 1000),
                     key=lambda i: fam[i]["err"])
    lst_run = []
    lst_data = []
    for rang, i in enumerate(strict[:20], start=1):
        f = fam[i]
        b = f["bhv"]
        lst_run.append(i)
        lst_data.append(f"rang {i}: "
                        f"err={f['err']:.2f} "
                        f"varmse={f['varmse']:.3f} "
                        f"ampl={b['amplitude']:.0f}° "
                        f"speed={b['max_speed']:.0f}°/s ")
        #                f"mse={f['mse_cible']:.3f} "
        #                f"mse_err={f['CMA_err']:.2f} ")
    result = {"valeur": None}

    def valider(event=None):
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning(
                "No choice made",
                "Plesae select a run."
            )
            return
        index = selection[0]
        result["valeur"] = listbox.get(index)
        fenetre.destroy()

    titre = "choose a run"
    fenetre = tk.Tk()
    fenetre.title(titre)
    fenetre.geometry("600x400")
    tk.Label(
        fenetre,
        text="Sélect a run :",
        font=("Arial", 11)
    ).pack(pady=10)
    listbox = tk.Listbox(
        fenetre,
        selectmode=tk.BROWSE,
        font=("Consolas", 11),
        height=15,
        width=80
    )
    listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    for chaine in lst_data:
        listbox.insert(tk.END, chaine)

    tk.Button(
        fenetre,
        text="Valider",
        command=valider
    ).pack(pady=10)
    listbox.bind("<Double-1>", valider)
    fenetre.bind("<Return>", valider)
    fenetre.mainloop()
    choix = result["valeur"]
    if choix is not None:
        match = re.search(r"run\s+(\d+)", choix)
    if match:
        number = int(match.group(1))
        print(f"rang du run sélectionné : {number}")

    return number
    

def run_bhv(json_result, number):
    d = json.load(open(json_result))
    fam = d["all_runs"]
    entry = fam[number]
    backend.set_params(entry["params"])
    traj = backend.run(collect_all_neurons=True)
    
    # A4. Exploration rapide dans la console Spyder :
    print("clés de la trajectoire:", sorted(traj.keys()))
    print("Vm FlxAlpha (0-100ms):", traj["vm_all"]["FlxAlpha"][:10000:1000])
    plt.plot(traj["time"], traj["angle_deg"]); plt.xlabel("t (s)")
    plt.ylabel("angle coude (°)"); plt.title(f"run {number}"); plt.show()


    cmd = (f'"{sys.executable}" run_behaviour.py '
       f'--csv "{FAMILY}" --result "{RESULT}" --num {number} '
       f'--outdir "{RUN_DIR}"')
    print("lancement:", cmd)
    subprocess.run(cmd, shell=True)
    # -> GEPChart285.csv (Vm des 24 neurones à pas 10 ms) + GEPChart285.png

# ============================================================================
# lancer un CMAes à partir ce v0.json
# ============================================================================
sigma = 0.03
workers = 12
nb_runs = 1000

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

# depuis console Anaconda:
# python cmaes_python.py --nb-runs 1000 --sigma 0.1 --workers 12 --jit --out ..\Simulations\mod52par_with_Ia_Ib\GEP\CMAes_station1\cmaes_result.json    
"""
def launch_CMAes(sigma, nb_runs, workers, jit=True):
    DIROUT = get_newCMAes_dir_name(GEP, sigma, nb_runs)
    out_json = os.path.join(DIROUT, "cmaes_result.json")
    cmd = [sys.executable, os.path.join(SCRIPTS, "cmaes_python.py"),
           "--nb-runs", str(nb_runs), "--sigma", str(sigma),
           "--pop", "12", "--workers", str(workers),
           "--out", out_json]
    if jit and jit_ok:
        cmd.append("--jit")
    print("lancement:", " ".join(cmd), flush=True)
    # run BLOQUANT, sortie AFFICHÉE en direct dans la console:
    r = subprocess.run(cmd, cwd=SCRIPTS)      # cwd=SCRIPTS résout le modèle relatif
    print("terminé, code", r.returncode, "->", out_json)
"""



def launch_CMAes(sigma, nb_runs, workers):
    DIROUT = get_newCMAes_dir_name(GEP, sigma, nb_runs)
    out_json = os.path.join(DIROUT, "cmaes_result.json")
    cmd = [sys.executable, os.path.join(SCRIPTS, "cmaes_python.py"),
           "--nb-runs", str(nb_runs), "--sigma", str(sigma),
           "--pop", "12", "--workers", str(workers), "--jit",
           "--out", out_json]
    print("lancement:", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=SCRIPTS)   # blocant, progression visible en direct
    print("terminé ->", out_json)
    
    
"""    
def launch_CMAes(sigma, nb_runs, workers):
    DIROUT =  get_newCMAes_dir_name(GEP, sigma, nb_runs)
    cmd = (f'"{sys.executable}" cmaes_station.py '
           f'--nb-runs "{nb_runs}" --sigma "{sigma}" --workers "{workers}" '
           f'--out "{os.path.join(DIROUT, "cmaes_station_result.json")}"') 
    print("lancement:", cmd)
    subprocess.run(cmd, shell=True)
"""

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
    nbtxt = str(seedsdirNb)
    newSeedsFolder_name = "seeds_" + nbtxt
    SEEDS = GEP + "/" + newSeedsFolder_name
    if not os.path.exists(SEEDS):
        os.makedirs(SEEDS)
    return SEEDS


def get_seeds(json_result, GEP):
    SEEDS = get_newseed_dir_name(GEP)
    d = json.load(open(json_result))
    fam = d["all_runs"]
    seeds = [f["params"] for f in fam if f["err"] < 15]
    save_dir = os.path.split(json_result)[0]
    seed_file_name = "seeds_0_err15.json"
    seeds_json = save_dir + "/" + seed_file_name   
    json.dump({"seeds": seeds,
        "source": f"graines err<15 de {os.path.basename(RESULT)}"},
        open(seeds_json, "w"),
        indent=1)
    print(f"seeds_2_err15.json: {len(seeds)} graines")
    shutil.copy(seeds_json, SEEDS, seed_file_name)

# ============================================================================
# Lancer un rGEP multi-graines (gros budget -> plutôt en console)
# ============================================================================
err_thr = 15
span = 5
nb_extends = 10
def get_newrGEP_dir_name(SEEDS, GEP, err_thr, span):
    dir_seed_name = os.path.split(SEEDS)[-1]
    dir_GEPname = "GEP_" + dir_seed_name + "_span" + str(span) + "_err" + str(err_thr)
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

def launch_rGEP(SEEDS, seed_file_name, GEP, err_thr, span, nb_extends):
    DIROUT = get_newrGEP_dir_name(SEEDS, GEP, err_thr, span)
    OUTJSON = DIROUT + "/rgep_multi15_result.json"
    cmd = (f'"{sys.executable}" rgep_python.py '
           f'--x0 "{os.path.join(SEEDS, seed_file_name)}" '
           f'--err-thr "{err_thr}" --span "{span}" --nb-extend "{nb_extends}" '
           f'--workers 12 '
           f'--out "{OUTJSON}" ')
           # f'> rgep_multi15_out.txt 2>&1')
    print("lancement:", cmd)
    subprocess.run(cmd, shell=True)
    

# ============================================================================
# Tests des Affernces Ia Ib et contrôle par Gamma des Ia
# ============================================================================
ramp_speed = 60
ramp_apmlitude = 60
conditions = "ref,dynx2"
def launch_test_affrents():
    cmd = (f'"{sys.executable}" rampes_gamma.py '
           f'--vitesse "{ramp_speed}" '
           f'--amplitude "{ramp_apmlitude}" '
           f'--conditions "{conditions}" ')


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
    
    root = tk.Tk()
    root.withdraw()
    RUN_DIR = filedialog.askdirectory(parent=root,
                                      initialdir=GEP,
                                      title='Select run directory')
    root.destroy()
    NOM_RUN = os.path.split(RUN_DIR)[-1]
    
    FAMILY = RUN_DIR + "/" + NOM_RUN + "_family.csv"
    RESULT = RUN_DIR + "/" + NOM_RUN + "_result.json"
    
    sys.path.insert(0,SCRIPTS)

    
    backend = gpb.PyBackend(modeldir + '/json/V0.json')
    ajustables = backend.get_adjustable_params()
    print(f"{len(ajustables)} ajustables")
    
    """
    # to run a specific behvior, launch the following commands
    json_result = choose_result_json_file(RUN_DIR)
    number = choose_run_number(json_result)
    run_bhv(json_result, number)
    """