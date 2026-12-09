"""PNG de validation des x0 pour Daniel : angle + 8 Vm (grille 5x2, pas 10 ms).

Usage (depuis n'importe quel cwd) :
    python x0_pngs.py x0_fichier.json [x0_fichier2.json ...]
Sortie : <racine>/Architecture_GEP_python/Simulations/mod52IaIbNew/GEP/x0_pngs/<nom>.png
Backend RÉFÉRENCE (le JIT peut diverger qualitativement, cf. sim 24 du 5 nov).
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(_HERE, ".."))            # temporary_tools -> Scripts
ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))   # temporary_tools -> racine dépôt
sys.path.insert(0, SCRIPTS)

import gep_backend as gpb  # noqa: E402

MODEL = os.path.join(ROOT, "Architecture_GEP_python", "Simulations", "mod52IaIbNew",
                     "json", "V0.json")
OUTDIR = os.path.join(ROOT, "Architecture_GEP_python", "Simulations", "mod52IaIbNew",
                      "GEP", "x0_pngs")

PANELS = ["Angle_deg", "Vm_FlxAlpha", "Vm_ExtAlpha", "Vm_FlxIa", "Vm_ExtIa",
          "Vm_FlxIb", "Vm_ExtIb", "Vm_FlxPn", "Vm_ExtPn"]
TITLES = ["Angle (0=étendu, 139=butée)", "Vm FlxAlpha", "Vm ExtAlpha", "Vm FlxIa",
          "Vm ExtIa", "Vm FlxIb", "Vm ExtIb", "Vm FlxPn", "Vm ExtPn"]


def simuler(params):
    b = gpb.PyBackend(MODEL)
    b.set_params(dict(params))
    traj = b.run(collect_all_neurons=True)
    t = np.asarray(traj["time"])
    step = max(1, int(round(0.010 / (t[1] - t[0]))))
    idx = np.arange(0, len(t), step)
    cols = {"Time_s": t[idx]}
    for n, v in traj["vm_all"].items():
        cols["Vm_" + n] = np.asarray(v)[idx]
    cols["Angle_deg"] = np.asarray(traj["angle_deg"])[idx]
    return cols


def trace(cols, titre, out_png):
    t = cols["Time_s"]
    fig, axes = plt.subplots(5, 2, figsize=(14, 16), sharex=True)
    fig.suptitle(titre, fontsize=13)
    axes.flat[9].axis("off")
    for ax, key, tit in zip(axes.flat, PANELS, TITLES):
        ax.plot(t, cols[key], lw=0.8)
        ax.set_title(tit, fontsize=10)
        ax.grid(True, alpha=0.3)
        if key == "Angle_deg":
            ax.axhline(139, color="r", ls="--", lw=0.7)
            ax.axhline(60, color="g", ls=":", lw=0.7)
        if key.startswith("Vm_"):
            ax.axhline(-60 if key.endswith("Alpha") else -65, color="r", ls=":", lw=0.7)
        ax.axvline(5.0, color="k", ls="--", lw=0.7)
    axes[4, 0].set_xlabel("t (s)")
    axes[4, 1].set_xlabel("t (s)")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out_png, dpi=110)
    plt.close(fig)
    print("png :", out_png)


def main(files):
    os.makedirs(OUTDIR, exist_ok=True)
    for f in files:
        d = json.load(open(f))
        params = d.get("params", d)
        nom = d.get("nom") or os.path.splitext(os.path.basename(f))[0]
        cols = simuler(params)
        m5 = cols["Time_s"] <= 5.0 + 1e-9
        premax = float(np.max(np.abs(cols["Angle_deg"][m5])))
        ip5 = int(np.sum(m5)) - 1
        post = cols["Angle_deg"][ip5:]
        amax = float(post.max())
        end = float(cols["Angle_deg"][-1])
        titre = (f"{nom} | preMvt max {premax:.1f} deg | post-GO max {amax:.1f} deg | "
                 f"fin {end:.1f} deg")
        trace(cols, titre, os.path.join(OUTDIR, nom + ".png"))


if __name__ == "__main__":
    main(sys.argv[1:])
