#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rGEP tout-Python — extension de la famille de comportements valides.

Fidèle au rGEP d'AnimatLab (gep_tool_box.py) :
- point de départ : le meilleur résultat du CMA-ES tout-Python (cmaes_python_V0_result.json)
- à chaque itération : tirage de paramètres aléatoires autour de points de la
  famille (voisinage span), évaluation varmse (adapté au mouvement produit)
- les comportements varmse<1 enrichissent la famille (extension des frontières)

Métriques retenues (convention Daniel) :
    CMA-ES  → mse  (écart au template cible 0→60°)
    rGEP    → varmse (écart au minimum-jerk adapté au mouvement produit)

Usage :
    python rgep_python_V0.py [--span 5] [--nb-extend 30] [--nb-per-iter 12]
"""

import argparse
import json
import os
import time

import numpy as np

from gep_python_backend import PyBackend, movement_analysis

HERE = os.path.dirname(os.path.abspath(__file__))
V0 = os.path.join(HERE, "Architecture_GEP_python", "Scripts", "json", "V0.json")
CMA_RESULT = os.path.join(HERE, "cmaes_python_V0_result.json")

MAX_STIM = 40.0
MAX_G = 10.0


# ---------------------------------------------------------------------------

def param_bounds(name):
    """Bornes réelles d'un paramètre (convention GEP)."""
    if name.endswith("_St2.CurrentOn") or name.endswith(".I_go"):
        return -MAX_STIM, MAX_STIM
    if name.endswith(".I_set"):
        return -MAX_STIM, 0.0
    if ".SynAmp" in name or ".g_max" in name:
        return 0.0, MAX_G
    if "gamma_freq" in name:
        return 0.0, 200.0
    if "F_gamma" in name:
        return 0.0, 0.2
    return 0.0, 1.0


