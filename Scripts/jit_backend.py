#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
jit_backend.py — Port numba JIT de la boucle de simulation du backend.

Réplique EXACTEMENT l'ordre des mises à jour de gep_backend.run() (mêmes
lags d'un pas), avec l'état de toutes les composantes dans des arrays numpy
plats. Le kernel est compilé une fois (@njit, cache=True) et partagé par
tous les workers du multiprocessing (cache disque sur Windows/spawn).

Réplique le comportement ACTUEL, y compris la double mise à jour des MN
gamma (une fois en section 0b, une fois dans la boucle générale).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import math
from numba import njit

KEYS = ("Flx", "Ext")
GAMMA_ORDER = ("FlxGammaDyn", "FlxGammaStat", "ExtGammaDyn", "ExtGammaStat")
FIB_PARAMS = ("Ksr", "Kpr", "tau", "beta", "beta_dyn", "beta_stat", "L0pr",
              "L0sr", "Lnsr", "G", "M", "R", "F_gamma", "C_shortening",
              "C_lengthening", "a", "p", "freq_to_activation")
MUS_PARAMS = ("B", "Kpe", "Kse", "max_active_tension", "steepness",
              "x_offset", "y_offset", "L_rest", "L_width")
GTO_PARAMS = ("T_ref", "Ib_ref", "G", "B_col", "a", "T_norm", "tau_fast",
              "dt", "Ib_max", "k_burst", "tau_max", "mode_suivi", "tau_follow",
              "tau_lissage_s")


# ---------------------------------------------------------------------------
# Extraction de l'état du modèle vers des arrays plats
# ---------------------------------------------------------------------------

