"""Prototype de mecanique GEOMETRIQUE: tendon a 2 points, bras de levier r(theta).

Remplace la poulie constante par la geometrie reelle:
  - origine du tendon sur l'humerus a distance `a` du pivot (fixe)
  - insertion sur l'avant-bras a distance `b` du pivot (tourne avec alpha)
  - r(alpha) = a*b*sin(alpha)/Lt(alpha)  -> NUL bras etendu, grandit en flexion
  - longueurs de trajet Lt(alpha) -> longueurs musculaires vues par spindles
  - vitesses dL/dt geometriques passees a HillMuscle (terme B*dL correct)
Biceps: a=0.04 m, b=0.025 m (tuberosite radiale). Triceps: a=0.05, b=0.012
(olecrane, cote oppose -> s'allonge en flexion).
Le levier geometrique est plancher a r_min=5 mm (jeu anatomique) pour que le
systeme puisse demarrer depuis alpha=0 exactement.
Backend REFERENCE uniquement (le kernel JIT code la poulie en dur).
"""
import os
import sys
import json
import copy

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, ".."))

import numpy as np  # noqa: E402
import gep_backend as gpb  # noqa: E402
from MyProj.slr_components.components.BioMecaModel import BiomechModel  # noqa

sys.path.insert(0, os.path.join(_HERE, ".."))
RACINE = os.path.join(_HERE, "..", "..", "..")
sys.path.insert(0, os.path.join(RACINE, "Architecture_GEP_python", "Scripts"))

import gep_metrics as gm  # noqa: E402

MODELE = os.path.join(
    RACINE, "Architecture_GEP_python", "Simulations",
    "mod52_Ia_G5_pm5_withTau")
MODEL = os.path.join(MODELE, "json", "V0.json")
GRAINES = {
    "20h09": os.path.join(MODELE, "GEP", "x0_v7_ok_261109_20h09.json"),
    "14h49": os.path.join(MODELE, "GEP", "x0_v7_ok_261109_14h49.json"),
}

R_MIN = 0.005  # m, jeu pour permettre le demarrage depuis alpha=0
A_B, B_B = 0.04, 0.025   # biceps: origine humerus, insertion radius
A_T, B_T = 0.05, 0.012   # triceps: origine humerus, olecrane


def Lt(a, b, alpha):
    """Longueur du trajet tendon entre origine et insertion."""
    return np.sqrt(a * a + b * b + 2.0 * a * b * np.cos(alpha))


def Rt(a, b, alpha):
    """Bras de levier du tendon par rapport au pivot."""
    return a * b * np.sin(alpha) / Lt(a, b, alpha)


_I_FORCEE = None  # module-level: lue par BiomechGeom.__init__ (run() rebuild)


