"""Variantes mecaniques en memoire (monkey-patch attributs d'instance).

Teste l'effet de l'inertie, de la masse (via l'inertie) et du bras de levier
r_poulie sur les graines 20h09 et 14h49 — sans modifier le depot ni la VM.
Objectif : rapprocher la cinetique d'AnimatLab (montee progressive, pic de
force ~120 N) pour valider le diagnostic de Daniel.
"""
import os
import sys
import json

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, ".."))

import numpy as np  # noqa: E402
import gep_backend as gpb  # noqa: E402
import jit_backend as jb  # noqa: E402
import gep_metrics as gm  # noqa: E402

RACINE = os.path.join(_HERE, "..", "..", "..")
MODELE = os.path.join(
    RACINE, "Architecture_GEP_python", "Simulations",
    "mod52_Ia_G5_pm5_withTau")
MODEL = os.path.join(MODELE, "json", "V0.json")
GRAINES = {
    "20h09": os.path.join(MODELE, "GEP", "x0_v7_ok_261109_20h09.json"),
    "14h49": os.path.join(MODELE, "GEP", "x0_v7_ok_261109_14h49.json"),
}
I_BASE = (1 / 3) * 1.6 * 0.35 ** 2  # 0.06533 kg.m2

VARIANTES = {
    "BASE":          {},
    "M1.7":          {"inertie": (1 / 3) * 1.7 * 0.35 ** 2},
    "I_x2":          {"inertie": 2 * I_BASE},
    "I_x5":          {"inertie": 5 * I_BASE},
    "I_x5_R2.5cm":   {"inertie": 5 * I_BASE, "r_poulie": 0.025},
    "R2.5cm":        {"r_poulie": 0.025},
    "R2.5_I2.5":     {"inertie": 2.5 * I_BASE, "r_poulie": 0.025},
    "R2.5_I5":       {"inertie": 5 * I_BASE, "r_poulie": 0.025},
}


def evaluer(params, patch, total_time=10.0):
    b0 = gpb.PyBackend(MODEL)
    b0.set_params(params)          # params dans le dic AVANT le build
    b0._model = b0._build_model()
    mech = b0._model["mech"]       # patch mecanique APRES le build
    for k, v in patch.items():
        setattr(mech, k, v)
    st_ = jb.extract(b0, params=None)
    traj = jb.run_jit(st_, collect_every=10)
    # restauration inutile: instance jetable
    optSet = dict(gm.GEP_PARAMS)
    optSet["xCoactPenality1"] = 100.0
    optSet["xCoactPenality2"] = 100.0
    res = gm.getbehavElts(traj, optSet)
    t = np.asarray(traj["time"])
    ang = np.degrees(np.asarray(traj["angle"]))
    T = np.vstack([traj["muscles"]["FlxMuscle"], traj["muscles"]["ExtMuscle"]])
    T = np.asarray(T)
    i_go = int(np.searchsorted(t, 5.0))
    i_end = len(t) - 1
    seg = ang[i_go:i_end]
    Tseg = T[0, i_go:i_end]
    # temps de montee 10-90% de l'amplitude finale
    a0, a1 = seg[0], ang[i_end - 1]
    def t_at(frac):
        cible = a0 + frac * (a1 - a0)
        idx = np.argmax(seg >= cible) if a1 > a0 else np.argmax(seg <= cible)
        return t[i_go + idx] - 5.0
    try:
        t10, t90 = t_at(0.1), t_at(0.9)
    except Exception:
        t10 = t90 = float("nan")
    vmax = np.max(np.abs(np.diff(seg) / np.diff(t[i_go:i_end]))) if len(seg) > 1 else 0.0
    return {
        "ok": res["ok"], "err": res.get("err", -1),
        "CMA_err": res.get("CMA_err", -1),
        "varmse": res.get("varmse", -1),
        "ampl": res["endangle"] - res["startangle"],
        "vmax": vmax, "t10": t10, "t90": t90,
        "T_flx_max": float(np.max(Tseg)),
        "angle": ang[::100], "time": t[::100], "T1": T[0, ::100],
    }


def main():
    resultats = {}
    for gname, xpath in GRAINES.items():
        x0 = json.load(open(xpath))
        print(f"\n=== graine {gname} ===")
        print(f"{'variante':14s} {'ok':3s} {'err':>8s} {'CMA':>8s} "
              f"{'ampl':>6s} {'vmax':>5s} {'t10-90':>7s} {'Tflx_max':>8s}")
        for vname, patch in VARIANTES.items():
            r = evaluer(x0, patch)
            resultats[(gname, vname)] = r
            print(f"{vname:14s} {str(r['ok']):3s} {r['err']:8.2f} "
                  f"{r['CMA_err']:8.1f} {r['ampl']:6.1f} {r['vmax']:5.0f} "
                  f"{(r['t90']-r['t10']):6.2f}s {r['T_flx_max']:8.1f}")
    np.save(os.path.join(_HERE, "variantes_mecanique_resultats.npy"),
            resultats, allow_pickle=True)
    print("\nsauvegarde: variantes_mecanique_resultats.npy")


if __name__ == "__main__":
    main()