def extract(backend, params=None):
    # IMPORTANT: set_params AVANT _build_model — le modèle est construit
    # depuis le dic, il faut donc appliquer les params d'abord (sinon les
    # g_max des objets restent aux valeurs du json et non de la graine)
    if params is not None:
        backend.set_params(params)
    if backend._model is None:
        backend._model = backend._build_model()
    model = backend._model
    dic = backend.dic_model

    neurons = model["neuron"]
    afferents = model.get("afferent", {})
    synapses = model["synapse"]
    spindles = model["spindle"]
    muscles = model["muscle"]
    gtos = model["gto"]
    mech = model["mech"]
    dc = dic.get("descending_commands", dic.get("stimulations", {}))

    neurons_all = dict(model["neuron"])
    for n, obj in afferents.items():
        neurons_all[n] = obj          # afférents: mêmes attributs Vm/V_rest/tau/Rm
    n_names = list(neurons_all.keys())
    n_idx = {n: i for i, n in enumerate(n_names)}
    s_names = list(synapses.keys())
    n_n, n_s = len(n_names), len(s_names)

    vm0 = np.array([neurons_all[n].Vm for n in n_names], dtype=np.float64)
    v_rest = np.array([neurons_all[n].V_rest for n in n_names], dtype=np.float64)
    tau_n = np.array([neurons_all[n].tau for n in n_names], dtype=np.float64)
    rm_n = np.array([neurons_all[n].Rm for n in n_names], dtype=np.float64)
    is_aff = np.zeros(n_n, dtype=np.int64)
    for n in afferents:
        is_aff[n_idx[n]] = 1
    i_set = np.zeros(n_n, dtype=np.float64)
    i_go = np.zeros(n_n, dtype=np.float64)
    for n in n_names:
        stim = dc["neuron"].get(n, {})
        i_set[n_idx[n]] = stim.get("I_set", 0.0)
        i_go[n_idx[n]] = stim.get("I_go", 0.0)

    inputs = np.full((n_n, 8), -1, dtype=np.int64)
    n_in = np.zeros(n_n, dtype=np.int64)
    for n in n_names:
        for j, s in enumerate(dic["neuron"][n].get("input_synapse", [])):
            if s in synapses:
                inputs[n_idx[n], n_in[n_idx[n]]] = s_names.index(s)
                n_in[n_idx[n]] += 1

    s_Veq = np.array([synapses[s].Veq for s in s_names], dtype=np.float64)
    s_gmax = np.array([synapses[s].g_max for s in s_names], dtype=np.float64)
    s_thr = np.array([synapses[s].V_thr for s in s_names], dtype=np.float64)
    s_sat = np.array([synapses[s].V_sat for s in s_names], dtype=np.float64)
    s_pre = np.zeros(n_s, dtype=np.int64)
    s_post = np.zeros(n_s, dtype=np.int64)
    for i, s in enumerate(s_names):
        s_pre[i] = n_idx[dic["synapse"][s]["neuron_pre"]]
        s_post[i] = n_idx[dic["synapse"][s]["neuron_post"]]
    s_g = np.array([synapses[s].g for s in s_names], dtype=np.float64)
    s_Isyn = np.array([synapses[s].Isyn for s in s_names], dtype=np.float64)

    # fibres: (Flx bag1, bag2, chain, Ext bag1, bag2, chain)
    fp = np.zeros((6, len(FIB_PARAMS)))
    fs = np.zeros((6, 4))            # T, dT, f_gamma, gamma_freq
    for si, key in enumerate(KEYS):
        sp = spindles[key + "Spindle"]
        for fi, fib in enumerate((sp.dyn_fiber, sp.bag2_fiber, sp.chain_fiber)):
            row = si * 3 + fi
            for pi, p in enumerate(FIB_PARAMS):
                fp[row, pi] = getattr(fib, p)
            fs[row] = (fib.T, fib.dT, fib.f_gamma, fib.gamma_freq)
    sp_L0 = np.array([spindles[k + "Spindle"].L0 for k in KEYS],
                     dtype=np.float64)
    sp_S = np.array([spindles[k + "Spindle"].S for k in KEYS],
                    dtype=np.float64)
    sp_ia = np.array([spindles[k + "Spindle"].Ia for k in KEYS],
                     dtype=np.float64)

    mparams = np.zeros((2, len(MUS_PARAMS)))
    mstate = np.zeros((2, 2))        # T, A
    mus_pre = np.zeros(2, dtype=np.int64)
    for ki, key in enumerate(KEYS):
        m = muscles[key + "Muscle"]
        for pi, p in enumerate(MUS_PARAMS):
            mparams[ki, pi] = getattr(m, p)
        mstate[ki] = (m.T, m.A)
        mus_pre[ki] = n_idx[dic["muscle"][key + "Muscle"]["neuron_pre"]]

    gparams = np.zeros((2, len(GTO_PARAMS)))
    gstate = np.zeros((2, 4))   # x_dyn, T_prev, Ib, T_lissé (EMA du burst)
    dt_g0 = dic["globals_parameters"]["dt"]
    for ki, key in enumerate(KEYS):
        g = gtos[key]
        for pi, p in enumerate(GTO_PARAMS):
            if p == "tau_max" and getattr(g, p, None) is None:
                v = 1e9                      # None -> pas de plafond
            elif p == "mode_suivi":
                v = 1.0 if getattr(g, "mode", "mileusnic") == "suivi" else 0.0
            elif p == "tau_follow":
                v = getattr(g, "tau_follow", 0.05)
            elif p == "tau_lissage_s":
                # lissage du dT/dt du burst: lissage_dTdt pas -> secondes
                v = max(1, int(getattr(g, "lissage_dTdt", 1))) * dt_g0
            else:
                v = getattr(g, p)
            gparams[ki, pi] = v
        gstate[ki] = (g.x_dyn, g.T_prev, g.Ib, g.T_prev)  # T_lissée init = T_prev

    dt_g = dic["globals_parameters"]["dt"]
    total_time = dic["globals_parameters"]["total_time"]
    t_go = dic["globals_parameters"].get("I_go_t", 5.0)
    # indices méch: 0=r_poulie 1=inertie 2=LFlx0 3=LExt0 4=displacement 5=v
    #               6=alpha 7=a 8=dL_Flx 9=dL_Ext 10=d2L_Flx 11=d2L_Ext
    #               12=L_Flx 13=L_Ext 14=B (viscosité musculaire N.s/m)
    #               -- extension tendon géométrique (Daniel 10 nov) --
    #               15=flag_geom 16=a_biceps 17=b_biceps 18=a_triceps
    #               19=b_triceps 20=levier_min 21=alpha_rad 22=v_ang
    #               23=dL_flx_prec 24=dL_ext_prec 25=Lt_b0 26=Lt_t0
    geom = (getattr(mech, "mecanique", "poulie") == "geometrique")
    geom3d = (getattr(mech, "mecanique", "poulie") == "geometrique3d")
    if geom:
        _g = [1.0, mech.a_b, mech.b_b, mech.a_t, mech.b_t, mech.r_min,
              mech.alpha_radian, mech.v_ang, 0.0, 0.0, mech.Lt_b0,
              mech.Lt_t0]
    elif geom3d:
        # Geometrie 3D exacte AnimatLab (17 nov): flag 2.0, indices 15-26
        # comme la 2D (inutilises sauf 21=alpha 22=v_ang 25=Lt_b0 26=Lt_t0),
        # indices 27-38 = les vecteurs 3D relatifs au coude (m):
        # 27-29 a_biceps xyz, 30-32 b_biceps xyz, 33-35 a_triceps xyz,
        # 36-38 b_triceps xyz.
        _g = ([2.0] + [0.0] * 5 + [mech.alpha_radian, mech.v_ang]
              + [0.0] * 2 + [mech.Lt_b0, mech.Lt_t0]
              + list(mech.a_b) + list(mech.b_b)
              + list(mech.a_t) + list(mech.b_t))
    else:
        _g = [0.0] + [0.0] * 11
    # PADDING : toutes les mécaniques ont le même layout (les slots 15-38),
    # les indices du verrou/trapèze (39-44) sont donc identiques pour tous
    while len(_g) < 24:
        _g.append(0.0)
    mech_s = np.array([mech.r_poulie, mech.inertie, mech.LFlxMuscle_init,
                       mech.LExtMuscle_init, mech.displacement, mech.v,
                       mech.alpha, mech.a, mech.dL["Flx"], mech.dL["Ext"],
                       mech.d2L["Flx"], mech.d2L["Ext"], mech.L["Flx"],
                       mech.L["Ext"], mech.B] + _g)
    # LE VERROU VORTEX conditionnel (Daniel 30 nov : « --frictionVortex ») :
    # les slots 39-43 — le drapeau et les paramètres du friction de joint.
    # OFF par défaut (friction_vortex absent ou false) : les anciennes
    # simulations restent EXACTEMENT reproductibles.
    _gpv = dic.get("globals_parameters", {})
    _fv = bool(_gpv.get("friction_vortex", False))
    _trap = bool(_gpv.get("trapeze", False))
    mech_s = np.append(mech_s, np.array([
        1.0 if _fv else 0.0,                                # 39 : le drapeau
        float(_gpv.get("friction_coeff", 0.01)),            # 40
        float(_gpv.get("friction_max_force", 1.0)),         # 41
        float(_gpv.get("friction_lock_v_seuil", 0.02)),     # 42
        float(_gpv.get("friction_static_scale", 1.0)),      # 43
        1.0 if _trap else 0.0,                              # 44 : le trapèze implicite
    ]))

    # mapping gamma -> neurones et fibres
    gamma_idx = np.array([n_idx[g] for g in GAMMA_ORDER], dtype=np.int64)
    fib_of_gamma = np.full((4, 2), -1, dtype=np.int64)
    fib_of_gamma[0] = (0, -1)   # FlxGammaDyn -> Flx bag1
    fib_of_gamma[1] = (1, 2)    # FlxGammaStat -> Flx bag2, chain
    fib_of_gamma[2] = (3, -1)   # ExtGammaDyn -> Ext bag1
    fib_of_gamma[3] = (4, 5)    # ExtGammaStat -> Ext bag2, chain
    ia_aff_idx = np.array([n_idx[k + "Ia"] for k in KEYS], dtype=np.int64)
    ib_aff_idx = np.array([n_idx[k + "Ib"] for k in KEYS], dtype=np.int64)

    # fin de GO par neurone (AnimatLab: impulsions décalées FlxPn/ExtPn)
    _t_go_end_def = dic["globals_parameters"].get("I_go_end")
    t_go_end_n = np.zeros(n_n, dtype=np.float64)
    for i, n in enumerate(n_names):
        _te = dc["neuron"].get(n, {}).get("I_go_end", _t_go_end_def)
        t_go_end_n[i] = -1.0 if _te is None else float(_te)

    return {
        "n_names": n_names, "n_steps": int(total_time / dt_g), "dt": dt_g,
        "t_go": t_go, "tau_aff_ib": dic["globals_parameters"].get(
            "tau_aff_ib", 0.0),
        "tau_aff_ia": float(dic["globals_parameters"].get("tau_aff_ia", 0.0)),
        "vm": vm0, "v_rest": v_rest, "tau_n": tau_n,
        "rm_n": rm_n, "is_aff": is_aff, "i_set": i_set, "i_go": i_go,
        "inputs": inputs, "n_in": n_in, "s_Veq": s_Veq, "s_gmax": s_gmax,
        "s_thr": s_thr, "s_sat": s_sat, "s_pre": s_pre, "s_post": s_post,
        "s_g": s_g, "s_Isyn": s_Isyn, "fib_params": fp, "fib_state": fs,
        "sp_L0": sp_L0, "sp_S": sp_S, "sp_ia": sp_ia,
        "m_params": mparams, "m_state": mstate, "mus_pre": mus_pre,
        "g_params": gparams, "g_state": gstate, "mech_s": mech_s,
        "gamma_freq_sat": backend._gamma_freq_sat,
        "gamma_I50": backend._gamma_I50, "gamma_n": backend._gamma_n,
        "gamma_idx": gamma_idx, "fib_of_gamma": fib_of_gamma,
        "ia_aff_idx": ia_aff_idx, "ib_aff_idx": ib_aff_idx,
        "t_go_end_n": t_go_end_n,
    }


