#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
explore_traj.py — Rejeu d'un run (par sim_nb) avec:
  1. un SÉLECTEUR de courbes (cases à cocher tkinter) sur le traj JIT
  2. la sauvegarde optionnelle du traj complet en .npz
     ("chart" + str(sim_nb) + ".npz", nom proposé, incrémenté si existe)

GROUPES et COURBES sont des variables de module (def_groupes()/def_courbes())
pour pouvoir les importer depuis un autre script :
  import explore_traj as et
  from explore_traj import GROUPES, COURBES

Usage Spyder :
  import explore_traj as et
  et.main()                       # -> demande fichier résultat + sim_nb + tracé
  et.main(jit=False)              # idem avec le backend RÉFÉRENCE (plus lent)
  # ou programmatique:
  traj, meta = et.charge_run(r"..\Simulations\mod52IaIbNew\GEP\seeds_0\seeds_0_err1.json", 62)
  et.trace(traj, courbes=['Vm FlxAlpha', 'angle', 'Ia FlxSpindle'])
  et.sauve_traj(traj, meta, r"...\GEP\rejeux")   # chart<sim_nb>.npz

Recharger un traj sauvé :
  traj, meta = et.charge_npz(r"...\rejeux\chart62.npz")
"""
import sys, os, json
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = _HERE                      # le script vit dans Scripts/
_RACINE = os.path.normpath(os.path.join(_HERE, '..'))

import numpy as np
import matplotlib.pyplot as plt

DEFAULT_RESULT = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew', 'GEP', 'seeds_0',
    'seeds_0_err1.json')
DEFAULT_MODEL = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew', 'json', 'V0.json')
DEFAULT_OUTDIR = os.path.join(
    _RACINE, 'Simulations', 'mod52IaIbNew', 'GEP', 'rejeux')


def def_groupes():
    GROUPES = {  # sélection par groupe (cases à cocher de premier niveau)
        'angle':        ['angle'],
        'MN alpha':     ['Vm FlxAlpha', 'Vm ExtAlpha'],
        'MN gamma':     ['Vm FlxGammaDyn', 'Vm ExtGammaDyn',
                         'Vm FlxGammaStat', 'Vm ExtGammaStat'],
        'Int Ib':       ['Vm FlxIbInt', 'Vm ExtIbInt'],
        'Int Ia':       ['Vm FlxIaInt', 'Vm ExtIaInt'],
        'Renshaw':      ['Vm FlxRenshaw', 'Vm ExtRenshaw'],
        'PN':           ['Vm FlxPn', 'Vm ExtPn'],
        'PNPre':        ['Vm FlxPNPre', 'Vm ExtPNPre'],
        'Afférents Ia': ['Vm FlxIa', 'Vm ExtIa'],
        'Afférents Ib': ['Vm FlxIb', 'Vm ExtIb'],
        'Spindles Ia':  ['Ia FlxSpindle', 'Ia ExtSpindle'],
        'GTO Ib':       ['Ib GTO Flx', 'Ib GTO Ext'],
        'Tensions':     ['T Fléchisseur', 'T Extenseur'],
    }
    return GROUPES


def def_courbes():
    # groupes de courbes proposés (nom affiché -> chemin dans le traj)
    COURBES = {
        # --- angle ---
        'angle':              ('angle_deg',),
        # --- motoneurones ---
        'Vm FlxAlpha':        ('vm_all', 'FlxAlpha'),
        'Vm ExtAlpha':        ('vm_all', 'ExtAlpha'),
        'Vm FlxGammaDyn':     ('vm_all', 'FlxGammaDyn'),
        'Vm ExtGammaDyn':     ('vm_all', 'ExtGammaDyn'),
        'Vm FlxGammaStat':    ('vm_all', 'FlxGammaStat'),
        'Vm ExtGammaStat':    ('vm_all', 'ExtGammaStat'),
        # --- interneurones ---
        'Vm FlxIaInt':        ('vm_all', 'FlxIaInt'),
        'Vm ExtIaInt':        ('vm_all', 'ExtIaInt'),
        'Vm FlxIbInt':        ('vm_all', 'FlxIbInt'),
        'Vm ExtIbInt':        ('vm_all', 'ExtIbInt'),
        'Vm FlxRenshaw':      ('vm_all', 'FlxRenshaw'),
        'Vm ExtRenshaw':      ('vm_all', 'ExtRenshaw'),
        'Vm FlxPn':           ('vm_all', 'FlxPn'),
        'Vm ExtPn':           ('vm_all', 'ExtPn'),
        'Vm FlxPNPre':        ('vm_all', 'FlxPNPre'),
        'Vm ExtPNPre':        ('vm_all', 'ExtPNPre'),
        # --- afférents ---
        'Vm FlxIa':           ('vm_all', 'FlxIa'),
        'Vm ExtIa':           ('vm_all', 'ExtIa'),
        'Vm FlxIb':           ('vm_all', 'FlxIb'),
        'Vm ExtIb':           ('vm_all', 'ExtIb'),
        'Ia FlxSpindle':      ('ia', 'FlxSpindle'),
        'Ia ExtSpindle':      ('ia', 'ExtSpindle'),
        'Ib GTO Flx':         ('ib', 'Flx'),
        'Ib GTO Ext':         ('ib', 'Ext'),
        # --- muscles ---
        'T Fléchisseur':      ('muscles', 'FlxMuscle'),
        'T Extenseur':        ('muscles', 'ExtMuscle'),
    }
    return COURBES


GROUPES = def_groupes()
COURBES = def_courbes()

# ---------------------------------------------------------------------------
# Chargement / sauvegarde
# ---------------------------------------------------------------------------

def get_run_by_sim_nb(json_result, sim_nb):
    d = json.load(open(json_result))
    for f in d["all_runs"]:
        if f.get("sim_nb") == sim_nb:
            return f
    return None


def _deduire_model(json_result):
    """Déduire le V0.json du modèle depuis le chemin du result.json :
    <racine>/Simulations/<modele>/GEP/<rGEP>/result.json
    -> <racine>/Simulations/<modele>/json/V0.json
    (le fix du 1er déc : le rejeu doit TOUJOURS utiliser le modèle du run —
    le piège du modèle du dialog, constaté par Daniel sur les runs
    friction_vortex)."""
    p = os.path.abspath(json_result)
    # remonter: result.json -> rGEP -> GEP -> <modele>
    d_gep = os.path.dirname(p)              # .../<modele>/GEP/<rGEP>
    d_modele = os.path.dirname(os.path.dirname(d_gep))   # .../<modele>
    v0 = os.path.join(d_modele, 'json', 'V0.json')
    if os.path.exists(v0):
        print("modèle déduit du result:", v0)
        return v0
    print("!! le V0 déduit introuvable:", v0, "— le DEFAULT_MODEL sera utilisé")
    return DEFAULT_MODEL


def charge_run(json_result=DEFAULT_RESULT, sim_nb=None, model=None,
               jit=True, top=20, dt=2e-4):
    """Rejoue le run et retourne (traj, meta).

    model=None (le défaut) : le V0 est DÉDUIT du chemin du result.json
    (le modèle du run — le fix du 1er déc). Passer un chemin explicite
    pour forcer un autre modèle.

    ⚠️ dt (LE fix du 4 déc, le constat Daniel : les rejeux « non valides ») :
    les campagnes tournent avec --dt 2e-4 (200 µs) qui SURCHARGE le
    globals_parameters.dt du V0 (1e-5) sans être enregistré ni dans le
    result.json ni dans le V0. Un rejeu sans surcharge rejoue donc à
    10 µs → un comportement complètement différent (sim 20709 : 102,2°/
    270°/s ok=True enregistré vs 57,1°/77°/s ok=False rejoué). dt=2e-4
    (le standard des campagnes fv) est donc appliqué PAR DÉFAUT ; passer
    dt=None pour rejouer avec le V0 tel quel.

    jit=True  : backend numba (gain ~x100, collecte 100 kHz).
    jit=False : backend de référence numpy (plus lent ; résultats pouvant
                diverger qualitativement du JIT après ~5 s sur les graines
                rapides — cf. divergence mesurée sur la sim 197 du 6 nov).
    Le backend utilisé est inscrit dans meta['backend'] et figure dans le
    titre des graphes.
    """
    import gep_backend as gpb
    if jit:
        import jit_backend as jb
    if model is None:
        model = _deduire_model(json_result)
    if sim_nb is None:
        sim_nb = choisir_sim_nb(json_result, top=top)
        if sim_nb is None:
            raise SystemExit("aucun run choisi")
    run = get_run_by_sim_nb(json_result, sim_nb)
    if run is None:
        raise SystemExit(f"sim_nb {sim_nb} introuvable dans {json_result}")
    print(f"sim_nb {sim_nb}: err={run['err']:.3f} "
          f"ampl={run['bhv']['amplitude']:.1f}° "
          f"vitesse={run['bhv']['max_speed']:.1f}°/s")
    if dt is not None:
        print(f"dt du rejeu : {dt*1e6:.0f} µs (surcharge du V0 — "
              f"le dt des campagnes)")
        with open(model) as f:
            dic_model = json.load(f)
        dic_model["globals_parameters"]["dt"] = dt
        if jit:
            b0 = gpb.PyBackend(dic_model)
        else:
            b = gpb.PyBackend(dic_model)
    else:
        if jit:
            b0 = gpb.PyBackend(model)
        else:
            b = gpb.PyBackend(model)
    if jit:
        st = jb.extract(b0, params=run['params'])
        traj = jb.run_jit(st, collect_every=1)
        backend = "JIT"
    else:
        b.set_params(run['params'])
        traj = b.run(collect_all_neurons=True)
        backend = "RÉFÉRENCE"
    meta = {"sim_nb": sim_nb, "json_result": json_result, "model": model,
            "err": run['err'], "bhv": run['bhv'], "backend": backend,
            "dt": dt}
    return traj, meta


def sauve_traj(traj, meta, outdir=DEFAULT_OUTDIR, prefixe="chart"):
    """Sauve le traj complet en npz 'chart<sim_nb>.npz' (incrémenté si existe)."""
    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(outdir, f"{prefixe}{meta['sim_nb']}")
    out = base + '.npz'
    n = 1
    while os.path.exists(out):
        out = f"{base}_{n}.npz"
        n += 1
    arrays = {"time": traj['time'],
              "angle": traj['angle'], "angle_deg": traj['angle_deg']}
    for n_name, arr in traj['vm_all'].items():
        arrays[f"vm_all/{n_name}"] = arr
    arrays["ia/FlxSpindle"] = traj['ia']['FlxSpindle']
    arrays["ia/ExtSpindle"] = traj['ia']['ExtSpindle']
    arrays["ib/Flx"] = traj['ib']['Flx']
    arrays["ib/Ext"] = traj['ib']['Ext']
    arrays["muscles/FlxMuscle"] = traj['muscles']['FlxMuscle']
    arrays["muscles/ExtMuscle"] = traj['muscles']['ExtMuscle']
    np.savez_compressed(out, _meta_json=json.dumps(
        {k: v for k, v in meta.items() if k != 'bhv'}), **arrays)
    print("traj sauvé:", out)
    return out


def charge_npz(path):
    """Recharge un .npz sauvé -> (traj, meta)."""
    z = np.load(path, allow_pickle=False)
    meta = json.loads(str(z['_meta_json']))
    def sec(prefix, names):
        return {n: z[f"{prefix}/{n}"] for n in names}
    traj = {
        "time": z['time'], "angle": z['angle'], "angle_deg": z['angle_deg'],
        "vm_all": sec('vm_all', [k.split('/')[1] for k in z.files
                                 if k.startswith('vm_all/')]),
        "ia": {"FlxSpindle": z['ia/FlxSpindle'],
               "ExtSpindle": z['ia/ExtSpindle']},
        "ib": {"Flx": z['ib/Flx'], "Ext": z['ib/Ext']},
        "muscles": {"FlxMuscle": z['muscles/FlxMuscle'],
                    "ExtMuscle": z['muscles/ExtMuscle']},
    }
    return traj, meta


# ---------------------------------------------------------------------------
# Sélecteur tkinter
# ---------------------------------------------------------------------------

def choisir_sim_nb(json_result, top=20):
    """Liste les runs triés par err, retourne le sim_nb choisi (None si annulé)."""
    import tkinter as tk
    from tkinter import messagebox
    d = json.load(open(json_result))
    fam = d["all_runs"]
    ordre = sorted(range(len(fam)), key=lambda i: fam[i].get('err', 1e9))

    result = {"valeur": None}
    fen = tk.Tk()
    fen.title(f"choose a run — {os.path.basename(json_result)}")
    fen.geometry("680x440")
    tk.Label(fen, text="Select a run :", font=("Arial", 11)).pack(pady=8)
    lb = tk.Listbox(fen, selectmode=tk.BROWSE, font=("Consolas", 11),
                    height=16, width=84)
    lb.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
    nums = []
    for i in ordre[:top]:
        f = fam[i]
        b = f.get('bhv', {})
        sn = f.get('sim_nb', i)
        nums.append(sn)
        lb.insert(tk.END, f"sim_nb {sn:3d} | err={f.get('err', float('nan')):.2f} "
                          f"varmse={f.get('varmse', float('nan')):.3f} "
                          f"ampl={b.get('amplitude', 0):.0f}° "
                          f"speed={b.get('max_speed', 0):.0f}°/s")

    def valider(event=None):
        sel = lb.curselection()
        if not sel:
            messagebox.showwarning("No choice made", "Please select a run.")
            return
        result["valeur"] = nums[sel[0]]
        fen.destroy()

    tk.Button(fen, text="Valider", command=valider).pack(pady=8)
    lb.bind("<Double-1>", valider)
    fen.bind("<Return>", valider)
    fen.mainloop()
    return result["valeur"]


def choisir_courbes():
    """Fenêtre de sélection: groupes (cases) + courbes individuelles.
    Retourne la liste des noms de courbes (dans COURBES)."""
    import tkinter as tk
    from tkinter import messagebox
    sel = {"courbes": None}
    fen = tk.Tk()
    fen.title("courbes à tracer")
    fen.geometry("420x560")
    tk.Label(fen, text="Groupes :", font=("Arial", 10, 'bold')).pack(anchor='w',
                                                                     padx=12)
    var_g = {}
    for g in GROUPES:
        var_g[g] = tk.BooleanVar(value=False)
        tk.Checkbutton(fen, text=g, variable=var_g[g]).pack(anchor='w', padx=20)
    tk.Label(fen, text="Courbes individuelles :", font=("Arial", 10, 'bold')
             ).pack(anchor='w', padx=12, pady=(8, 0))
    var_c = {}
    fr = tk.Frame(fen)
    fr.pack(fill=tk.BOTH, expand=True)
    cvs = tk.Canvas(fr)
    sb = tk.Scrollbar(fr, orient='vertical', command=cvs.yview)
    inner = tk.Frame(cvs)
    inner.bind("<Configure>",
               lambda e: cvs.configure(scrollregion=cvs.bbox("all")))
    cvs.create_window((0, 0), window=inner, anchor='nw')
    cvs.configure(yscrollcommand=sb.set)
    cvs.pack(side='left', fill=tk.BOTH, expand=True)
    sb.pack(side='right', fill='y')
    for c in COURBES:
        var_c[c] = tk.BooleanVar(value=False)
        tk.Checkbutton(inner, text=c, variable=var_c[c]).pack(anchor='w')

    def valider():
        courbes = [c for c, v in var_c.items() if v.get()]
        for g, v in var_g.items():
            if v.get():
                courbes += [c for c in GROUPES[g] if c not in courbes]
        if not courbes:
            messagebox.showwarning("No selection", "Choisissez au moins une courbe.")
            return
        sel["courbes"] = courbes
        fen.destroy()

    tk.Button(fen, text="Tracer", command=valider, font=("Arial", 10, 'bold')
              ).pack(pady=8)
    fen.mainloop()
    return sel["courbes"]


# ---------------------------------------------------------------------------
# Tracé
# ---------------------------------------------------------------------------

def trace(traj, courbes, meta=None, out_png=None):
    """Trace les courbes choisies.

    Regroupement (Daniel 6 nov) : l'angle est SEUL dans son graphe ; toutes
    les autres courbes sélectionnées sont regroupées par groupe (GROUPES)
    sur un même graphe, avec Flx en ORANGE et Ext en BLEU.
    Les courbes hors groupe restent individuelles.
    """
    def couleur(nom):
        if 'Flx' in nom or 'Flé' in nom:
            return 'tab:orange'
        if 'Ext' in nom:
            return 'tab:blue'
        return 'k'

    # template minimum jerk ADAPTE superpose au panneau angle (Daniel 11 nov)
    # calcule a la volee par getbehavElts (leger, pas de resimulation)
    # Daniel 12 nov : trace avec le MEILLEUR lag (aligne sur le mouvement)
    # + varmse et vmax affiches dans le titre du panneau angle
    tpl_t = tpl_a = None
    _ann = ""
    _lag = 0.0
    if 'angle' in courbes:
        try:
            import gep_metrics as gm
            _opt = dict(gm.GEP_PARAMS)
            _opt["xCoactPenality1"] = _opt["xCoactPenality2"] = 100.0
            _res = gm.getbehavElts(traj, _opt)
            _tpl = _res.get("template")
            _lag = float(_res.get("templateLag", 0.0))
            if _tpl:
                # convention du calcul (tx = x + lag): un lag NEGATIF signifie
                # que le reel est en RETARD sur le template -> pour tracer
                # l'alignement reel il faut RETARDER le template de -lag
                tpl_t = [float(r[1]) - _lag for r in _tpl]
                tpl_a = [float(r[2]) for r in _tpl]
            # FIX 30 nov (le constat Daniel sur sim 7394) : le rejeu JIT local peut
            # différer du run original (la non-reproductibilité FP numba Windows/Linux
            # amplifiée par la dérive lente post-mouvement) -> OK0 peut tomber à False
            # au rejeu (vmax=0, template non adapté). Le titre affiche alors la bhv
            # ENREGISTRÉE du run (la référence), pas la remesure du rejeu.
            _bhv = (meta or {}).get('bhv') if meta else None
            if _bhv and _bhv.get('max_speed'):
                _ann = (f" — varmse={(meta or {}).get('err', _res.get('varmse', float('nan'))):.2f}"
                        f", vmax={_bhv['max_speed']:.0f}°/s"
                        f", lag={_lag:+.2f}s (remesuré)")
            else:
                _ann = (f" — varmse={_res.get('varmse', float('nan')):.2f}"
                        f", vmax={_res.get('max_speed', 0.0):.0f}°/s"
                        f", lag={_lag:+.2f}s")
        except Exception as exc:
            print("template indisponible:", exc)

    # regrouper dans l'ordre des GROUPES, angle d'abord s'il est sélectionné
    panneaux = []
    vus = set()
    if 'angle' in courbes:
        panneaux.append(('angle', ['angle']))
        vus.add('angle')
    for g, membres in GROUPES.items():
        if g == 'angle':          # déjà traité ci-dessus (groupe 'angle' -> ['angle'])
            continue
        sel = [c for c in membres if c in courbes]
        if sel:
            panneaux.append((g, sel))
            vus.update(sel)
    for c in courbes:                      # courbes hors groupe
        if c not in vus:
            panneaux.append((c, [c]))

    n = len(panneaux)
    ncol = 2 if n > 1 else 1
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(7 * ncol, 3.2 * nrow),
                             squeeze=False, sharex=True)
    t = traj['time']
    for k, (titre_g, membres) in enumerate(panneaux):
        ax = axes[k // ncol][k % ncol]
        unites = []
        for nom in membres:
            chemin = COURBES[nom]
            y = traj[chemin[0]] if len(chemin) == 1 else traj[chemin[0]][chemin[1]]
            if nom.startswith('Vm '):
                unite = 'mV'
            elif nom.startswith(('Ia ', 'Ib ')):
                unite = 'pps'
            elif nom.startswith('T '):
                unite = 'N'
            elif nom == 'angle':
                unite = '°'
                if tpl_t is not None:
                    ax.plot(tpl_t, tpl_a, 'k--', lw=1.1,
                            label='template min jerk')
            else:
                unite = ''
            unites.append(unite)
            ax.plot(t, y, lw=0.9, color=couleur(nom), label=nom)
        ax.set_title(titre_g + (_ann if titre_g == 'angle' else ""), fontsize=10)
        ax.set_ylabel(unites[0], fontsize=9)
        # pas d'offset d'axe (Daniel 6 nov) : evite le « -0.010 » trompeur
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        if len(membres) > 1:
            ax.legend(loc='lower right', fontsize=8, ncol=1)
        ax.grid(alpha=.3)
    for ax in axes[-1]:
        ax.set_xlabel('t (s)')
    titre = "traj JIT"
    if meta:
        titre = (f"sim_nb {meta['sim_nb']} — err={meta.get('err', float('nan')):.3f}"
                 f" — backend {meta.get('backend', 'JIT')}")
    fig.suptitle(titre, fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    if out_png:
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        fig.savefig(out_png, dpi=110)
        print("PNG:", out_png)
        # FIX 30 nov : le PNG dans Photos, PAS de fenêtre matplotlib résiduelle
        plt.close(fig)
        if os.name == "nt":
            try:
                os.startfile(out_png)
            except Exception as e:
                print("l'ouverture du PNG:", e)
    return fig


# ---------------------------------------------------------------------------
# Main interactif
# ---------------------------------------------------------------------------

def main(json_result=DEFAULT_RESULT, model=None,
         outdir=None, sauver=True, top=20, jit=True):
    # les défauts déduits du result.json (le fix du 1er déc : le modèle du run)
    if outdir is None:
        outdir = os.path.join(os.path.dirname(os.path.abspath(json_result)),
                              "chartGraphs")
    traj, meta = charge_run(json_result, None, model, jit=jit, top=top)
    courbes = choisir_courbes()
    if courbes is None:
        print("aucune courbe choisie — fin")
        return traj, meta
    out_png = os.path.join(outdir, f"traj_sim{meta['sim_nb']}.png")
    fig = trace(traj, courbes, meta, out_png=out_png)
    if sauver:
        sauve_traj(traj, meta, outdir)
    return traj, meta   # trace() a déjà fermé la figure et ouvert Photos (fix 30 nov)


if __name__ == "__main__":
    main()
