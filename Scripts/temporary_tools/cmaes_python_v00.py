#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Premier CMA-ES tout-Python sur le modèle V0 — adaptateur GEP -> PyBackend.

Reprend la logique de cmaes_tool_box.improve() mais sans la GUI ni AnimatLab :
- paramètres = les stimulations SET/GO (et éventuellement synapses) du json
- normalisation [0,1] -> valeurs réelles selon les bornes de chaque paramètre
- coût = varmse (minimum jerk, adapté au mouvement produit) + coactPenality
- cible : flexion 0 -> 60° (comme la campagne AnimatLab)

Usage :
    python cmaes_python_V0.py [--sigma 0.05] [--nb-runs 60] [--pop 12]
"""

import argparse
import json
import os
import time

import numpy as np
from cma import fmin

from gep_python_backend import PyBackend, movement_analysis

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "Architecture_GEP_python", "Scripts", "json", "V0.json")

# ---------------------------------------------------------------------------

# Bornes réelles des paramètres (convention GEP : CurrentOn ∈ [-maxStim, +maxStim])
MAX_STIM = 40.0        # I_go / I_set en mA  (I_go FlxPn = 25 par défaut dans V0)
MAX_G = 10.0           # g_max synapses en mS (défaut 3-4 dans V0)
MAX_GAMMA_FREQ = 200.0 # gamma_freq fibres intrafusales en Hz


class CmaesPython:
    """CMA-ES minimal pour le backend Python, structure fidèle à cmaes_tool_box."""

    def __init__(self, backend, param_names, coact_penality=(100.0, 100.0),
                 aim_amplitude=60.0, aim_max_speed=75.0, verbose=True):
        self.backend = backend
        self.param_names = param_names
        self.coactP1, self.coactP2 = coact_penality
        self.aim_amplitude = aim_amplitude
        self.aim_max_speed = aim_max_speed
        self.verbose = verbose
        self.sim_nb = 0
        self.best = {"err": 1e12, "sim_nb": None, "params": None, "bhv": None,
                     "varmse": None, "coactP": None}
        self.history = []

        # bornes de normalisation par paramètre (real_min, real_max)
        self.bounds = []
        for name in param_names:
            if name.endswith("_St2.CurrentOn") or name.endswith(".I_go"):
                self.bounds.append((-MAX_STIM, MAX_STIM))
            elif name.endswith(".I_set"):
                self.bounds.append((-MAX_STIM, 0.0))   # SET est un courant négatif (inhibiteur)
            elif ".SynAmp" in name or ".g_max" in name:
                self.bounds.append((0.0, MAX_G))
            elif "gamma_freq" in name:
                self.bounds.append((0.0, MAX_GAMMA_FREQ))
            elif "F_gamma" in name:
                self.bounds.append((0.0, 0.2))
            else:
                self.bounds.append((0.0, 1.0))         # paramètre déjà normalisé

    # ------------------------------------------------------------------
    def norm_to_real(self, x):
        """[0,1] -> valeur réelle, bornes strictement respectées."""
        real = {}
        for name, xi, (rmin, rmax) in zip(self.param_names, x, self.bounds):
            real[name] = rmin + float(xi) * (rmax - rmin)
        return real

    # ------------------------------------------------------------------
    def cost(self, x):
        """Évalue un jeu de paramètres (x normalisé [0,1]). Retourne err."""
        params = self.norm_to_real(x)
        try:
            self.backend.set_params(params)
            traj = self.backend.run()
        except Exception as e:
            print(f"  sim {self.sim_nb}: ERREUR backend ({e}) -> rejet")
            self.sim_nb += 1
            return 1e6

        bhv = movement_analysis(traj, start_mvt2=self.backend.dic_model[
            "globals_parameters"].get("I_go_t", 5.0))
        if not bhv["ok"] or bhv["amplitude"] < 1:
            varmse = 101.0
            coactP = 0.0
        else:
            # varmse : écart au minimum-jerk adapté (normalisé par amplitude²)
            time = traj["time"]
            mvt = traj["angle_deg"]
            i_go = int(np.searchsorted(time, self.backend.dic_model[
                "globals_parameters"].get("I_go_t", 5.0)))
            after = mvt[i_go:]
            t_after = time[i_go:]
            threshold = 0.5
            moving = np.where(np.abs(after - bhv["startangle"]) > threshold)[0]
            i_start = int(moving[0])
            rate = 1.0 / (time[1] - time[0])
            speed = np.abs(np.diff(after)) * rate
            moving2 = np.where(speed > 2.0)[0]
            i_end = int(moving2[-1]) + 1 if len(moving2) else len(after) - 1
            duration = t_after[i_end] - t_after[i_start]
            if duration <= 0:
                varmse = 101.0
                coactP = 0.0
            else:
                seg_t = (t_after[i_start:i_end+1] - t_after[i_start]) / duration
                seg = after[i_start:i_end+1] - bhv["startangle"]
                template = bhv["amplitude"] * (10*seg_t**3 - 15*seg_t**4 + 6*seg_t**5)
                resid = seg - template
                varmse = float(np.sum(resid**2) / len(resid) / bhv["amplitude"]**2)
                # co-activation : MN alpha Flx et Ext simultanément actifs
                mnF = traj["mn"]["FlxAlpha"]
                mnE = traj["mn"]["ExtAlpha"]
                actF = mnF > -60.0   # dépolarisation > seuil (V_rest=-70)
                actE = mnE > -60.0
                coact = float(np.mean(actF & actE))
                coactP = self.coactP1 * coact

        # --- mse : écart au template cible (0 -> aim_amplitude, minimum jerk) ---
        # Convention GEP (Daniel) : le CMA-ES minimise la mse (comparaison au
        # mouvement cible), la varmse sert seulement à marquer la validité.
        time = traj["time"]
        mvt = traj["angle_deg"]
        aim_amp = self.aim_amplitude
        aim_dur = self.aim_amplitude / self.aim_max_speed * 4.5  # cf. cible AnimatLab
        t_go = self.backend.dic_model["globals_parameters"].get("I_go_t", 5.0)
        i_go = int(np.searchsorted(time, t_go))
        after = mvt[i_go:]
        t_after = time[i_go:] - t_go
        # template sur la fenêtre d'analyse complète du GEP (fenêtre varmse)
        moving = np.where(np.abs(after - 0.0) > 0.5)[0]
        i_start = int(moving[0]) if len(moving) else 0
        speed = np.abs(np.diff(after)) * (1.0 / (time[1] - time[0]))
        moving2 = np.where(speed > 2.0)[0]
        i_end = int(moving2[-1]) + 1 if len(moving2) else len(after) - 1
        seg_t = np.clip((t_after[i_start:i_end+1]) / max(aim_dur, 1e-6), 0, 1)
        norm_mvt = after[i_start:i_end+1] * (aim_amp / max(bhv.get("amplitude", 1.0), 1.0))
        template = aim_amp * (10*seg_t**3 - 15*seg_t**4 + 6*seg_t**5)
        resid = norm_mvt - template
        mse = float(np.sum(resid**2) / len(resid))

        # marqueur de validité (comme csv_thr1): tout mouvement varmse<1 est valide
        valid = varmse < 1.0 and bhv.get("ok", False)

        err = mse + coactP

        if self.verbose:
            print(f"  sim {self.sim_nb:3d}: mse={mse:9.3f} coactP={coactP:6.3f} "
                  f"varmse={varmse:8.4f}{'*' if valid else ' '} "
                  f"amp={bhv.get('amplitude', 0):7.2f} speed={bhv.get('max_speed', 0):7.1f} "
                  f"err={err:8.3f}")
        if err < self.best["err"]:
            self.best = {"err": err, "sim_nb": self.sim_nb, "params": dict(params),
                         "bhv": dict(bhv), "varmse": varmse, "coactP": coactP,
                         "mse": mse, "valid": valid, "x": list(x)}
        self.sim_nb += 1
        return err

    # ------------------------------------------------------------------
    def run(self, x0, sigma, nbevals, popsize=None):
        # x0 et les bornes sont dans l'espace normalisé [0,1] ;
        # la conversion en valeurs réelles se fait dans cost() via norm_to_real.
        opts = {"bounds": [0.0, 1.0],
                "maxfevals": nbevals,
                "seed": 0,
                "verbose": -9}
        if popsize:
            opts["popsize"] = popsize
        res = fmin(self.cost, x0, sigma, options=opts)
        return res


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sigma", type=float, default=0.08)
    ap.add_argument("--nb-runs", type=int, default=60)
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--out", default=os.path.join(HERE, "cmaes_python_V0_result.json"))
    args = ap.parse_args()

    backend = PyBackend(V0)
    names = backend.get_param_names()
    print(f"Modèle V0 : {len(names)} paramètres pilotables")

    # x0 = paramètres par défaut de V0, normalisés [0,1]
    defaults_real = {}
    for name in names:
        path = backend.mapping[name]
        sub = backend.dic_model
        for k in path:
            sub = sub[k]
        defaults_real[name] = float(sub)
    b = CmaesPython.__new__(CmaesPython)  # pour réutiliser norm_to_real
    # (simple) : normalisation directe
    x0 = []
    for name in names:
        path = backend.mapping[name]
        sub = backend.dic_model
        for k in path:
            sub = sub[k]
        val = float(sub)
        # réutilise les mêmes bornes que CmaesPython
        if name.endswith("_St2.CurrentOn") or name.endswith(".I_go"):
            rmin, rmax = -MAX_STIM, MAX_STIM
        elif name.endswith(".I_set"):
            rmin, rmax = -MAX_STIM, 0.0
        elif ".SynAmp" in name or ".g_max" in name:
            rmin, rmax = 0.0, MAX_G
        elif "gamma_freq" in name:
            rmin, rmax = 0.0, MAX_GAMMA_FREQ
        elif "F_gamma" in name:
            rmin, rmax = 0.0, 0.2
        else:
            rmin, rmax = 0.0, 1.0
        x0.append((val - rmin) / (rmax - rmin))
    x0 = np.clip(x0, 0.0, 1.0)

    # Quels paramètres optimiser ? Sur V0 on optimise les 4 GO + 4 I_set (8 stim)
    # + g_max des 6 synapses = 14 paramètres, comme la campagne AnimatLab.
    stim_go = [n for n in names if n.endswith("_St2.CurrentOn")]
    stim_set = [n for n in names if n.endswith(".I_set")]
    syn = [n for n in names if ".g_max" in n and n.startswith(("Flx", "Ext"))]
    opt_names = stim_go + stim_set + syn
    print(f"Optimisation de {len(opt_names)} paramètres: {opt_names}")
    idx_opt = [names.index(n) for n in opt_names]

    opt = CmaesPython(backend, opt_names)
    x0_opt = [x0[i] for i in idx_opt]
    # cma 4.5 exige x0 strictement intérieur aux bornes
    eps = 1e-3
    x0_opt = [min(max(v, eps), 1.0 - eps) for v in x0_opt]

    t0 = time.time()
    res = opt.run(x0_opt, args.sigma, args.nb_runs, popsize=args.pop)
    dt = time.time() - t0

    print("\n================ RÉSULTAT ================")
    print(f"{opt.sim_nb} simulations en {dt/60:.1f} min ({dt/opt.sim_nb:.1f} s/sim)")
    print(f"meilleur err={opt.best['err']:.4f} (sim #{opt.best['sim_nb']})")
    print(f"  varmse={opt.best['varmse']:.4f} coactP={opt.best['coactP']:.4f}")
    bhv = opt.best["bhv"]
    print(f"  amplitude={bhv.get('amplitude', 0):.2f}° max_speed={bhv.get('max_speed', 0):.1f}°/s "
          f"durée={bhv.get('duration', 0):.2f}s")
    print("  paramètres réels:")
    for k, v in opt.best["params"].items():
        print(f"    {k}: {v:.4g}")

    with open(args.out, "w") as f:
        json.dump({"best": {k: v for k, v in opt.best.items() if k != "x"},
                   "x_best_normalized": opt.best.get("x"),
                   "param_names": opt_names,
                   "history_sim_nb": opt.sim_nb,
                   "duration_s": dt}, f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    main()