# ---------------------------------------------------------------------------
# Kernel numba
# ---------------------------------------------------------------------------

@njit(cache=True)
def _friction_vortex(couple, v_lin, r_eff, fv_flag, fv_coeff, fv_max, fv_vseuil,
                     fv_static, I, dt):
    """LE VERROU VORTEX (le port JIT du fix 30 nov). NB le 2 déc : le mode
    « frein progressif » (l'intégration interne de la vitesse par le frein) a
    été TESTÉ et ABANDONNÉ — il perturbe le couplage v<->muscles (les dL des
    Hill) et donne un réseau mort. LA SOLUTION DE L'ARRÊT DOUX : le verrou à
    un v_seuil MINUSCULE (le saut de vitesse du verrou = v_seuil/dt devient
    négligeable) + le frein cinétique qui décélère naturellement avant.

    - fv_flag=0 : inchangés (les anciennes simulations reproductibles) ;
    - le couple moteur sous tau_fric ET la vitesse sous v_seuil : VERROU
      (couple et vitesse annulés) ;
    - sinon : le freinage cinétique opposé au mouvement.

    I et dt : ignorés (gardés pour la compatibilité des appels)."""
    if fv_flag < 0.5:
        return couple, v_lin
    tau_fric = fv_max * r_eff          # le mode ABSOLU (indépendant de la charge)
    if abs(couple) <= tau_fric * fv_static and abs(v_lin) <= fv_vseuil:
        return 0.0, 0.0                # le verrou
    if abs(v_lin) > 0.0:
        couple -= (1.0 if v_lin > 0.0 else -1.0) * tau_fric   # le frein cinétique
    return couple, v_lin


