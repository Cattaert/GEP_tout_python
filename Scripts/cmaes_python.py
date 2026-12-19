#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CMA-ES Python avec pénalités du GEP original — PARALLÉLISÉ.

Conventions (Daniel) :
    - coût CMA = mse (vs template cible 60°) + coactPenality (100/100)
    - + pénalités GEP : max_endangle (120°), min_amplitude (10°), slowMvt
    - validité (csv_thr1) : varmse < 1

Parallélisation : la simulation est pure Python (1M pas), donc on distribue les
simulations d'une population CMA sur les coeurs disponibles via multiprocessing.
Sur la VM Windows (12 coeurs) on attend ~10-12x plus vite qu'en séquentiel.

Usage (Linux 2 coeurs ou Windows 12 coeurs):
    python cmaes_python_parallel.py [--sigma 0.08] [--nb-runs 120] [--workers 12]
"""

import argparse
import json
import os
import pickle
import sys
import time

import numpy as np
from cma import fmin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gep_backend as gpb
import gep_metrics as gm

HERE = os.path.dirname(os.path.abspath(__file__))
# modèles par modèle de simulation (cf. Simulations/<modele>/json/V0.json)
SIM = os.path.join(HERE, "..", "Simulations")
DEFAULT_MODEL = os.path.join(SIM, "mod52par_with_Ia_Ib", "json", "V0.json")
MODEL_PATH = DEFAULT_MODEL      # fixé par main() (--model), lu par les workers
RATE_OVERRIDE = None            # fixé par main() (--rate)
ANGLE2_OVERRIDE = None          # fixé par main() (--angle2, la cible angulaire)
ENDMVT2_OVERRIDE = None         # fixé par main() (--endmvt2, la fin du mvt cible)

MAX_STIM = 40.0
MAX_G = 10.0

# Bornes réelles par paramètre (convention GEP)
def param_bounds(name):
    """Bornes selon Daniel (convention GEP) :
    - TOUTES les stimulations (I_set, CurrentOn, y compris MN gamma) : [-20, +20]
    - synapses g_max : [0, 40]
    (normalisations différentes pour ces deux catégories)"""
    if name.endswith("_St2.CurrentOn") or name.endswith(".I_go") or \
       name.endswith(".I_set"):
        return -20.0, 20.0
    if ".SynAmp" in name or ".g_max" in name:
        return 0.0, 40.0
    if "gamma_freq" in name:
        return 0.0, 200.0
    if "F_gamma" in name:
        return 0.0, 0.2
    return 0.0, 1.0


# ------------------------- worker (1 simulation) ---------------------------

def evaluate_worker(args):
    """Évalue 1 jeu de paramètres : (params, config). Exécuté par un process fils.
    args = (params, t_go, total_time, coactP_weight, aim_amp[, use_jit])
    — use_jit (optionnel, défaut False) : simulation par le backend JIT numba
    (gain ~x100, err identiques à ~1e-5 près; revalider les candidats avec le
    backend de référence).
    Métrique = pipeline complet du GEP original (getbehavElts -> testquality) :
    template ADAPTÉ au mouvement produit (gestion oscillations/overshoot/non-
    stabilisation), varmse, coactP fenêtres GEP, pénalités GEP.
    Coût CMA = CMA_err (mse_cible + coactP + otherP + slowMvtP). [Daniel]"""
    params, t_go, total_time, coactP_weight, aim_amp = args[:5]
    use_jit = bool(args[5]) if len(args) > 5 else False
    # model_path en args[6]: OBLIGATOIRE sur Windows spawn (la globale
    # MODEL_PATH du père n'est pas propagée aux workers réimportés)
    model_path = args[6] if len(args) > 6 else MODEL_PATH
    try:
        if use_jit:
            import jit_backend as jb
            b0 = gpb.PyBackend(model_path)
            st_ = jb.extract(b0, params=params)
            traj = jb.run_jit(st_, collect_every=10)
        else:
            backend = gpb.PyBackend(model_path)
            backend.set_params(params)
            traj = backend.run()
    except Exception as e:
        return {"ok": False, "error": str(e), "mse": 1e6, "coactP": 0.0,
                "err": 1e6}

    optSet = dict(gm.GEP_PARAMS)
    # rate surchargeable (Daniel 13 nov: 1000 Hz = precision ms des durees)
    if RATE_OVERRIDE is not None:
        optSet["rate"] = float(RATE_OVERRIDE)
    # la cible angulaire surchargeable (--angle2, la demande Daniel 17 déc :
    # une cible d'amplitude quelconque, ex. 90° au lieu de 60°)
    if ANGLE2_OVERRIDE is not None:
        optSet["angle2"] = float(ANGLE2_OVERRIDE)
    # la fenêtre du mouvement cible (--endmvt2 : la vitesse cible via la durée,
    # ex. endMvt2=5.45 pour 90° en 0,45 s ≈ 200°/s)
    if ENDMVT2_OVERRIDE is not None:
        optSet["endMvt2"] = float(ENDMVT2_OVERRIDE)
    optSet["xCoactPenality1"] = coactP_weight
    optSet["xCoactPenality2"] = coactP_weight
    try:
        res = gm.getbehavElts(traj, optSet)
    except Exception as e:
        return {"ok": False, "error": "getbehavElts: %s" % e, "mse": 1e6,
                "coactP": 0.0, "err": 1e6}

    mse = res["mse"]                    # varmse + slowMvtP + otherP (GEP original)
    coactP = res["coactpenality"]       # coactP1 + coactP2 (fenêtres GEP)
    # DEUX erreurs (nomenclature Daniel, 27 oct):
    #  - CMA_err = mse_cible + coactP + otherP + slowMvtP : écart au
    #    MOUVEMENT CIBLE INVARIABLE (0°->60°) -> c'est LUI que le CMA minimise
    #  - err = varmse + coactP + otherP : écart au template ADAPTÉ
    #    -> sauvegardé avec varmse et mse, c'est lui qui servira au rGEP
    CMA_err = float(res.get("CMA_err", res["mse"] + coactP))
    err = float(res.get("err", res.get("varmse", 0.0) + coactP))
    varmse = float(res.get("varmse", 0.0))
    bhv = {"startangle": res["startangle"], "endangle": res["endangle"],
           "amplitude": res["endangle"] - res["startangle"],
           "max_speed": abs(res["max_speed"]), "duration": res["duration"],
           "oscil1": res["oscil1"], "oscil2": res["oscil2"],
           "endMvt2T": res["endMvt2T"], "ok": res["ok"]}
    # VALIDITÉ (Daniel, 26 oct): un comportement n'est valide que si
    # err < 1 (la varmse ne concerne que la dynamique minimum jerk; les
    # autres conditions — dont start_angle=0 à t=5s, butées, stabilisation
    # — sont incluses dans err via les pénalités GEP).
    valid = (res["ok"] and err < 1.0)
    return {"ok": res["ok"], "mse": mse, "varmse": varmse,
            "mse_cible": res.get("mse_cible"),
            "CMA_err": CMA_err,
            "err": err,
            "coactP": coactP,
            "coactP1": res["coactP1"], "coactP2": res["coactP2"],
            "penalities": res["otherpenality"], "err": err, "valid": valid,
            "bhv": bhv}


# ------------------------------- classe CMA --------------------------------

class ParallelCmaes:
    def __init__(self, param_names, coactP_weight=100.0, aim_amp=60.0,
                 workers=None, use_jit=False, objectif="CMA_err",
                 base_params=None):
        self.param_names = param_names
        self.coactP_weight = coactP_weight
        self.aim_amp = aim_amp
        self.use_jit = use_jit
        # objectif du CMA: "CMA_err" (cible invariable 60°) ou "err"
        # (varmse + pénalités, template adapté — même métrique que le rGEP)
        self.objectif = objectif
        # socle x0 COMPLET (fix 12 nov): les params dont_touch de la graine
        # (ex FlxIb_FloxPn.g_max=0.1 du mécanisme FlxIb) doivent atteindre le
        # worker, sinon le V0 les écrase et le mécanisme disparaît
        self.base_params = dict(base_params) if base_params else {}
        self.workers = workers or max(1, (os.cpu_count() or 2))
        self.sim_nb = 0
        self.best = {"CMA_err": 1e12, "params": None, "x": None}
        self.best_fit = float("inf")   # meilleure fitness selon l'objectif choisi
        self.valid_runs = []
        self.all_runs = []          # TOUS les runs évalués (comme rGEP/station)

    def to_real(self, xnorm):
        real = {}
        for name, xi in zip(self.param_names, xnorm):
            rmin, rmax = param_bounds(name)
            real[name] = rmin + float(xi) * (rmax - rmin)
        return real

    def eval_population(self, xs):
        """Évalue une population de x normalisés en parallèle.
        Objectif CMA = CMA_err (écart au mouvement cible invariable + pénalités).
        [Daniel 27 oct: le CMA converge sur CMA_err; err/varmse servent au rGEP]"""
        from multiprocessing import Pool
        jobs = []
        for x in xs:
            params = self.to_real(x)
            # socle x0 complet + les ajustables réglés par-dessus (fix 12 nov)
            if self.base_params:
                params = {**self.base_params, **params}
            jobs.append((params, 5.0, 10.0, self.coactP_weight, self.aim_amp,
                         self.use_jit, os.path.abspath(MODEL_PATH)))
        with Pool(self.workers) as pool:
            results = pool.map(evaluate_worker, jobs)
        out = []
        for x, r in zip(xs, results):
            self.sim_nb += 1
            r["x"] = list(x)
            r["params"] = self.to_real(x)
            r["sim_nb"] = self.sim_nb
            # TOUS les runs (même ok=False: structure identique au rGEP/station)
            if "bhv" in r:
                self.all_runs.append({
                    "params": r["params"], "bhv": r["bhv"],
                    "varmse": r.get("varmse", r.get("mse")),
                    "CMA_err": r.get("CMA_err"), "err": r.get("err"),
                    "mse": r.get("mse"),
                    "mse_cible": r.get("mse_cible"),
                    "coactP": r.get("coactP"),
                    "ok": r.get("ok", False),
                    "sim_nb": r["sim_nb"]})
            if r.get("valid"):
                self.valid_runs.append({"sim_nb": r["sim_nb"], "err": r.get("err"),
                                        "varmse": r.get("varmse", r["mse"]),
                                        "amplitude": r["bhv"].get("amplitude", 0.0),
                                        "max_speed": r["bhv"].get("max_speed", 0.0),
                                        "xnorm": list(x)})
            fit = r.get(self.objectif, 1e12)
            if fit < self.best_fit:
                self.best_fit = fit
                self.best = dict(r)
            out.append(fit)
        return out

    def run(self, x0, sigma, nbevals, popsize=None):
        """CMA-ES manuel (générations complètes) pour paralléliser proprement.
        nbevals = budget total de simulations (s'arrête dès qu'il est atteint)."""
        import pickle
        from cma import CMAEvolutionStrategy
        es = CMAEvolutionStrategy(x0, sigma,
                                  {"bounds": [0.0, 1.0], "seed": 0,
                                   "popsize": popsize or 12, "verbose": -9})
        while not es.stop() and self.sim_nb < nbevals:
            xs = es.ask()
            errs = self.eval_population(xs)
            es.tell(xs, errs)
            print(f"  gen {es.countiter:3d}: pop évaluée ({self.sim_nb} sims) "
                  f"best err={self.best['err']:.3f} valides={len(self.valid_runs)}",
                  flush=True)
            # Sauvegarde périodique du meilleur (résistant aux interruptions)
            with open(os.path.join(HERE, "cmaes_parallel_state.pkl"), "wb") as f:
                pickle.dump({"best": self.best, "valid_runs": self.valid_runs,
                             "sim_nb": self.sim_nb}, f)
        return es


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sigma", type=float, default=0.08)
    ap.add_argument("--nb-runs", type=int, default=2000,
                    help="budget total de simulations")
    ap.add_argument("--pop", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--x0", default=None,
                    help="json {param: valeur réelle} ; défaut = défauts V0")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="json du modèle (Simulations/<modele>/json/V0.json)")
    ap.add_argument("--out", default=os.path.join(HERE, "cmaes_result.json"))
    ap.add_argument("--jit", action="store_true",
                    help="simulation par le backend JIT numba (gain ~x100; "
                         "revalider les graines candidates avec le backend "
                         "de référence)")
    ap.add_argument("--seed", type=int, default=0, help="graine CMA-ES")
    ap.add_argument("--angle2", type=float, default=None,
                    help="la cible angulaire du template CMA (défaut 60° ; "
                         "ex. 90 pour une cible 90°)")
    ap.add_argument("--endmvt2", type=float, default=None,
                    help="la fin du mouvement cible (endMvt2, défaut 6.49 s) — "
                         "serre la fenêtre pour viser une vitesse (ex. 5.45 "
                         "pour ~200°/s sur 90°)")
    ap.add_argument("--rate", type=float, default=None,
                    help="rate de la metrique Hz (defaut 100 = chart "
                         "AnimatLab; 1000 = precision ms des durees)")
    ap.add_argument("--objectif", choices=["CMA_err", "err"], default="CMA_err",
                    help="objectif du CMA: CMA_err (cible invariable 60°) ou "
                         "err (varmse + pénalités, template adapté = métrique rGEP)")
    args = ap.parse_args()

    global MODEL_PATH, RATE_OVERRIDE
    MODEL_PATH = args.model            # lu par les workers du Pool
    RATE_OVERRIDE = args.rate          # lu par les workers du Pool
    global ANGLE2_OVERRIDE, ENDMVT2_OVERRIDE
    ANGLE2_OVERRIDE = getattr(args, "angle2", None)  # la cible angulaire (90°)
    ENDMVT2_OVERRIDE = getattr(args, "endmvt2", None)  # la fin du mvt cible
    backend = gpb.PyBackend(args.model)
    names = list(backend.get_adjustable_params())   # ajustables marqués dans le json
    stim_go = [n for n in names if n.endswith("_St2.CurrentOn")]
    stim_set = [n for n in names if n.endswith(".I_set")]
    syn = [n for n in names if ".g_max" in n]
    print(f"CMA-ES : {len(names)} ajustables "
          f"({len(stim_set)} I_set + {len(stim_go)} GO + {len(syn)} g_max) "
          f"sur {args.workers or os.cpu_count()} workers", flush=True)

    # ---- x0 : défauts V0 normalisés, clampés, strictement intérieurs ----
    if not args.x0 and os.path.exists(os.path.join(HERE, "cmaes_best_params.json")):
        args.x0 = os.path.join(HERE, "cmaes_best_params.json")
        print("x0 = warm restart from previous best:", args.x0, flush=True)
    if args.x0:
        with open(args.x0) as f:
            real0 = json.load(f)
        missing = [n for n in names if n not in real0]
        assert not missing, f"x0 incomplet, manque: {missing}"
    else:
        real0 = {}
        for n in names:
            path = backend.mapping[n]
            sub = backend.dic_model
            for k in path:
                sub = sub[k]
            real0[n] = float(sub)
    x0 = []
    for n in names:
        rmin, rmax = param_bounds(n)
        v = min(max(float(real0[n]), rmin), rmax)   # clamp aux bornes Daniel
        # FIX 12 nov: PAS de clamp "strictement intérieur" — le 1e-3
        # réactivait les 8 synapses coupées à g_max=0 de la graine de Daniel
        # (0 -> 0.04 !) et détruisait le mouvement (butée 908°/s, CMA 846).
        # La lib cma gère les bornes exactes.
        x0.append(min(max((v - rmin) / (rmax - rmin), 0.0), 1.0))

    opt = ParallelCmaes(names, coactP_weight=100.0, aim_amp=60.0,
                        workers=args.workers, use_jit=args.jit,
                        objectif=getattr(args, "objectif", "CMA_err"),
                        base_params=real0)
    print(f"objectif CMA: {opt.objectif}", flush=True)
    if args.jit:
        print("mode JIT: simulations ~x100 plus rapides (err à ~1e-5 près; "
              "revalider les candidats avec le backend de référence)",
              flush=True)
    t0 = time.time()
    # ---- CMA-ES manuel (générations complètes) + état périodique ----
    # budget forcé (pas d'arrêt auto), comme la station
    from cma import CMAEvolutionStrategy
    es = CMAEvolutionStrategy(x0, args.sigma,
                              {"bounds": [0.0, 1.0], "seed": args.seed,
                               "popsize": args.pop, "verbose": -9})
    # ---- x0 évalué en premier (fix 12 nov): le CMA n'échantillonne jamais
    # x0 lui-même; or autour d'une graine parfaite très fragile (fenêtre de
    # vie étroite — la moindre variation σ casse la détection), le CMA doit
    # connaître le score du point de départ pour orienter sa descente.
    first_iter = True
    while opt.sim_nb < args.nb_runs:
        xs = es.ask()
        if first_iter:
            xs[0] = list(x0)
            first_iter = False
        errs = opt.eval_population(xs)
        es.tell(xs, errs)
        dtm = (time.time() - t0) / 60.0
        eta = dtm / max(opt.sim_nb, 1) * (args.nb_runs - opt.sim_nb)
        n_err1 = sum(1 for r in opt.all_runs if r.get("err", 1e9) < 1)
        print(f"  gen {es.countiter:3d}: pop évaluée ({opt.sim_nb}/{args.nb_runs} sims, "
              f"{dtm:.1f} min, ETA {eta:.0f} min) best {opt.objectif}="
              f"{opt.best_fit:.4f} err<1={n_err1}", flush=True)
        # état résistant aux interruptions + best pour warm restart
        with open(os.path.join(HERE, "cmaes_state.pkl"), "wb") as f:
            pickle.dump({"best": opt.best, "valid_runs": opt.valid_runs,
                         "sim_nb": opt.sim_nb, "nb_runs": args.nb_runs,
                         "t0": t0}, f)
        if opt.best.get("params"):
            with open(os.path.join(HERE, "cmaes_best_params.json"), "w") as f:
                json.dump(opt.best["params"], f, indent=1)
    dt = time.time() - t0

    print("\n================ RÉSULTAT CMA ================")
    print(f"{opt.sim_nb} simulations en {dt/60:.1f} min "
          f"({dt/max(opt.sim_nb,1):.1f} s/sim effective)"
          + (" [JIT]" if args.jit else ""))
    print(f"meilleur CMA_err={opt.best['CMA_err']:.4f}")
    print(f"  mse_cible={opt.best.get('mse_cible', 0):.4f} "
          f"varmse={opt.best.get('varmse', 0):.4f} "
          f"coactP={opt.best.get('coactP', 0):.3f} "
          f"valide(err<1)={opt.best.get('valid')}")
    bhv = opt.best.get("bhv", {})
    print(f"  amplitude={bhv.get('amplitude', 0):.2f}° "
          f"speed={bhv.get('max_speed', 0):.1f}°/s durée={bhv.get('duration', 0):.2f}s")
    n_err1 = sum(1 for r in opt.all_runs if r.get("err", 1e9) < 1)
    print(f"comportements err<1 dans le run: {n_err1} "
          f"(err<5: {sum(1 for r in opt.all_runs if r.get('err', 1e9) < 5)})")

    # json: structure all_runs (identique rGEP/station) + best
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        # model = le nom du modèle, déduit du chemin du V0 :
        _sim = os.path.dirname(os.path.dirname(os.path.abspath(MODEL_PATH)))
        json.dump({"all_runs": opt.all_runs,
                   "best": {k: v for k, v in opt.best.items() if k != "x"},
                   "param_names": names,
                   "valid_runs": opt.valid_runs,
                   "total_sims": opt.sim_nb, "duration_s": dt,
                   "sigma": args.sigma, "popsize": args.pop,
                   "jit": args.jit, "seed": args.seed,
                   "run_dir": os.path.basename(os.path.dirname(
                       os.path.abspath(args.out))),
                   "model": os.path.basename(_sim),
                   "model_path": os.path.abspath(MODEL_PATH),
                   "x0_source": args.x0 or "defaults_V0"}, f, indent=1)
    print("résultat:", args.out)

    # CONVENTION 6.4 RÉVISÉE (Daniel 15 déc) : result.json simplement (le json
    # porte run_dir + model pour titrer les figures)
    try:
        out_json = os.path.join(os.path.dirname(os.path.abspath(args.out)),
                                "result.json")
        if os.path.abspath(args.out) != os.path.abspath(out_json):
            import shutil
            shutil.copyfile(args.out, out_json)
            print("RESULT JSON (convention 6.4):", out_json)
    except Exception as e:
        print("la convention 6.4: échec de la copie:", e)

    # le x0 utilisé est COPIÉ dans le répertoire du résultat (la demande
    # Daniel 18 déc : le x0 d'un CMAes vit à côté de son résultat)
    try:
        if args.x0 and os.path.exists(args.x0):
            import shutil
            out_x0 = os.path.join(os.path.dirname(os.path.abspath(args.out)),
                                  "x0_utilise.json")
            shutil.copyfile(args.x0, out_x0)
            print("X0 COPIÉ:", out_x0)
    except Exception as e:
        print("la copie du x0:", e)

    # csv famille (même structure que le rGEP et la station)
    import csv as _csv
    csv_path = os.path.splitext(args.out)[0] + "_family.csv"
    cols = ["num", "endangle", "amplitude", "max_speed", "duration",
            "endMvt2T", "varmse", "coactP", "otherP", "err", "mse_cible",
            "CMA_err"]
    with open(csv_path, "w", newline="") as f:
        w = _csv.writer(f, delimiter="\t")
        w.writerow(cols)
        for i, run in enumerate(opt.all_runs):
            bhv = run.get("bhv", {})
            pen = run.get("penalities", {})
            otherP = (sum(float(v) for v in pen.values()
                          if isinstance(v, (int, float)))
                      if isinstance(pen, dict) else 0.0)
            w.writerow([i] + [
                f"{bhv.get('endangle', 0):.4f}",
                f"{bhv.get('amplitude', 0):.4f}",
                f"{bhv.get('max_speed', 0):.4f}",
                f"{bhv.get('duration', 0):.4f}",
                f"{bhv.get('endMvt2T', 0):.4f}",
                f"{run.get('varmse', 0) or 0:.4f}",
                f"{run.get('coactP', 0) or 0:.4f}",
                f"{otherP:.4f}",
                f"{run.get('err', 0) or 0:.4f}",
                f"{run.get('mse_cible') or 0:.4f}",
                f"{run.get('CMA_err') or 0:.4f}"])
    print("csv famille:", csv_path)


if __name__ == "__main__":
    main()
