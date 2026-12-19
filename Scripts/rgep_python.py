#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rGEP Python V2 — FIDÈLE au rGEP original de Daniel (gep_tool_box.py) :

1. MÉTRIQUE : pipeline GEP complet (getbehavElts → testquality) via
   gep_metrics.py. Par convention (Daniel) :
     - varmse  = mse du mouvement par rapport à SON PROPRE template adapté
                 (estimé par getbehavElts : amplitude, durée, vitesse max),
                 HORS pénalités
     - mse     = mse par rapport au TEMPLATE CIBLE du CMA (60°) [non utilisé
                 dans le rGEP, conservé en colonne informative du CSV]
     - err     = varmse + coactpenality + otherpenalities  → VALIDITÉ : err < 1

2. SÉLECTION DES CIBLES (aim_behav_extend, gep_tool_box.py l.63-123) :
     - si N < 100 valides : les N comportements × 4 répétitions comme cibles
       ("Cette astuce permet de multiplier les simulations pour augmenter les
       chances d'obtenir des comportements valides" — Daniel)
     - si N >= 100 : algorithme LoDD (Functions/lodd.py) qui trouve les
       comportements en BORDURE du nuage de points (endangle, max_speed),
       × 4/3/2/1 répétitions selon la taille de la bordure

3. TIRAGE (exec_gep_rand/exec_rand_param, l.251-535) :
     pour chaque cible → closest_behav dans la famille (findClosestPair_behav,
     distance dans le plan endangle/max_speed) → perturbation UNIFORME de SES
     paramètres : randpar ∈ (-1,1) × span/200, clamp borné par set_limits
     (param invalide → retiré vers l'intérieur).

4. CSV : colonnes varmse et err demandées par Daniel + mse informative.
"""

import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gep_backend as gpb
from cmaes_python import evaluate_worker, param_bounds
from gep_backend import movement_analysis
import gep_metrics as gm

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(HERE, "..", "Simulations")
DEFAULT_MODEL = os.path.join(SIM, "mod52par_with_Ia_Ib", "json", "V0.json")
MODEL_PATH = DEFAULT_MODEL      # fixé par main() (--model), lu par les workers
_backend_cache = {}             # model_path -> PyBackend (FIX 19 nov:
                                # le PyBackend est cher a construire et
                                # independant des params; 1 par worker)

# cibles d'amplitude pour le tout premier remplissage (si aucune famille)
TARGETS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]

# seuil LoDD du GEP original
LODD_THRESHOLD = 100


def make_optset(coactP_weight, rate=None):
    optSet = dict(gm.GEP_PARAMS)
    # rate surchargeable (Daniel 13 nov: 1000 Hz pour la précision ms des
    # durées; défaut 100 = le chart AnimatLab historique)
    if rate is not None:
        optSet["rate"] = float(rate)
    optSet["lineStart"] = int(optSet["startEQM"] * optSet["rate"])
    optSet["lineEnd"] = int(optSet["endEQM"] * optSet["rate"])
    optSet["lineStart1"] = int(optSet["startEQM"] * optSet["rate"])
    optSet["lineEnd1"] = int(optSet["endPos1"] * optSet["rate"])
    optSet["lineStart2"] = int(optSet["endMvt2"] * optSet["rate"])
    optSet["lineEnd2"] = int(optSet["endEQM"] * optSet["rate"])
    optSet["collectInterval"] = 1.0 / optSet["rate"]
    optSet["other_constraints"] = {
        "max_endangle": optSet["max_endangle"],
        "min_endangle": optSet["min_endangle"],
        "start_angle": optSet["start_angle"],
        "max_endMN_pot": optSet["max_endMN_pot"],
        "no_preMvt": 1.0}  # tolérance 1° d'excursion avant t=5s (Daniel 5 nov)
    optSet["mn_names"] = ["FlxAlpha", "ExtAlpha"]
    optSet["xCoactPenality1"] = coactP_weight
    optSet["xCoactPenality2"] = coactP_weight
    return optSet


def set_limits(paramserie, span, nb_dim):
    """Clamp borné simple. FIX 26 nov (le constat Daniel: les bassins étroits) :
    l'ANCIEN code replaçait les valeurs hors [0,1] par ~0/~1 (rand*span/1000
    = rand*0.001 avec span 1) — les perturbations atteignant exactement les
    bornes étaient ANNULÉES (ex : les I_set à 0,5 normalisé ± 0,5 → [0,1] →
    ramenés à ~0 nA au lieu de ±20 nA). Le clamp simple conserve la valeur
    perturbée (les bornes réelles sont atteignables)."""
    out = np.asarray(paramserie, dtype=float).copy()
    out[out < 0.0] = 0.0
    out[out > 1.0] = 1.0
    return out


def to_real(xnorm_vec, names):
    real = {}
    for name, xi in zip(names, xnorm_vec):
        rmin, rmax = param_bounds(name)
        real[name] = rmin + float(xi) * (rmax - rmin)
    return real


def to_norm(params, names):
    x = []
    for name in names:
        rmin, rmax = param_bounds(name)
        x.append((params[name] - rmin) / (rmax - rmin))
    return np.array(x)


def spans_adaptatifs(family, names, span, mini=1e-4):
    """SPAN ADAPTATIF PAR PARAMÈTRE (l'idée de génie de Daniel, le 26 nov) :
    les précisions requises s'étalent sur un facteur 100 (FlxPn_St2 ±0,8 nA
    vs FlxIbInt.I_set ±0,007 nA) — un span uniforme ne peut pas servir tous
    les paramètres : le petit piège dans le bassin, le gros détruit les
    réglages fins.

    Le span individuel = le std des valeurs du paramètre DANS LA FAMILLE
    valide de départ (la dispersion naturelle des équilibres atteignables),
    borné par [mini, span/100] (le plafond = le span global en fraction de
    la plage : ne jamais dépasser le span demandé).

    Retourne {nom_param: span_en_unités_normalisées [0,1]}.
    """
    if not family:
        return {}
    X = np.array([[f["params"].get(n, np.nan) for n in names] for f in family],
                 dtype=float)
    out = {}
    for i, n in enumerate(names):
        col = X[:, i]
        col = col[~np.isnan(col)]
        if len(col) < 2:
            continue
        rmin, rmax = param_bounds(n)
        plage = (rmax - rmin) or 1.0
        sd_norm = col.std() / plage            # la dispersion en normalisé
        sd_norm = max(sd_norm, mini)           # ne jamais coller à zéro
        sd_norm = min(sd_norm, span / 100.0)   # le plafond: le span global
        out[n] = sd_norm
    return out


def lodd_border_points(X, k_num=20):
    """LoDD : indices des points de bordure du nuage X (N,2).
    Copie fidèle de Functions/lodd.py (sklearn NearestNeighbors)."""
    from sklearn.neighbors import NearestNeighbors
    n, d = X.shape
    knn = NearestNeighbors(n_neighbors=k_num + 1).fit(X)
    knn_dis, get_knn = knn.kneighbors(X)
    get_knn = get_knn[:, 1:]
    knn_dis = knn_dis[:, 1:]
    w = 0.5
    lodd = np.zeros(n)
    for i in range(n):
        knn_pts = X[get_knn[i], :] - X[i]
        mapX = knn_pts / knn_dis[i][:, np.newaxis]
        covMat = np.cov(mapX, rowvar=False) * (k_num - 1) / k_num
        lamda_sum = np.sum(np.diag(covMat))
        lamda_sum_2 = np.sum(np.diag(np.dot(covMat, covMat)))
        lodd[i] = w * lamda_sum ** 2 + (d * (1 - w) / (d - 1)) * (lamda_sum ** 2 - lamda_sum_2)
    sort_ang = np.sort(lodd)
    lodd_thre = sort_ang[int(np.ceil(n * 0.1)) - 1]
    bou_id = np.where(lodd <= lodd_thre)[0]
    return bou_id


def select_aims(family, behav_col=(3, 6), scale=(100, 100)):
    """aim_behav_extend fidèle : cibles = pourtour LoDD si N>=100,
    sinon TOUS les comportements × 4 (régime 'multiplier les simulations')."""
    N = len(family)
    if N == 0:
        return []
    # espace endangle (behav_col[0]=3) × max_speed (behav_col[1]=6)
    pts = np.array([[f["bhv"]["endangle"], f["bhv"]["max_speed"]] for f in family])
    rel = pts / np.array(scale)          # normalisation GEP (/100, /100)

    if N < LODD_THRESHOLD:
        # régime 1 : tous les comportements × 4 (l.85-87 : int=bou=all)
        bou_pts = np.arange(N)
        repeated = 4
        print(f"  cibles: N={N} < 100 -> TOUS les comportements x{repeated}")
    else:
        # régime 2 : LoDD sur le nuage normalisé
        ratio = 10 / (np.log10(N) ** 4)   # l.89
        bou_pts = lodd_border(rel, k_num=20, ratio=ratio)
        if len(bou_pts) < 30:
            repeated = 4
        elif len(bou_pts) < 50:
            repeated = 3
        elif len(bou_pts) < 80:
            repeated = 2
        else:
            repeated = 1
        print(f"  cibles: LoDD N={N} -> {len(bou_pts)} points de bordure x{repeated}")

    aim_list = []
    for rg in bou_pts:
        aim_x = scale[0] * rel[rg][0]      # dé-normalisation (l.109-110)
        aim_y = scale[1] * rel[rg][1]
        for _ in range(repeated):
            aim_list.append([aim_x, aim_y])
    return aim_list


def lodd_border(X, k_num=20, ratio=0.1):
    from sklearn.neighbors import NearestNeighbors
    n, d = X.shape
    knn_dis, get_knn = NearestNeighbors(n_neighbors=k_num + 1).fit(X).kneighbors(X)
    get_knn = get_knn[:, 1:]
    knn_dis = knn_dis[:, 1:]
    w = 0.5
    lodd = np.zeros(n)
    for i in range(n):
        knn_pts = X[get_knn[i], :] - X[i]
        mapX = knn_pts / knn_dis[i][:, np.newaxis]
        covMat = np.cov(mapX, rowvar=False) * (k_num - 1) / k_num
        lamda_sum = np.sum(np.diag(covMat))
        lamda_sum_2 = np.sum(np.diag(np.dot(covMat, covMat)))
        lodd[i] = w * lamda_sum ** 2 + (d * (1 - w) / (d - 1)) * (lamda_sum ** 2 - lamda_sum_2)
    sort_ang = np.sort(lodd)
    lodd_thre = sort_ang[int(np.ceil(n * ratio)) - 1]
    return np.where(lodd <= lodd_thre)[0]


def find_closest_behav(aim, family, behav_col=(3, 6)):
    """findClosestPair_behav : le comportement de la famille le plus proche de la
    cible dans le plan (endangle, max_speed). Retourne l'indice."""
    pts = np.array([[f["bhv"]["endangle"], f["bhv"]["max_speed"]] for f in family])
    d = np.sqrt(((pts - np.array(aim)) ** 2).sum(axis=1))
    return int(np.argmin(d))


def evaluate_full(args):
    """1 simulation + métrique GEP complète. Retourne dict avec varmse pur, err,
    mse (template cible, informatif), coactP, pénalités, bhv.
    args = (params, optSet[, use_jit]) pour compatibilité multiprocessing.Pool.map.
    Le modèle est lu dans la globale MODEL_PATH (fixée par main() --model).
    use_jit (optionnel, défaut False): simulation par le backend JIT numba
    (gain ~x100, err identiques à ~1e-5 près; revalider les candidats avec le
    backend de référence)."""
    params, optSet = args[0], args[1]
    use_jit = bool(args[2]) if len(args) > 2 else False
    # model_path en args[3]: OBLIGATOIRE sur Windows spawn (globale non propagée)
    model_path = args[3] if len(args) > 3 else MODEL_PATH
    # FIX 19 nov (performance): le PyBackend est CHER (json + build_mapping +
    # _build_model ≈ 8-9 s) et ne depend pas des params -> cache par worker.
    # set_params(params) repositionne les 52 ajustables a chaque job.
    global _backend_cache
    b0 = _backend_cache.get(model_path)
    if b0 is None:
        b0 = gpb.PyBackend(model_path)
        _backend_cache[model_path] = b0
    try:
        # la surcharge du pas de temps (--dt, le 5e élément du tuple ; le 30 nov :
        # le verrou Vortex permet dt jusqu'à 1ms — la validation base8DC)
        # ⚠️ FIX 4 déc : le backend caché construisait _model (mécanique,
        # spindles, GTO — tous prennent dt AU BUILD) au 1er job → mélange dt.
        # ⚠️⚠️ FIX 7 déc (le constat Daniel : « aucun comportement n'est
        # valide » au rejeu du span10 propre) : la purge conditionnelle ne
        # suffit PAS — les 52 params ne s'écrivent QUE dans dic_model
        # (set_params), et _build_model les traduit en objets. Sans rebuild,
        # un worker garde les OBJETS de son 1er job : les g_max/synapses des
        # jobs suivants sont IGNORÉS (seuls I_set/CurrentOn, relus du dic,
        # s'appliquaient) → le run simulait un MÉLANGE graine1+params du job.
        # Le build coûte 0,00 s (mesuré) contre 0,03-0,09 s de sim : purge
        # SYSTÉMATIQUE avant extract → chaque job reconstruit depuis son dic.
        _dt_want = float(args[4]) if len(args) > 4 and args[4] is not None else None
        if _dt_want is not None:
            b0.dic_model.setdefault("globals_parameters", {})["dt"] = _dt_want
        b0._model = None                    # rebuild avec les params DU JOB
        if use_jit:
            import jit_backend as jb
            st_ = jb.extract(b0, params=params)
            traj = jb.run_jit(st_, collect_every=10)
        else:
            backend = b0
            backend.set_params(params)
            traj = backend.run()
    except Exception as e:
        return {"ok": False, "error": str(e), "err": 1e6}

    # 1) métrique GEP (template adapté) → getbehavElts fournit maintenant
    #    varmse (template adapté HORS pénalités), err (= varmse + coactP +
    #    otherP, critère rGEP) et mse_cible + CMA_err (convention CMA)
    try:
        beh = gm.getbehavElts(traj, dict(optSet))
    except Exception as e:
        return {"ok": False, "error": "getbehavElts: %s" % e, "err": 1e6}
    op = sum(v for v in beh["otherpenality"].values() if isinstance(v, (int, float)))
    varmse = beh["varmse"]
    coactP = beh["coactpenality"]
    err = beh["err"]                    # err = varmse + coactP + otherP
    mse_cible = beh.get("mse_cible")    # informatif (convention CMA)

    # 2) mse vs template cible 60° (informatif, convention CMA)
    bhv_a = movement_analysis(traj, start_mvt2=optSet["startMvt2"])
    try:
        time = traj["time"]
        mvt = traj["angle_deg"]
        i_go = int(np.searchsorted(time, optSet["startMvt2"]))
        after = mvt[i_go:]
        t_after = time[i_go:]
        moving = np.where(np.abs(after - bhv_a["startangle"]) > 0.5)[0]
        i_start = int(moving[0])
        speed = np.abs(np.diff(after)) * (1.0 / (time[1] - time[0]))
        moving2 = np.where(speed > 2.0)[0]
        i_end = int(moving2[-1]) + 1 if len(moving2) else len(after) - 1
        aim_amp = 60.0
        run_speed = float(np.max(speed[i_start:i_end]))
        dur_T = 1.875 * aim_amp / max(run_speed, 1e-6)
        seg_t2 = np.clip((t_after[i_start:i_end+1] - t_after[i_start]) /
                         max(dur_T, 1e-6), 0, 1)
        norm_mvt = (after[i_start:i_end+1] - bhv_a["startangle"]) * \
            (aim_amp / max(bhv_a["amplitude"], 1.0))
        template2 = aim_amp * (10*seg_t2**3 - 15*seg_t2**4 + 6*seg_t2**5)
        mse_cible = float(np.sum((norm_mvt - template2) ** 2) / len(norm_mvt))
    except Exception:
        mse_cible = 1e6

    bhv = {"startangle": beh["startangle"], "endangle": beh["endangle"],
           "amplitude": beh["endangle"] - beh["startangle"],
           "max_speed": abs(beh["max_speed"]), "duration": beh["duration"],
           "oscil1": beh["oscil1"], "oscil2": beh["oscil2"],
           "endMvt2T": beh["endMvt2T"], "ok": beh["ok"]}
    return {"ok": beh["ok"], "varmse": varmse, "coactP": coactP,
            "coactP1": beh["coactP1"], "coactP2": beh["coactP2"],
            "penalities": beh["otherpenality"], "otherP": op,
            "err": err, "varr_err": err, "mse": mse_cible,
            "mse_cible": mse_cible, "bhv": bhv,
            "endMvt2T": beh["endMvt2T"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--span", type=float, default=5.0)
    ap.add_argument("--nb-extend", type=int, default=40)
    ap.add_argument("--nb-per-iter", type=int, default=12)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--x0", required=True, help="json params réels OU résultat CMA")
    ap.add_argument("--out", default=os.path.join(HERE, "rgep_VM2_result.json"))
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="json du modèle (Simulations/<modele>/json/V0.json)")
    ap.add_argument("--dt", type=float, default=None,
                    help="surcharge du pas de temps du V0 (s) — ex. 1e-4 = 100µs "
                         "(le verrou Vortex permet dt jusqu'à 1ms)")
    ap.add_argument("--rate", type=float, default=None,
                    help="rate de la metrique Hz (defaut 100 = chart "
                         "AnimatLab; 1000 = precision ms des durees)")
    ap.add_argument("--err-thr", type=float, default=1.0,
                    help="tolérance d'erreur: comportement valide si err < err-thr "
                         "(stratégie dégressive de Daniel: 10 -> 5 -> 2 -> 1)")
    ap.add_argument("--span-table", metavar="FICHIER",
                    help="le json {param: span_valeur_réelle} — les spans individuels mesurés "
                         "(l'analyse de sensibilité fine du 28 nov) — prioritaire sur --span-adaptatif")
    ap.add_argument("--span-adaptatif", action="store_true",
                    help="span individuel par paramètre = le std des valides de la famille "
                         "de départ (l'idée de génie de Daniel 26 nov) — remplace le span uniforme")
    ap.add_argument("--jit", action="store_true",
                    help="simulation par le backend JIT numba (gain ~x100; "
                         "revalider les graines candidates avec le backend "
                         "de référence)")
    args = ap.parse_args()
    workers = args.workers or max(1, (os.cpu_count() or 2))

    global MODEL_PATH
    MODEL_PATH = os.path.abspath(args.model)   # lu par les workers du Pool

    optSet = make_optset(coactP_weight=100.0, rate=args.rate)

    d0 = json.load(open(args.x0))
    # MULTI-GRaines (Daniel, 19 oct) : préserver la diversité des stratégies.
    # --x0 accepte: {"seeds": [params, ...]} | liste json de dicts | résultat
    # CMA (best) | simple dict de params.
    if isinstance(d0, list):
        seeds = [dict(s) for s in d0]
    elif "seeds" in d0:
        seeds = [dict(s) for s in d0["seeds"]]
    elif "best" in d0 and "params" in d0.get("best", {}):
        seeds = [dict(d0["best"]["params"])]
    else:
        seeds = [dict(d0)]
    x_seed = seeds[0]
    names = list(x_seed.keys())
    for s in seeds:
        assert set(s.keys()) == set(names), "seeds avec clés différentes"

    family = []       # comportements valides (err<1)
    all_evals = []    # tout l'historique (informatif)
    seen = set()

    err_thr = args.err_thr

    def is_valid(r):
        # VALIDITÉ (Daniel, 26 oct): err < err_thr — la varmse ne concerne
        # que la dynamique minimum jerk; les autres conditions (start_angle=0
        # à t=5s, butées, stabilisation, co-activation) sont dans err via les
        # pénalités GEP. Seule la valeur de err fait foi.
        return r.get("ok") and r.get("err", 1e6) < err_thr

    def add_if_valid(r, params, force=False):
        # le SEED est toujours accepté (point de départ du bassin), les ajouts
        # suivent la tolérance err_thr (stratégie dégressive de Daniel)
        if force or is_valid(r):
            key = tuple(round(v, 6) for v in params.values())
            if key not in seen:
                seen.add(key)
                family.append({"params": params, "bhv": r["bhv"],
                               "varmse": r["varmse"], "err": r["err"],
                               "mse": r["mse"], "coactP": r["coactP"],
                               "sim_nb": r["sim_nb"]})
                return True
        return False

    from multiprocessing import Pool

    t0 = time.time()
    sim_nb = 0
    print(f"rGEP V2 (fidèle GEP): span={args.span}, {args.nb_extend} extensions "
          f"x {args.nb_per_iter}, workers={workers}, validité err<{args.err_thr}",
          flush=True)

    # seeds : évaluer TOUTES les graines de départ (diversité des stratégies)
    # FIX 19 nov (performance): UN SEUL Pool pour tout le run — l'ancien code
    # recréait le Pool à CHAQUE extension: sur Windows (spawn), 12 processus
    # réimportaient modules + noyau numba ≈ 90-110 s d'overhead par extension
    # (7x le temps de calcul réel!). Mesuré: 0,91 s/sim -> ~0,25 s/sim.
    pool = Pool(workers)
    rs = []
    jobs = [(s, optSet, args.jit, os.path.abspath(MODEL_PATH), args.dt)
            for s in seeds]
    # par lots de 100 (Daniel 19 nov): progression visible + pas de blocage
    # opaque pendant les 1000+ evaluations initiales
    for i0 in range(0, len(jobs), 100):
        rs.extend(pool.map(evaluate_full, jobs[i0:i0 + 100]))
        print(f"seeds évalués: {min(i0 + 100, len(jobs))}/{len(jobs)}",
              flush=True)
    nb_seed_ok = 0
    for s, r in zip(seeds, rs):
        sim_nb += 1
        r["sim_nb"] = sim_nb
        all_evals.append(r)
        add_if_valid(r, s, force=True)
        if r.get("ok"):
            nb_seed_ok += 1
        print(f"seed {len(all_evals)}: err={r['err']:.4f} "
              f"varmse={r.get('varmse', 0):.4f} "
              f"ampl={r['bhv']['amplitude']:.1f}° ok={r.get('ok')}", flush=True)
    print(f"seeds: {len(seeds)} chargés ({nb_seed_ok} simulables), "
          f"famille initiale={len(family)}", flush=True)

    # SPAN ADAPTATIF (l'idée de génie de Daniel 26 nov) : les spans individuels
    # par paramètre, calculés depuis la dispersion de la famille initiale
    spans_par_param = None
    # la TABLE des spans mesurés (prioritaire) : {param: span en valeur réelle}
    if getattr(args, "span_table", None):
        tbl = json.load(open(args.span_table))
        spans_par_param = {}
        for n in names:
            if n in tbl:
                rmin, rmax = param_bounds(n)
                plage = (rmax - rmin) or 1.0
                spans_par_param[n] = abs(tbl[n]) / plage   # la valeur réelle -> normalisé
        print(f"SPAN TABLE: {len(spans_par_param)}/{len(names)} paramètres depuis {args.span_table} "
              f"(min {min(spans_par_param.values()):.2e}, max {max(spans_par_param.values()):.2e} normalisé)",
              flush=True)
    elif getattr(args, "span_adaptatif", False) and family:
        spans_par_param = spans_adaptatifs(family, names, args.span)
        n_ok = len(spans_par_param)
        if n_ok:
            print(f"SPAN ADAPTATIF: {n_ok}/{len(names)} paramètres — "
                  f"les spans individuels = les std des valides "
                  f"(min {min(spans_par_param.values()):.5f}, "
                  f"max {max(spans_par_param.values()):.5f} normalisé)", flush=True)

    it = 0
    target_mode = "auto"
    while it < args.nb_extend:
        # ---- sélection des cibles (aim_behav_extend fidèle) ----
        aims = select_aims(family)
        if not aims:
            # famille vide : cibles tournantes par amplitude autour du seed
            tgt = TARGETS[it % len(TARGETS)]
            aims = [[tgt, 60.0]]
        # un tirage de nb_per_iter voisins réparti sur les cibles (4x répétitions)
        # Perturbation PAR PHASE comme le GEP original (nbstimtrials/nbsyntrials) :
        # ext pair -> perturbe les 8 stim (4 GO + 4 I_set) ; ext impair -> les 6 syn.
        # (évite de bouger les 14 dims simultanément : bassin trop étroit)
        phase_stim = (it % 2 == 0)
        stim_names = [n for n in names if n.endswith("_St2.CurrentOn") or n.endswith(".I_set")]
        syn_names = [n for n in names if ".g_max" in n]
        phase_names = stim_names if phase_stim else syn_names
        xs = []
        for aim in aims[:args.nb_per_iter]:
            rg = find_closest_behav(aim, family) if family else 0
            center = family[rg]["params"] if family else x_seed
            xn = to_norm(center, names)
            randpar = (np.random.random_sample(len(phase_names)) - 0.5) * 2
            idx = [names.index(n) for n in phase_names]
            for j, ix in enumerate(idx):
                # le span individuel (l'adaptatif) ou le global uniforme
                if spans_par_param and names[ix] in spans_par_param:
                    sp_ix = spans_par_param[names[ix]]
                else:
                    sp_ix = args.span / 200.0
                xn[ix] += randpar[j] * sp_ix
            xn = set_limits(xn, args.span, len(names))
            xs.append(to_real(xn, names))
        # compléter si moins de nb_per_iter cibles (recycler)
        while len(xs) < args.nb_per_iter and xs:
            xs.append(xs[len(xs) % max(len(aims), 1) if aims else 0])

        jobs = [(p, optSet, args.jit, os.path.abspath(MODEL_PATH), args.dt)
                for p in xs]
        rs = pool.map(evaluate_full, jobs)
        added = 0
        for p, r in zip(xs, rs):
            sim_nb += 1
            r["sim_nb"] = sim_nb
            all_evals.append(r)
            if add_if_valid(r, p):
                added += 1
        amp_f = [f["bhv"]["amplitude"] for f in family]
        print(f"ext {it:2d}: {added:2d}/{args.nb_per_iter} ajoutés | famille={len(family)} "
              f"| varmse min={min((f['varmse'] for f in family), default=9):.4f} "
              f"| {sim_nb} sims | {time.time()-t0:.0f}s", flush=True)
        with open(args.out, "w") as f:
            json.dump({"all_runs": family, "total_sims": sim_nb,
                       "duration_s": time.time() - t0, "seed": x_seed,
                       "convention": "err = varmse + coactP + otherP ; valide si err<%g" % args.err_thr},
                      f, indent=1)
        it += 1

    # ---- résumé final ----
    amps = [f["bhv"]["amplitude"] for f in family]
    speeds = [f["bhv"]["max_speed"] for f in family]
    errs = [f["err"] for f in family]
    vars_ = [f["varmse"] for f in family]
    print("\n================ RÉSULTAT rGEP ================")
    print(f"{sim_nb} simulations en {(time.time()-t0)/60:.1f} min")
    print(f"famille (err<{err_thr}): {len(family)} comportements valides")
    pool.close()
    pool.join()
    if amps:
        print(f"amplitudes: {min(amps):.1f}° à {max(amps):.1f}°")
        print(f"vitesses: {min(speeds):.1f} à {max(speeds):.1f} °/s")
        print(f"varmse: {min(vars_):.4f} à {max(vars_):.4f}")
        print(f"err:    {min(errs):.4f} à {max(errs):.4f}")
        bins = {}
        for a in amps:
            k = int(a // 10) * 10
            bins[k] = bins.get(k, 0) + 1
        print("distribution:", dict(sorted(bins.items())))
    with open(args.out, "w") as f:
        # model = le nom du modèle, déduit du chemin du V0 :
        # <racine>/Simulations/<modele>/json/V0.json
        _sim = os.path.dirname(os.path.dirname(os.path.abspath(MODEL_PATH)))
        _modele = os.path.basename(_sim)
        json.dump({"all_runs": family, "total_sims": sim_nb,
                   "duration_s": time.time() - t0, "seed": x_seed,
                   "run_dir": os.path.basename(os.path.dirname(
                       os.path.abspath(args.out))),
                   "seeds_nb": len(seeds),
                   "model": _modele,
                   "model_path": os.path.abspath(MODEL_PATH),
                   "convention": "err = varmse + coactP + otherP ; valide si err<%g" % args.err_thr},
                  f, indent=1)
    # CONVENTION 6.4 RÉVISÉE (Daniel 15 déc — le problème longpaths de Windows) :
    # les fichiers s'appellent simplement **result.json** et **result.csv**
    # (le nom du répertoire n'est plus répété dans le fichier) ; le json porte
    # le champ **run_dir** (le nom du répertoire de sortie) et **model** (le
    # nom du modèle, déduit du chemin du V0) pour titrer les figures.
    try:
        rep = os.path.basename(os.path.dirname(os.path.abspath(args.out)))
        out_json = os.path.join(os.path.dirname(os.path.abspath(args.out)),
                                "result.json")
        out_csv = os.path.join(os.path.dirname(os.path.abspath(args.out)),
                               "result.csv")
        if os.path.abspath(args.out) != os.path.abspath(out_json):
            import shutil
            shutil.copyfile(args.out, out_json)
        if family:
            # COLONNES (Daniel 1er déc) : num (1..N), sim_nb, les métriques,
            # puis TOUTES les valeurs des paramètres de chaque sim
            param_names = sorted(family[0]["params"].keys())
            cols = (["num", "sim_nb", "endangle", "amplitude", "max_speed",
                     "duration", "endMvt2T", "varmse", "coactP", "otherP",
                     "err", "mse_cible"] + param_names)
            with open(out_csv, "w") as f:
                f.write(",".join(cols) + "\n")
                for i, fe in enumerate(family, start=1):
                    b = fe["bhv"]
                    vals = ([str(i), str(fe.get("sim_nb", "")),
                             "%.2f" % b["endangle"], "%.2f" % b["amplitude"],
                             "%.1f" % b["max_speed"], "%.3f" % b["duration"],
                             "%.2f" % b["endMvt2T"], "%.5f" % fe["varmse"],
                             "%.4f" % fe["coactP"], "%.4f" % fe.get("otherP", 0.0),
                             "%.5f" % fe["err"], "%.3f" % fe["mse"]])
                    vals += ["%.6g" % fe["params"].get(n, float("nan"))
                             for n in param_names]
                    f.write(",".join(vals) + "\n")
            print("RESULT CSV (convention 6.4):", out_csv,
                  f"({len(cols)} colonnes: num, sim_nb, métriques, {len(param_names)} params)")
    except Exception as e:
        print("la convention 6.4: échec du renommage/copie:", e)
    if family:
        csv = os.path.join(HERE, "rgep_VM2_family_err%g.csv" % args.err_thr)
        cols = ["endangle", "amplitude", "max_speed", "duration", "endMvt2T",
                "varmse", "coactP", "otherP", "err", "mse_cible"]
        with open(csv, "w") as f:
            f.write(",".join(cols) + "\n")
            for fe in family:
                b = fe["bhv"]
                f.write("%.2f,%.2f,%.1f,%.3f,%.2f,%.5f,%.4f,%.4f,%.5f,%.3f\n" % (
                    b["endangle"], b["amplitude"], b["max_speed"], b["duration"],
                    b["endMvt2T"], fe["varmse"], fe["coactP"],
                    fe.get("otherP", 0.0), fe["err"], fe["mse"]))
        print("CSV:", csv)


if __name__ == "__main__":
    main()