@njit(cache=True)
def _kernel(vm0, v_rest, tau_n, rm_n, is_aff, i_set, i_go, inputs, n_in,
            s_Veq, s_gmax, s_thr, s_sat, s_pre, s_post, s_g0, s_Isyn0,
            fp, fs0, sp_L0, sp_S, sp_ia0, mp, ms0, mus_pre, gp, gs0, mech0,
            g_freq_sat, g_I50, g_n_exp, gamma_idx, fib_of_gamma,
            ia_aff_idx, ib_aff_idx, n_steps, dt, t_go, t_go_end_n,
            collect_every, tau_aff_ib, tau_aff_ia):
    n_n = vm0.shape[0]
    n_s = s_Veq.shape[0]
    vm = vm0.copy()
    s_g = s_g0.copy()
    s_Isyn = s_Isyn0.copy()
    fs = fs0.copy()
    sp_ia = sp_ia0.copy()
    ms = ms0.copy()
    gs = gs0.copy()
    mech = mech0.copy()

    n_col = n_steps // collect_every + 1
    out_time = np.zeros(n_col)
    out_angle = np.zeros(n_col)
    out_vm = np.zeros((n_n, n_col))
    out_ia = np.zeros((2, n_col))
    out_ib = np.zeros((2, n_col))
    out_T = np.zeros((2, n_col))
    lim = 130.0 * np.pi / 180.0

    for step in range(n_steps):
        t = step * dt
        # 0) afférents depuis les organes (valeurs du pas précédent)
        for k in range(2):
            v_ia = 147.4 * sp_ia[k] - 65.0
            if v_ia < -65.0:
                # plancher -65 (Daniel 11 nov): frequence negative (artifact
                # spindle au repos) ne doit pas descendre l'afférence sous
                # son potentiel de repos
                v_ia = -65.0
            if tau_aff_ia > 0.0:
                # membrane du neurone Ia: filtre du 1er ordre (Daniel 9 nov,
                # charge du neurone sensoriel — freine la boucle Ia)
                vm[ia_aff_idx[k]] += (dt / tau_aff_ia) * (v_ia - vm[ia_aff_idx[k]])
            else:
                vm[ia_aff_idx[k]] = v_ia
            # base -65 (Daniel 11 nov, aligne sur le V_rest -65 du 9 nov)
            v = -65.0 + gs[k, 2] / 5.0
            if v < -65.0:
                v = -65.0
            elif v > 30.0:
                v = 30.0
            if tau_aff_ib > 0.0:
                # membrane du neurone Ib: filtre du 1er ordre (AnimatLab
                # Daniel: 10 ms -> 100 ms, supprime les oscillations Ib)
                vm[ib_aff_idx[k]] += (dt / tau_aff_ib) * (v - vm[ib_aff_idx[k]])
            else:
                vm[ib_aff_idx[k]] = v
        # 0b) MN gamma: update + sigmoïde courant->fréquence
        for gi in range(4):
            ni = gamma_idx[gi]
            ig = (i_go[ni] if (t >= t_go and
                 (t_go_end_n[ni] < 0.0 or t <= t_go_end_n[ni])) else 0.0)
            i_tot = i_set[ni] + ig
            dvm = (i_tot * rm_n[ni] - vm[ni] + v_rest[ni]) / tau_n[ni]
            vm[ni] += dvm * dt
            i_eff = i_tot if i_tot > 0.0 else 0.0
            freq = (g_freq_sat * math.pow(i_eff, g_n_exp) /
                    (math.pow(i_eff, g_n_exp) + math.pow(g_I50, g_n_exp)))
            for fi in range(2):
                frow = fib_of_gamma[gi, fi]
                if frow >= 0:
                    fs[frow, 3] = freq
        # 1) fuseaux (L, dL, d2L du pas précédent, normalisés par L0)
        for si in range(2):
            L = mech[12 + si] / sp_L0[si]
            dL = mech[8 + si] / sp_L0[si]
            d2L = mech[10 + si] / sp_L0[si]
            dyn_ia = 0.0
            bag2_ia = 0.0
            chain_ia = 0.0
            for fi in range(3):
                row = si * 3 + fi
                Ksr = fp[row, 0]; Kpr = fp[row, 1]; tau_f = fp[row, 2]
                beta = fp[row, 3]; beta_dyn = fp[row, 4]; beta_stat = fp[row, 5]
                L0pr = fp[row, 6]; L0sr = fp[row, 7]; Lnsr = fp[row, 8]
                G = fp[row, 9]; M = fp[row, 10]; F_gamma = fp[row, 12]
                C_short = fp[row, 13]; C_len = fp[row, 14]
                a_exp = fp[row, 15]; p_f = fp[row, 16]; f2a = fp[row, 17]
                # gamma_activation_level
                gf = fs[row, 3]
                if tau_f == 0.0:
                    f_g = math.pow(gf, p_f) / (math.pow(gf, p_f) + math.pow(f2a, p_f))
                    fs[row, 2] = f_g
                else:
                    dfg = (math.pow(gf, p_f) / (math.pow(gf, p_f) + math.pow(f2a, p_f))
                           - fs[row, 2]) / tau_f
                    fs[row, 2] += dfg * dt
                    f_g = fs[row, 2]
                B = beta + beta_dyn * f_g + beta_stat * f_g
                T = fs[row, 0]; dT = fs[row, 1]
                C = C_short if dL < 0.0 else C_len
                d2T = (Ksr / M) * (
                    C * B * (dL - dT / Ksr)
                    + Kpr * (L - L0sr - T / Ksr - L0pr)
                    + M * d2L
                    + F_gamma * f_g
                    - T)
                dT += dt * d2T
                T += dt * dT
                fs[row, 0] = T
                fs[row, 1] = dT
                ia_c = G * (T / Ksr - (Lnsr - L0sr))
                if fi == 0:
                    dyn_ia = ia_c
                elif fi == 1:
                    bag2_ia = ia_c
                else:
                    chain_ia = ia_c
            stat_ia = bag2_ia + chain_ia
            if stat_ia > dyn_ia:
                sp_ia[si] = stat_ia + sp_S[si] * dyn_ia
            else:
                sp_ia[si] = dyn_ia + sp_S[si] * stat_ia
        # 2) neurones non-afférents (gamma inclus: 2e update, cf. backend)
        for ni in range(n_n):
            if is_aff[ni] == 1:
                continue
            i_inj = 0.0
            for j in range(n_in[ni]):
                sj = inputs[ni, j]
                if sj >= 0:
                    i_inj += s_Isyn[sj]
            ig = (i_go[ni] if (t >= t_go and
                 (t_go_end_n[ni] < 0.0 or t <= t_go_end_n[ni])) else 0.0)
            i_tot = i_inj + i_set[ni] + ig
            dvm = (i_tot * rm_n[ni] - vm[ni] + v_rest[ni]) / tau_n[ni]
            vm[ni] += dvm * dt
        # 3) synapses
        for si in range(n_s):
            v_pre = vm[s_pre[si]]
            g = 0.0
            if v_pre > s_thr[si]:
                if v_pre > s_sat[si]:
                    g = s_gmax[si]
                else:
                    g = s_gmax[si] * (v_pre - s_thr[si]) / (s_sat[si] - s_thr[si])
            s_g[si] = g
            s_Isyn[si] = g * (-vm[s_post[si]] + s_Veq[si])
        # 4) muscles Hill
        for ki in range(2):
            V = vm[mus_pre[ki]]
            B = mp[ki, 0]; Kpe = mp[ki, 1]; Kse = mp[ki, 2]
            mat = mp[ki, 3]; steep = mp[ki, 4]; x_off = mp[ki, 5]
            y_off = mp[ki, 6]; L_rest = mp[ki, 7]; L_width = mp[ki, 8]
            L = mech[12 + ki]
            A = mat / (1.0 + math.exp(steep * (x_off - V / 1000.0))) + y_off
            if A < 0.0:
                A = 0.0
            elif A > 400.0:
                A = 400.0
            A *= 1.0 - ((L - L_rest) ** 2 / (L_width ** 2))
            T = ms[ki, 0]
            # NB (30 nov) : le trapèze implicite a été TESTÉ et ABANDONNÉ — le
            # schéma semi-implicite sur le couplage T<->v<->couple est INSTABLE
            # (explosion dès dt=10µs : ampl 119°, err 2019). L'Euler explicite
            # + le verrou Vortex est LA solution validée (stable jusqu'à dt=1ms).
            T += (Kse / B * (B * mech[8 + ki]
                             - (1.0 + Kpe / Kse) * T + A)) * dt
            if T < 0.0:
                T = 0.0
            ms[ki, 0] = T
            ms[ki, 1] = A
        # 5) GTO
        for ki in range(2):
            T = ms[ki, 0]
            T_ref = gp[ki, 0]; Ib_ref = gp[ki, 1]; a_exp = gp[ki, 4]
            T_norm = gp[ki, 5]; Ib_max = gp[ki, 8]; k_burst = gp[ki, 9]
            tau_max = gp[ki, 10]; mode_suivi = gp[ki, 11]
            tau_follow = gp[ki, 12]; tau_lis = gp[ki, 13]
            Tpos = T if T > 0.0 else 0.0
            Ib_ss = Ib_ref * Tpos / T_ref
            if mode_suivi > 0.5:
                # mode "suivi": Ib suit la force avec une constante de temps
                gs[ki, 2] += dt * ((Ib_ss - gs[ki, 2]) /
                                   (tau_follow if tau_follow > 1e-6 else 1e-6))
                ib = gs[ki, 2]
                if ib < 0.0:
                    ib = 0.0
                elif ib > Ib_max:
                    ib = Ib_max
                gs[ki, 2] = ib
                continue
            Beff_num = T if T > 1e-6 else 1e-6
            B_eff = math.pow(Beff_num / T_norm, a_exp)
            tau_dyn = 0.45 / (B_eff if B_eff > 1e-6 else 1e-6)
            if tau_max < tau_dyn:
                tau_dyn = tau_max   # plafond: sans lui x_dyn reste figé quand T->0
            # dT/dt du burst: sur la tension LISSÉE (EMA) si tau_lis > 0 —
            # le ripple numérique de T à 100 kHz sinon devient des rafales Ib
            if tau_lis > 0.0:
                # EMA de T; dT/dt = différence des DEUX dernières EMA
                T_lis_old = gs[ki, 3]
                T_lis = T_lis_old + (dt / tau_lis) * (T - T_lis_old)
                dTdt = (T_lis - T_lis_old) / dt
                gs[ki, 3] = T_lis
            else:
                dTdt = (T - gs[ki, 1]) / dt
            if dTdt < -2000.0:
                dTdt = -2000.0
            elif dTdt > 2000.0:
                dTdt = 2000.0
            burst = k_burst * (dTdt if dTdt > 0.0 else 0.0)
            gs[ki, 0] += dt * ((burst - gs[ki, 0])
                               / (tau_dyn if tau_dyn > 1e-6 else 1e-6))
            gs[ki, 1] = T
            ib = Ib_ss + gs[ki, 0]
            if ib < 0.0:
                ib = 0.0
            elif ib > Ib_max:
                ib = Ib_max
            gs[ki, 2] = ib
        # 6) mécanique
        r_poulie = mech[0]; inertie = mech[1]
        LFlx0 = mech[2]; LExt0 = mech[3]
        if 0.5 < mech[15] < 1.5:
            # tendon géométrique (Daniel 10 nov): levier r(alpha) d'un
            # tendon à 2 points — NUL bras étendu, croissant en flexion
            a_b = mech[16]; b_b = mech[17]; a_t = mech[18]
            b_t = mech[19]; r_min = mech[20]
            alpha = mech[21]; v_ang = mech[22]
            Lt_b = math.sqrt(a_b * a_b + b_b * b_b
                             + 2.0 * a_b * b_b * math.cos(alpha))
            Lt_t = math.sqrt(a_t * a_t + b_t * b_t
                             + 2.0 * a_t * b_t * math.cos(alpha))
            r_b = a_b * b_b * math.sin(alpha) / Lt_b
            if r_b < r_min:
                r_b = r_min
            r_t = a_t * b_t * math.sin(alpha) / Lt_t
            if r_t < r_min:
                r_t = r_min
            couple = ms[0, 0] * r_b - ms[1, 0] * r_t
            # le verrou Vortex conditionnel (r_eff = r_min, comme le backend REF)
            couple, v_ang = _friction_vortex(
                couple, v_ang, r_min, mech[39], mech[40], mech[41],
                mech[42], mech[43], inertie, dt)
            a_ang = couple / inertie
            v_ang += dt * a_ang
            alpha += dt * v_ang
            dL_f = 0.0
            dL_e = 0.0
            borne = 0
            if alpha > lim:
                alpha = lim
                v_ang = 0.0
                a_ang = 0.0
                borne = 1
            elif alpha < 0.0:
                alpha = 0.0
                v_ang = 0.0
                a_ang = 0.0
                borne = 1
            if borne == 0:
                # vitesses de longueur des trajets (m/s) -> Hill/spindles
                dL_f = (-a_b * b_b * math.sin(alpha) / Lt_b) * v_ang
                dL_e = (+a_t * b_t * math.sin(alpha) / Lt_t) * v_ang
            mech[10] = (dL_f - mech[23]) / dt
            mech[11] = (dL_e - mech[24]) / dt
            mech[8] = dL_f
            mech[9] = dL_e
            mech[4] = alpha
            mech[5] = v_ang
            mech[6] = alpha
            mech[7] = a_ang
            mech[12] = LFlx0 - (mech[25] - Lt_b)
            mech[13] = LExt0 + (Lt_t - mech[26])
            mech[21] = alpha
            mech[22] = v_ang
            mech[23] = dL_f
            mech[24] = dL_e
        elif mech[15] > 1.5:
            # Geometrie 3D exacte AnimatLab (17 nov): insertions/origines
            # hors axe, vecteurs relatifs au coude (m), rotation de
            # l'avant-bras autour de l'axe X. Levier = distance axe-tendon,
            # NON NUL bras etendu. Lt_b decroit, Lt_t croit avec alpha.
            abx = mech[27]; aby = mech[28]; abz = mech[29]
            bbx = mech[30]; bby = mech[31]; bbz = mech[32]
            atx = mech[33]; aty = mech[34]; atz = mech[35]
            btx = mech[36]; bty = mech[37]; btz = mech[38]
            alpha = mech[21]; v_ang = mech[22]
            c = math.cos(alpha); s_ = math.sin(alpha)
            iby = c * bby - s_ * bbz; ibz = s_ * bby + c * bbz
            ity = c * bty - s_ * btz; itz = s_ * bty + c * btz
            dxb = abx - bbx; dyb = aby - iby; dzb = abz - ibz
            Lt_b = math.sqrt(dxb * dxb + dyb * dyb + dzb * dzb)
            # levier = |I_y*u_z - I_z*u_y| avec u=(a-I)/Lt (cf _levier)
            r_b = abs(iby * dzb / Lt_b - ibz * dyb / Lt_b)
            dxt = atx - btx; dyt = aty - ity; dzt = atz - itz
            Lt_t = math.sqrt(dxt * dxt + dyt * dyt + dzt * dzt)
            r_t = abs(ity * dzt / Lt_t - itz * dyt / Lt_t)
            couple = ms[0, 0] * r_b - ms[1, 0] * r_t
            # le verrou Vortex conditionnel (r_eff = max(r_b, 5 mm), comme le REF)
            couple, v_ang = _friction_vortex(
                couple, v_ang, max(r_b, 0.005), mech[39], mech[40], mech[41],
                mech[42], mech[43], inertie, dt)
            a_ang = couple / inertie
            v_ang += dt * a_ang
            alpha += dt * v_ang
            dL_f = 0.0
            dL_e = 0.0
            borne = 0
            if alpha > lim:
                alpha = lim
                v_ang = 0.0
                a_ang = 0.0
                borne = 1
            elif alpha < 0.0:
                alpha = 0.0
                v_ang = 0.0
                a_ang = 0.0
                borne = 1
            if borne == 0:
                # dLt/dalpha par difference centrale (h=1e-6 rad, comme
                # BiomechGeom3D._dlt)
                h = 1e-6
                c1 = math.cos(alpha + h); s1 = math.sin(alpha + h)
                c2 = math.cos(alpha - h); s2 = math.sin(alpha - h)
                iy1 = c1 * bby - s1 * bbz; iz1 = s1 * bby + c1 * bbz
                dyb1 = aby - iy1; dzb1 = abz - iz1
                Lt_b1 = math.sqrt(dxb * dxb + dyb1 * dyb1 + dzb1 * dzb1)
                iy2 = c2 * bby - s2 * bbz; iz2 = s2 * bby + c2 * bbz
                dyb2 = aby - iy2; dzb2 = abz - iz2
                Lt_b2 = math.sqrt(dxb * dxb + dyb2 * dyb2 + dzb2 * dzb2)
                dL_f = (Lt_b1 - Lt_b2) / (2.0 * h) * v_ang
                ity1 = c1 * bty - s1 * btz; itz1 = s1 * bty + c1 * btz
                dyt1 = aty - ity1; dzt1 = atz - itz1
                Lt_t1 = math.sqrt(dxt * dxt + dyt1 * dyt1 + dzt1 * dzt1)
                ity2 = c2 * bty - s2 * btz; itz2 = s2 * bty + c2 * btz
                dyt2 = aty - ity2; dzt2 = atz - itz2
                Lt_t2 = math.sqrt(dxt * dxt + dyt2 * dyt2 + dzt2 * dzt2)
                dL_e = (Lt_t1 - Lt_t2) / (2.0 * h) * v_ang
            mech[10] = (dL_f - mech[23]) / dt
            mech[11] = (dL_e - mech[24]) / dt
            mech[8] = dL_f
            mech[9] = dL_e
            mech[4] = alpha
            mech[5] = v_ang
            mech[6] = alpha
            mech[7] = a_ang
            mech[12] = LFlx0 - (mech[25] - Lt_b)
            mech[13] = LExt0 + (Lt_t - mech[26])
            mech[21] = alpha
            mech[22] = v_ang
            mech[23] = dL_f
            mech[24] = dL_e
        else:
            # viscosité musculaire (AnimatLab B=1 N.s/m par muscle, Daniel 7 nov):
            # chaque dashpot s'oppose au changement de longueur -> -2*B*v*r_poulie
            # NB (30 nov) : le trapèze implicite sur la viscosité a été TESTÉ et
            # ABANDONNÉ (instable, cf. le commentaire du bloc muscles).
            couple = (ms[0, 0] * r_poulie - ms[1, 0] * r_poulie
                      - 2.0 * mech[14] * mech[5] * r_poulie)
            # le verrou Vortex conditionnel (les slots 39-43)
            couple, mech[5] = _friction_vortex(
                couple, mech[5], r_poulie, mech[39], mech[40], mech[41],
                mech[42], mech[43], inertie, dt)
            a = r_poulie * couple / inertie
            mech[7] = a
            mech[10] = -a
            mech[11] = a
            mech[5] += dt * a
            mech[8] = -mech[5]
            mech[9] = mech[5]
            mech[4] += dt * mech[5]
            mech[12] = LFlx0 - mech[4]
            mech[13] = LExt0 + mech[4]
            alpha = mech[4] / r_poulie
            if alpha > lim:
                alpha = lim
                mech[5] = 0.0
                mech[7] = 0.0
            elif alpha < 0.0:
                alpha = 0.0
                mech[5] = 0.0
                mech[7] = 0.0
            mech[6] = alpha
        # collecte
        if step % collect_every == 0:
            ci = step // collect_every
            out_time[ci] = t
            out_angle[ci] = alpha          # radians (comme le backend)
            for ni in range(n_n):
                out_vm[ni, ci] = vm[ni]
            for k in range(2):
                out_ia[k, ci] = 147.4 * sp_ia[k] - 65.0   # Vm spindle (conversion Daniel 9 nov: [0,0.373 pps] -> [-65,-10])
                out_ib[k, ci] = gs[k, 2]
                out_T[k, ci] = ms[k, 0]
    return out_time, out_angle, out_vm, out_ia, out_ib, out_T