class RGEP:
    def __init__(self, backend, param_names, seed_x, coact_penality=100.0, span=5.0):
        self.backend = backend
        self.param_names = param_names
        self.seed_x = list(seed_x)          # point de départ normalisé [0,1]
        self.coactP_weight = coact_penality
        self.span = span                    # % d'amplitude de variation
        self.family = []                    # tous les comportements valides
        self.all_runs = []                  # toutes les simulations (comme csv_full)
        self.sim_nb = 0

    # ------------------------------------------------------------------
    def to_real(self, xnorm):
        real = {}
        for name, xi in zip(self.param_names, xnorm):
            rmin, rmax = param_bounds(name)
            real[name] = rmin + float(xi) * (rmax - rmin)
        return real

    # ------------------------------------------------------------------
    def evaluate(self, xnorm, origin="rGEP"):
        """Simule un jeu de paramètres normalisé. Retourne (bhv, row)."""
        params = self.to_real(xnorm)
        try:
            self.backend.set_params(params)
            traj = self.backend.run()
        except Exception as e:
            row = {"sim_nb": self.sim_nb, "varmse": 101.0, "ok": False,
                   "error": str(e), "xnorm": list(xnorm), "params": params}
            self.all_runs.append(row)
            self.sim_nb += 1
            return row, None

        g = self.backend.dic_model["globals_parameters"]
        t_go = g.get("I_go_t", 5.0)
        bhv = movement_analysis(traj, start_mvt2=t_go)
        time = traj["time"]
        mvt = traj["angle_deg"]
        rate = 1.0 / (time[1] - time[0])

        if not bhv["ok"] or bhv["amplitude"] < 1:
            varmse = 101.0
            coactP = 0.0
        else:
            i_go = int(np.searchsorted(time, t_go))
            after = mvt[i_go:]
            t_after = time[i_go:]
            moving = np.where(np.abs(after - bhv["startangle"]) > 0.5)[0]
            i_start = int(moving[0])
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
                mnF, mnE = traj["mn"]["FlxAlpha"], traj["mn"]["ExtAlpha"]
                coact = float(np.mean((mnF > -60.0) & (mnE > -60.0)))
                coactP = self.coactP_weight * coact

        endangle = bhv.get("endangle", 0.0)
        startangle = bhv.get("startangle", 0.0)
        row = {
            "sim_nb": self.sim_nb, "varmse": varmse, "ok": True,
            "coactpen": coactP,
            "startangle": startangle, "endangle": endangle,
            "amplitude": endangle - startangle,
            "max_speed": bhv.get("max_speed", 0.0),
            "dur_mvt2": bhv.get("duration", 0.0),
            "xnorm": list(xnorm), "params": params, "origine": origin,
        }
        self.all_runs.append(row)
        if varmse < 1 and coactP < 1.0 and startangle <= 0.1 and \
                (endangle - startangle) >= 10:
            self.family.append(row)
        self.sim_nb += 1
        return row, bhv

    # ------------------------------------------------------------------
    def random_around(self, xnorm, span_pct=None):
        """Tire un voisin de xnorm : perturbation uniforme ±span/2 sur chaque param."""
        span = (self.span if span_pct is None else span_pct) / 100.0
        xnew = []
        for xi in xnorm:
            delta = (np.random.random() - 0.5) * 2 * span
            xnew.append(min(max(xi + delta, 0.0), 1.0))
        return xnew

    # ------------------------------------------------------------------
    def pick_seed(self):
        """Choisit un point de la famille (rotation parmi les plus récents/valides)."""
        if not self.family:
            return self.seed_x
        # explorer surtout les frontières : trier par amplitude et prendre en rotation
        fam = sorted(self.family, key=lambda r: r["amplitude"])
        idx = self.sim_nb % len(fam)
        return fam[idx]["xnorm"]


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--span", type=float, default=5.0)
    ap.add_argument("--nb-extend", type=int, default=30)
    ap.add_argument("--nb-per-iter", type=int, default=12)
    ap.add_argument("--out", default=os.path.join(HERE, "rgep_python_V0_result.json"))
    args = ap.parse_args()

    # point de départ = meilleur du CMA-ES Python
    cma = json.load(open(CMA_RESULT))
    x_best = cma["x_best_normalized"]
    param_names = cma["param_names"]

    backend = PyBackend(V0)
    rgep = RGEP(backend, param_names, x_best, coact_penality=100.0, span=args.span)

    print(f"rGEP tout-Python — span={args.span}%  {args.nb_extend} extensions "
          f"x {args.nb_per_iter} runs")
    t0 = time.time()

    # évalue d'abord le seed lui-même
    row, _ = rgep.evaluate(x_best, origin="seed")
    print(f"  seed: varmse={row['varmse']:.4f} ampl={row['amplitude']:.1f}")

    for it in range(args.nb_extend):
        t_iter = time.time()
        # cible d'amplitude : étendre les frontières de la carte
        # (alterner : petite / moyenne / grande amplitude)
        target_amp = [10, 30, 50, 70, 90, 110][it % 6]
        best_close = None
        if rgep.family:
            fam_ok = [r for r in rgep.family
                      if abs(r["amplitude"] - target_amp) < 15]
            base = (fam_ok[0] if fam_ok else
                    min(rgep.family, key=lambda r: abs(r["amplitude"] - target_amp)))
        else:
            base = rgep.seed_x
        # La variable base est un dict (row) ou une liste ? normalisons:
        x_base = base["xnorm"] if isinstance(base, dict) else base

        n_valid_iter = 0
        for k in range(args.nb_per_iter):
            xnew = rgep.random_around(x_base)
            row, _ = rgep.evaluate(xnew, origin=f"ext{it}")
            if row["varmse"] < 1:
                n_valid_iter += 1
        print(f"  ext {it:2d}: cible {target_amp:3d}° | {n_valid_iter:2d}/{args.nb_per_iter} "
              f"valides | famille={len(rgep.family):4d} | ({time.time()-t_iter:.0f}s)")

    dt = time.time() - t0
    print(f"\n=== FIN rGEP : {rgep.sim_nb} simulations en {dt/60:.1f} min ===")
    print(f"famille de comportements valides: {len(rgep.family)}")
    if rgep.family:
        amps = sorted(r["amplitude"] for r in rgep.family)
        speeds = sorted(r["max_speed"] for r in rgep.family)
        print(f"amplitudes: {amps[0]:.1f}° à {amps[-1]:.1f}°")
        print(f"vitesses:   {speeds[0]:.1f} à {speeds[-1]:.1f} °/s")

    with open(args.out, "w") as f:
        json.dump({
            "span": args.span,
            "nb_extend": args.nb_extend,
            "nb_per_iter": args.nb_per_iter,
            "total_sims": rgep.sim_nb,
            "duration_s": dt,
            "family_size": len(rgep.family),
            "family": [{k: v for k, v in r.items() if k != "params"}
                       for r in rgep.family],
            "all_runs": [{k: v for k, v in r.items() if k != "params"}
                         for r in rgep.all_runs],
        }, f, indent=1)
    print("résultat:", args.out)


if __name__ == "__main__":
    main()
