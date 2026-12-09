#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""creer_seeds.py — Créer un fichier "seeds_..." à partir d'une série de
fichiers x0_... présents dans un répertoire, et le sauver dans un répertoire
dont on donne l'emplacement et le nom (Daniel 25 nov).

Usage Spyder :
  import creer_seeds as cs
  cs.creer_seeds(r"C:\...\GEP\mes_graines",          # le répertoire des x0_
                 r"C:\...\GEP\seeds03",              # le répertoire destination
                 "seeds_errthr1.json",               # le nom du fichier seeds
                 source="les 10 mécanismes base7-16DC (Daniel 24 nov)")
  # ou le dialog :
  cs.main()

Usage console :
  python creer_seeds.py --src C:\GEP_python\...\mes_x0 --dst C:\...\GEP\seeds03 ^
        --name seeds_errthr1.json --source "origine..."

Ce que fait le script :
  1. lit tous les x0_*.json du répertoire source (52 params chacun) ;
  2. écrit <dst>/<name> au format multi {"seeds": [...], "source": "..."} ;
  3. écrit <dst>/README.txt : l'origine, la date, la liste des x0 sources ;
  4. vérifie que tous les x0 ont bien 52 paramètres (avertit sinon).

Le répertoire destination est créé s'il n'existe pas (ex : seeds03).
"""
import sys, os, json, glob, shutil, tempfile, argparse
from datetime import datetime


def creer_seeds(src, dst, name="seeds.json", source="", pattern="x0_*.json",
                verbose=True):
    """Créer <dst>/<name> depuis les x0_*.json de <src> + un README d'origine.

    src     : le répertoire contenant les fichiers x0_*.json
    dst     : le répertoire destination (créé s'il n'existe pas, ex seeds03)
    name    : le nom du fichier seeds (ex seeds_errthr1.json)
    source  : le texte d'origine (inscrit dans le json ET le README)
    pattern : le motif des fichiers x0 (défaut x0_*.json)

    Retourne (le chemin du json écrit, le nombre de graines).
    """
    if not os.path.isdir(src):
        raise SystemExit(f"répertoire source absent: {src}")

    # les x0 sources (triés pour la reproductibilité)
    fichiers = sorted(glob.glob(os.path.join(src, pattern)))
    if not fichiers:
        raise SystemExit(f"aucun fichier {pattern} dans {src}")

    seeds, noms_ok, noms_ko = [], [], []
    for f in fichiers:
        try:
            d = json.load(open(f))
            params = d.get("params", d)     # le format plat ou {"params": ...}
            if len(params) != 52:
                noms_ko.append((os.path.basename(f), f"{len(params)} params"))
                continue
            seeds.append(params)
            noms_ok.append(os.path.basename(f))
        except Exception as e:
            noms_ko.append((os.path.basename(f), str(e)[:60]))

    if verbose:
        print(f"{len(noms_ok)} graines valides (52 params)")
        for n in noms_ok:
            print("  +", n)
        if noms_ko:
            print(f"{len(noms_ko)} fichiers REJETÉS:")
            for n, r in noms_ko:
                print("  -", n, "->", r)

    # le répertoire destination (créé s'il n'existe pas)
    os.makedirs(dst, exist_ok=True)

    # le json multi-graines
    out_json = os.path.join(dst, name)
    meta: dict = {"seeds": seeds}
    if source:
        meta["source"] = source
    json.dump(meta, open(out_json, "w"), indent=1)
    if verbose:
        print("JSON:", out_json, f"({len(seeds)} graines)")

    # le README d'origine (la convention RAPPORT point 6.1)
    date = datetime.now().strftime("%d/%m/%Y %H:%M")
    readme = os.path.join(dst, "README.txt")
    with open(readme, "w", encoding="utf-8") as f:
        f.write(f"Origine des graines — créé le {date}\n")
        f.write("=" * 60 + "\n")
        if source:
            f.write(f"Source : {source}\n")
        f.write(f"Répertoire source : {os.path.abspath(src)}\n")
        f.write(f"Nombre de graines  : {len(seeds)}\n")
        f.write(f"Format             : multi-graines ({{'seeds': [...52 params]}})\n")
        f.write("\nLes x0 sources :\n")
        for n in noms_ok:
            f.write(f"  + {n}\n")
        if noms_ko:
            f.write("\nLes fichiers rejetés :\n")
            for n, r in noms_ko:
                f.write(f"  - {n} -> {r}\n")
    if verbose:
        print("README:", readme)

    return out_json, len(seeds)


def main(src=None, dst=None, name=None, source=None, pattern="x0_*.json"):
    """Le DIALOG complet: la liste des x0 cochable, le nom et l'origine éditables
    (Daniel 25 nov). Le mode console: --src --dst --name --source --pattern."""
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox

    rac = tk.Tk()
    rac.title("Créer un fichier seeds_")
    rac.geometry("780x620")

    v_src = tk.StringVar(value=src or "")
    v_dst = tk.StringVar(value=dst or "")
    v_name = tk.StringVar(value=name or "seeds.json")
    v_source = tk.StringVar(value=source or "")
    v_pattern = tk.StringVar(value=pattern)
    sel_x0 = {}          # nom de fichier -> BooleanVar

    # ---- la frame scrollable des x0 (CREÉE TÔT, une seule fois) ----
    inner = None
    cvs = None

    def maj_compte(*_):
        n = sum(1 for v in sel_x0.values() if v.get())
        l_compte.config(text=f"{n}/{len(sel_x0)} x0 sélectionnés")

    def remplir_liste():
        """Vider inner et remplir avec les x0_*.json du répertoire."""
        if inner is None:
            return
        for w in inner.winfo_children():
            w.destroy()
        sel_x0.clear()
        src_dir = v_src.get()
        if not os.path.isdir(src_dir):
            return
        fichiers = sorted(glob.glob(os.path.join(src_dir, v_pattern.get())))
        for f in fichiers:
            nom = os.path.basename(f)
            sel_x0[nom] = tk.BooleanVar(value=True)
            ttk.Checkbutton(inner, text=nom,
                            variable=sel_x0[nom]).pack(anchor="w", padx=16)
        maj_compte()

    def choisir_src():
        chemin = filedialog.askdirectory(title="Répertoire des x0_*.json")
        if chemin:
            v_src.set(chemin)
            remplir_liste()

    def tout(val):
        for v in sel_x0.values():
            v.set(val)
        maj_compte()

    # ---- le layout ----
    tk.Label(rac, text="1. Répertoire des x0_*.json",
             font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
    fr1 = tk.Frame(rac); fr1.pack(fill="x", padx=10)
    tk.Entry(fr1, textvariable=v_src, width=70).pack(side="left", fill="x", expand=True)
    tk.Button(fr1, text="Parcourir…", command=choisir_src).pack(side="left", padx=4)

    tk.Label(rac, text="2. Sélection des x0 (tout cochés par défaut)",
             font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
    fr_barre = tk.Frame(rac); fr_barre.pack(fill="x", padx=10)
    l_compte = tk.Label(fr_barre, text="0 x0 sélectionnés")
    l_compte.pack(side="right")
    tk.Button(fr_barre, text="Tout cocher", command=lambda: tout(True)).pack(side="left", padx=2)
    tk.Button(fr_barre, text="Tout décocher", command=lambda: tout(False)).pack(side="left", padx=2)

    cvs = tk.Canvas(rac, height=220)
    sb = ttk.Scrollbar(rac, orient="vertical", command=cvs.yview)
    inner = ttk.Frame(cvs)
    inner.bind("<Configure>", lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
    cvs.create_window((0, 0), window=inner, anchor="nw")
    cvs.configure(yscrollcommand=sb.set)
    cvs.pack(fill="both", expand=True, padx=10, pady=4)
    sb.pack(side="left", fill="y")

    tk.Label(rac, text="3. Répertoire destination (ex GEP/seeds03 — créé si absent)",
             font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
    fr2 = tk.Frame(rac); fr2.pack(fill="x", padx=10)
    tk.Entry(fr2, textvariable=v_dst, width=70).pack(side="left", fill="x", expand=True)
    def choisir_dst():
        chemin = filedialog.askdirectory(title="Répertoire destination")
        if chemin: v_dst.set(chemin)
    tk.Button(fr2, text="Parcourir…", command=choisir_dst).pack(side="left", padx=4)

    tk.Label(rac, text="4. Nom du fichier seeds (ex seeds_errthr1.json)",
             font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
    tk.Entry(rac, textvariable=v_name, width=40).pack(anchor="w", padx=10)

    tk.Label(rac, text="5. Origine de la (des) graine(s) — inscrit dans le json et le README",
             font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
    txt = tk.Text(rac, height=4, width=90)
    txt.pack(fill="x", padx=10, pady=2)
    if source:
        txt.insert("1.0", source)

    def valider():
        if not os.path.isdir(v_src.get()):
            messagebox.showwarning("Répertoire source", "Le répertoire source n'existe pas.")
            return
        if not v_dst.get():
            messagebox.showwarning("Destination", "Le répertoire destination est requis.")
            return
        if not v_name.get():
            messagebox.showwarning("Nom", "Le nom du fichier seeds est requis.")
            return
        coche = [n for n, v in sel_x0.items() if v.get()]
        if not coche:
            messagebox.showwarning("Sélection", "Aucun x0 sélectionné.")
            return
        import tempfile, shutil
        tmp = tempfile.mkdtemp()
        for n in coche:
            shutil.copy(os.path.join(v_src.get(), n), os.path.join(tmp, n))
        origine = txt.get("1.0", "end").strip()
        try:
            out, n_seeds = creer_seeds(tmp, v_dst.get(), v_name.get(),
                                       source=origine, pattern=v_pattern.get())
        except SystemExit as e:
            messagebox.showerror("Erreur", str(e))
            return
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        messagebox.showinfo("Créé", f"{out}\n{n_seeds} graines")
        rac.destroy()

    fr_btn = tk.Frame(rac); fr_btn.pack(fill="x", pady=8)
    tk.Button(fr_btn, text="Créer le fichier seeds", command=valider,
              font=("Arial", 10, "bold")).pack(pady=4)

    # remplir la liste a l ouverture si le src est fourni (APRES le layout)
    if v_src.get() and os.path.isdir(v_src.get()):
        remplir_liste()
    rac.mainloop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="Créer un fichier seeds_... depuis une série de x0_*.json\n"
                    "(sans arguments: le DIALOG complet — la liste des x0, le nom, l'origine)")
    ap.add_argument("--src", default=None, help="le répertoire des x0_*.json (mode console)")
    ap.add_argument("--dst", default=None, help="le répertoire destination (ex GEP/seeds03)")
    ap.add_argument("--name", default=None, help="le nom du fichier seeds (ex seeds_errthr1.json)")
    ap.add_argument("--source", default=None, help="l'origine des graines (json + README)")
    ap.add_argument("--pattern", default=None, help="le motif des fichiers x0")
    a = ap.parse_args()
    if a.src and a.dst and a.name:
        # le mode console: direct (le meme comportement qu avant)
        creer_seeds(src=a.src, dst=a.dst, name=a.name,
                    source=a.source or "", pattern=a.pattern or "x0_*.json")
    else:
        # le mode DIALOG: la liste des x0 cochable, le nom et l origine editables
        main(src=a.src, dst=a.dst, name=a.name, source=a.source,
             pattern=a.pattern or "x0_*.json", dialog=True)