def run_jit(st, collect_every=10):
    """Exécute la simulation JIT. Retourne un traj compatible gep_metrics."""
    out = _kernel(st["vm"], st["v_rest"], st["tau_n"], st["rm_n"],
                  st["is_aff"], st["i_set"], st["i_go"], st["inputs"],
                  st["n_in"], st["s_Veq"], st["s_gmax"], st["s_thr"],
                  st["s_sat"], st["s_pre"], st["s_post"], st["s_g"],
                  st["s_Isyn"], st["fib_params"], st["fib_state"],
                  st["sp_L0"], st["sp_S"], st["sp_ia"], st["m_params"],
                  st["m_state"], st["mus_pre"], st["g_params"], st["g_state"],
                  st["mech_s"], st["gamma_freq_sat"], st["gamma_I50"],
                  st["gamma_n"], st["gamma_idx"], st["fib_of_gamma"],
                  st["ia_aff_idx"], st["ib_aff_idx"], st["n_steps"],
                  st["dt"], st["t_go"], st["t_go_end_n"], collect_every,
                  st["tau_aff_ib"], st["tau_aff_ia"])
    time_arr, angle, vm_all, ia, ib, T = out
    # le kernel alloue n_steps//collect_every + 1 points mais le DERNIER n'est
    # jamais rempli quand n_steps est divisible par collect_every (reste à 0,
    # ce qui dessinait un segment parasite de t=10s vers t=0s) -> on tronque
    # au nombre de points réellement écrits: (n_steps-1)//collect_every + 1
    n_valid = (st["n_steps"] - 1) // collect_every + 1
    time_arr = time_arr[:n_valid]
    angle = angle[:n_valid]
    vm_all = vm_all[:, :n_valid]
    ia = ia[:, :n_valid]
    ib = ib[:, :n_valid]
    T = T[:, :n_valid]
    n_names = st["n_names"]
    traj = {
        "time": time_arr,
        "angle": angle,                       # radians (comme le backend)
        "angle_deg": np.degrees(angle),
        "vm_all": {n: vm_all[i] for i, n in enumerate(n_names)},
        "mn": {"FlxAlpha": vm_all[n_names.index("FlxAlpha")],
               "ExtAlpha": vm_all[n_names.index("ExtAlpha")]},
        "ia": {"FlxSpindle": ia[0], "ExtSpindle": ia[1]},
        "ib": {"Flx": ib[0], "Ext": ib[1]},
        "muscles": {"FlxMuscle": T[0], "ExtMuscle": T[1]},
    }
    return traj