class BiomechGeom(BiomechModel):
    """Mecanique geometrique: leviers et longueurs dependants de l'angle."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if _I_FORCEE is not None:
            self.inertie = _I_FORCEE
        self.v_ang = 0.0        # vitesse angulaire rad/s
        self.alpha_radian = 0.0  # angle du coude rad (0 = extension)

    def update(self, F_biceps, F_triceps):
        alpha = self.alpha_radian
        Lt_b = Lt(A_B, B_B, alpha)
        Lt_t = Lt(A_T, B_T, alpha)
        r_b = max(Rt(A_B, B_B, alpha), R_MIN)
        r_t = max(Rt(A_T, B_T, alpha), R_MIN)
        self.couple = F_biceps * r_b - F_triceps * r_t

        # vitesses de variation de longueur des trajets (m/s) -> HillMuscle
        dLt_b = -A_B * B_B * np.sin(alpha) / Lt_b   # biceps raccourcit <0
        dLt_t = +A_T * B_T * np.sin(alpha) / Lt_t   # triceps allonge >0
        dL_flx = dLt_b * self.v_ang
        dL_ext = dLt_t * self.v_ang

        self.a = self.couple / self.inertie  # rad/s2
        self.v_ang += self.dt * self.a
        alpha_new = alpha + self.dt * self.v_ang

        # butees 0-130 deg
        borne = False
        if alpha_new > np.radians(130):
            alpha_new = np.radians(130)
            self.v_ang = 0.0
            self.a = 0.0
            borne = True
        if alpha_new < 0.0:
            alpha_new = 0.0
            self.v_ang = 0.0
            self.a = 0.0
            borne = True
        self.alpha_radian = alpha_new
        if borne:
            dL_flx = 0.0
            dL_ext = 0.0

        # longueurs musculaires (vues par spindles) + derivees
        Lt_b0 = Lt(A_B, B_B, 0.0)
        Lt_t0 = Lt(A_T, B_T, 0.0)
        dL_flx_old = self.dL["Flx"]
        dL_ext_old = self.dL["Ext"]
        self.L["Flx"] = self.LFlxMuscle_init - (Lt_b0 - Lt_b)
        self.L["Ext"] = self.LExtMuscle_init + (Lt_t - Lt_t0)
        self.dL["Flx"] = dL_flx
        self.dL["Ext"] = dL_ext
        self.d2L["Flx"] = (dL_flx - dL_flx_old) / self.dt
        self.d2L["Ext"] = (dL_ext - dL_ext_old) / self.dt
        self.displacement = self.alpha_radian
        self.v = self.v_ang
        self.alpha = self.alpha_radian  # rad (le collecteur lit mech.alpha)


def evaluer(params, inertie, total_time=10.0):
    """Backend reference avec BiomechGeom patche dans gep_backend."""
    global _I_FORCEE
    _I_FORCEE = inertie
    gpb.BiomechModel = BiomechGeom
    b0 = gpb.PyBackend(MODEL)
    b0.set_params(params)
    traj = b0.run()
    optSet = dict(gm.GEP_PARAMS)
    optSet["xCoactPenality1"] = 100.0
    optSet["xCoactPenality2"] = 100.0
    res = gm.getbehavElts(traj, optSet)
    t = np.asarray(traj["time"])
    ang = np.degrees(np.asarray(traj["angle"]))
    T = np.vstack([traj["muscles"]["FlxMuscle"],
                   traj["muscles"]["ExtMuscle"]])
    i_go = int(np.searchsorted(t, 5.0))
    seg = ang[i_go:]
    a0, a1 = seg[0], ang[-1]

    def t_at(frac):
        cible = a0 + frac * (a1 - a0)
        idx = np.argmax(seg >= cible) if a1 > a0 else np.argmax(seg <= cible)
        return t[i_go + idx] - 5.0
    try:
        t10, t90 = t_at(0.1), t_at(0.9)
    except Exception:
        t10 = t90 = float("nan")
    vmax = np.max(np.abs(np.diff(seg) / np.diff(t[i_go:]))) if len(seg) > 1 else 0.0
    return {
        "ok": res["ok"], "err": res.get("err", -1),
        "CMA_err": res.get("CMA_err", -1),
        "ampl": res["endangle"] - res["startangle"],
        "vmax": vmax, "t10": t10, "t90": t90,
        "T_flx_max": float(np.max(T[0, i_go:])),
        "time": t[::100], "angle": ang[::100],
        "T1": T[0, ::100], "T2": T[1, ::100],
    }


def main():
    graine_filtre = sys.argv[1] if len(sys.argv) > 1 else None
    resultats = {}
    I_BASE = (1 / 3) * 1.6 * 0.35 ** 2
    configs = [("GEOM_Ibase", I_BASE), ("GEOM_Ix2", 2 * I_BASE),
               ("GEOM_Ix2.5", 2.5 * I_BASE), ("GEOM_Ix4", 4 * I_BASE)]
    for gname, xpath in GRAINES.items():
        if graine_filtre and graine_filtre not in gname:
            continue
        x0 = json.load(open(xpath))
        print(f"\n=== graine {gname} (mecanique geometrique) ===")
        print(f"{'variante':14s} {'ok':3s} {'err':>8s} {'CMA':>8s} "
              f"{'ampl':>6s} {'vmax':>5s} {'t10-90':>7s} {'Tflx_max':>8s}")
        for cname, I in configs:
            r = evaluer(x0, I)
            resultats[(gname, cname)] = r
            print(f"{cname:14s} {str(r['ok']):3s} {r['err']:8.2f} "
                  f"{r['CMA_err']:8.1f} {r['ampl']:6.1f} {r['vmax']:5.0f} "
                  f"{(r['t90'] - r['t10']):6.2f}s {r['T_flx_max']:8.1f}")
    np.save(os.path.join(_HERE, "geom_mecanique_resultats.npy"),
            resultats, allow_pickle=True)
    print("\nsauvegarde: geom_mecanique_resultats.npy")


if __name__ == "__main__":
    main()
