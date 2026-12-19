#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rampes_gamma.py — Création et affichage des courbes d'activité Ia et Ib
pendant des RAMPES D'ÉTIREMENT imposées au bras (demande Daniel, 29 oct).

PRINCIPE: un SERVO-ANGLE impose au bras un profil d'angle (rampe trapézoïdale:
montée à vitesse choisie, plateau, descente) en ajoutant un couple externe
correcteur à chaque pas de la mécanique. Les muscles sont PASSIFS (aucune
activation, MN alpha silencieux) et seuls les GAMMA (stat/dyn) varient:
on mesure ainsi l'effet PUR des gammas sur la sensibilité des fuseaux
(Ia) et sur l'activité Ib (GTO).

Conditions testées (par défaut):
  1. GammaStat et GammaDyn au niveau de la graine (référence)
  2. GammaStat x2 (charge statique accrue -> sensibilité position accrue)
  3. GammaStat = 0 (pas de charge statique)
  4. GammaDyn x2 (sensibilité dynamique accrue -> réponse aux rampes amplifiée)
  5. GammaDyn = 0 (pas de sensibilité dynamique)

Chaque condition produit un graphe 6 panneaux:
  angle imposé, Ia afférent, Ib (GTO), Vm afférents Ia/Ib, activation f_gamma
  des fibres, Vm des MN gamma.

Usage :
  python rampes_gamma.py [--vitesse 30] [--amplitude 40] [--workers 4]
        [--conditions all|ref|statx2|stat0|dynx2|dyn0] [--out DIR]
"""
import sys, os, json, copy, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import gep_backend as gpb

# défauts (13 nov): le modèle COURANT Tfix — chemin absolu construit depuis
# ce fichier pour que le script marche depuis n'importe quel cwd
_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
SIMS = os.path.join(_SCRIPTS, "..", "Simulations")
MODEL = os.path.join(SIMS, "mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_Tfix",
                     "json", "V0.json")
DT = 1e-5


def trouver_seed(model_path, seed_arg=None):
    """Graine par défaut: --seed si fourni (dict {param: val}, {"seeds": [...]}
    ou résultat CMA/rGEP); sinon le premier x0*.json du GEP du modèle."""
    if seed_arg:
        d = json.load(open(seed_arg))
        if isinstance(d, list):
            return dict(d[0])
        if "seeds" in d:
            return dict(d["seeds"][0])
        if "best" in d and "params" in d["best"]:
            return dict(d["best"]["params"])
        return dict(d)
    model_dir = os.path.dirname(os.path.dirname(os.path.abspath(model_path)))
    gep = os.path.join(model_dir, "GEP")
    candidats = sorted(
        os.path.join(racine, f) for racine, _, fs in os.walk(gep)
        for f in fs if f.startswith("x0") and f.endswith(".json"))
    if not candidats:
        raise SystemExit(f"Aucune graine x0*.json trouvée dans {gep} — "
                         f"passe --seed json_graine.json")
    print(f"graine par défaut: {candidats[0]}")
    return json.load(open(candidats[0]))


# ----------------------------------------------------------------------------
#  Servo-angle: profil de rampe + couple correcteur
# ----------------------------------------------------------------------------

def profil_angle(t, t_start, amplitude, vitesse):
    """Rampe trapézoïdale: 0 avant t_start, montée linéaire à `vitesse` °/s
    jusqu'à amplitude, plateau ensuite. Retourne l'angle cible (°)."""
    if t < t_start:
        return 0.0
    a = (t - t_start) * vitesse
    return min(a, amplitude)


def sim_servo(params, model, amplitude, vitesse, t_start=5.0, t_total=10.0,
              k_servo=50.0, k_d=1.0, k_i=100.0, couper=()):
    """Simulation avec servo-angle (PID): couple externe =
    k_servo*erreur_angle + k_d*(v_cible - v_angulaire) + k_i*∫erreur·dt.
    - k_d en N·m·s/rad; amortissement critique ≈ 3.6 (k_d=1.0 -> ζ≈0.28)
    - k_i en N·m/(rad·s): annule l'erreur statique du P (sans lui, le servo
      pousse en permanence ~0.17 N·m contre une erreur de 0.2°, ce qui entretient
      une tension passive ~17 N -> Ib parasite). Anti-windup: couple intégral
      borné à ±10 N·m.
    - couper: tuple d'afférents à silencier ('Ia' et/ou 'Ib') — leur Vm est
      forcé à -70 mV (sous tous les seuils) pour attribuer la tension parasite
      à l'un ou l'autre chemin afférent."""
    b = gpb.PyBackend(model)
    b.set_params(params)
    model_dic = b._build_model()
    neurons = model_dic['neuron']
    afferents = model_dic.get('afferent', {})
    synapses = model_dic['synapse']
    spindles = model_dic['spindle']
    intra_all = model_dic['intrafusal']
    muscles = model_dic['muscle']
    mech = model_dic['mech']
    gto = model_dic['gto']
    dic = b.dic_model
    dt = dic['globals_parameters']['dt']
    total_time = dic['globals_parameters']['total_time']
    n_steps = int(total_time / dt)
    t_go = dic['globals_parameters'].get('I_go_t', 5.0)
    dc = dic.get('descending_commands', dic.get('stimulations', {}))

    # MN gamma (fréquences par fibre)
    gamma_mns = {n: neurons[n] for n in neurons if 'Gamma' in n}
    gamma_freqs = {}

    out = {
        "time": np.zeros(n_steps), "angle": np.zeros(n_steps),
        "angle_cible": np.zeros(n_steps),
        "couple_ext": np.zeros(n_steps),
        "v_lin": np.zeros(n_steps),
        "A": {m: np.zeros(n_steps) for m in muscles},
        "ia": {s: np.zeros(n_steps) for s in spindles},
        "ib": {"Flx": np.zeros(n_steps), "Ext": np.zeros(n_steps)},
        "muscles": {m: np.zeros(n_steps) for m in muscles},
        "vm_all": {n: np.zeros(n_steps) for n in
                   list(neurons) + list(afferents)},
    }

    v_cible_prec = 0.0
    integrale = 0.0
    for i in range(n_steps):
        t = i * dt
        # 0a) afférents: Vm posé depuis les organes
        for key in ('Flx', 'Ext'):
            n_ia = afferents.get(key + 'Ia')
            if n_ia is not None:
                # conversion frequence->Vm (Daniel 9 nov): pente 147.4 mV/pps
                # plancher -65 (Daniel 11 nov): frequence negative (artifact
                # spindle au repos) ne doit pas descendre sous le repos
                _cible_ia = max(-65.0,
                                147.4 * spindles[key + 'Spindle'].Ia - 65.0)
                _tau_ia = dic["globals_parameters"].get("tau_aff_ia", 0.0)
                if _tau_ia > 0.0:
                    # membrane du neurone Ia: filtre du 1er ordre (comme Ib)
                    n_ia.Vm += dt * (_cible_ia - n_ia.Vm) / _tau_ia
                else:
                    n_ia.Vm = _cible_ia
            n_ib = afferents.get(key + 'Ib')
            if n_ib is not None:
                            # base -65 (Daniel 11 nov, aligne sur V_rest -65)
                            _cible_ib = max(-65.0, min(-65.0 + gto[key].Ib / 5.0, 30.0))
            _tau_aff = dic["globals_parameters"].get("tau_aff_ib", 0.0)
            if _tau_aff > 0.0:
                n_ib.Vm += dt * (_cible_ib - n_ib.Vm) / _tau_aff
            else:
                n_ib.Vm = _cible_ib
        # coupure expérimentale d'afférents (attribution de la tension parasite)
        if couper:
            for aff_name, aff_obj in afferents.items():
                if ('Ia' in couper and aff_name.endswith('Ia')) or \
                   ('Ib' in couper and aff_name.endswith('Ib')):
                    aff_obj.Vm = -70.0
        # 0b) Golgi (neurones vestiges éventuels — absents du modèle nettoyé)
        for g_name in [n for n in neurons if "Golgi" in n]:
            key = g_name[:3]
            # base -65 (Daniel 11 nov, aligne sur V_rest -65)
            neurons[g_name].Vm = max(-65.0, min(
                -65.0 + gto[key].Ib / 5.0, 30.0))
        # 0c) MN gamma -> fréquences (condition PASSIVE: I_go forcé à 0,
        #     pas de commande descendante GO pendant les rampes)
        for mn_name, mn in gamma_mns.items():
            pre = mn_name[:3]
            kind = "GammaDyn" if "Dyn" in mn_name else "GammaStat"
            stim_g = dc["neuron"][mn_name]
            I_set_g = stim_g["I_set"]
            mn.update(0.0, I_set_g, 0.0, dt)
            I_tot = max(0.0, I_set_g)
            n_exp = 2.0
            freq = (b._gamma_freq_sat * I_tot ** n_exp /
                    (I_tot ** n_exp + b._gamma_I50 ** n_exp))
            gamma_freqs[pre + kind] = freq
        # 1) fuseaux
        for sp_name, sp in spindles.items():
            key = sp_name[:3]
            intra = intra_all[sp_name]
            intra["Bag1"].gamma_freq = gamma_freqs[key + "GammaDyn"]
            intra["Bag2"].gamma_freq = gamma_freqs[key + "GammaStat"]
            intra["Chain"].gamma_freq = gamma_freqs[key + "GammaStat"]
            sp.update(L=mech.L[key], dt=dt, dL=mech.dL[key],
                      d2L=mech.d2L[key])
        # 2) neurones (sans les afférents) — condition PASSIVE: tous les
        #    neurones du réseau (alpha, PN, Int, Renshaw) ont I_set=0 et
        #    I_go=0: seuls les GAMMA restent actifs (c'est l'objet du test)
        for neuron_name, neur in neurons.items():
            if neuron_name in afferents:
                continue
            I_inj = sum(synapses[s].Isyn
                        for s in dic["neuron"][neuron_name]["input_synapse"]
                        if s in synapses)
            neur.update(I_inj, 0.0, 0.0, dt)
        # 3) synapses
        for syn_name, syn in synapses.items():
            info = dic["synapse"][syn_name]
            pre_name = info["neuron_pre"]
            pre = (neurons.get(pre_name) or afferents.get(pre_name)
                   or spindles.get(pre_name))
            if pre is not None:
                syn.update_g(pre.Vm)
            post = (neurons.get(info["neuron_post"])
                    or afferents.get(info["neuron_post"]))
            syn.update_Isyn(syn.g, post.Vm)
        # 4) muscles (passifs: Vm du PotMuscle reste sous le seuil car aucun
        #    MN actif — mais on garde la dynamique normale)
        for muscle_name, mus in muscles.items():
            key = muscle_name[:3]
            mus.update(V=neurons[dic["muscle"][muscle_name]
                                 ["neuron_pre"]].Vm,
                       dt=dt, L=mech.L[key], dL=mech.dL[key])
        # 5) GTO
        for key, g in gto.items():
            g.update(muscles[key + "Muscle"].T)

        # 6) MÉCANIQUE AVEC SERVO-ANGLE
        angle_cible = profil_angle(t, t_start, amplitude, vitesse)
        alpha_deg = mech.alpha * 180.0 / np.pi
        # vitesse cible (pour l'amortissement)
        if t > t_start:
            v_cible = min((t - t_start) * vitesse * 0 + vitesse,
                          amplitude / max(t - t_start, 1e-6)) \
                if (t - t_start) * vitesse < amplitude else 0.0
        else:
            v_cible = 0.0
        erreur = np.radians(angle_cible - alpha_deg)
        # PID: proportionnel + dérivé sur l'erreur de vitesse ANGULAIRE
        # (v_cible en °/s -> rad/s; mech.v linéaire m/s -> /r_poulie)
        # + intégral avec anti-windup (annule l'erreur statique du P)
        v_cible_rad = np.radians(v_cible)
        v_act_rad = mech.v / mech.r_poulie
        integrale += erreur * mech.dt
        couple_int = k_i * integrale
        couple_int = max(-10.0, min(10.0, couple_int))
        couple_servo = (k_servo * erreur + k_d * (v_cible_rad - v_act_rad)
                        + couple_int)
        mech.couple = (
            muscles["FlxMuscle"].T * mech.r_poulie
            - muscles["ExtMuscle"].T * mech.r_poulie
            + couple_servo
        )
        mech.a = mech.couple / mech.inertie
        mech.v += mech.dt * mech.a
        mech.dL["Flx"] = -mech.v
        mech.dL["Ext"] = +mech.v
        mech.displacement += mech.dt * mech.v
        mech.L["Flx"] = mech.LFlxMuscle_init - mech.displacement
        mech.L["Ext"] = mech.LExtMuscle_init + mech.displacement
        mech.alpha = mech.displacement / mech.r_poulie
        if mech.alpha > np.radians(130):
            mech.alpha = np.radians(130); mech.v = 0; mech.a = 0
        if mech.alpha < 0:
            mech.alpha = 0; mech.v = 0; mech.a = 0
        v_cible_prec = mech.v

        # collecte
        out["time"][i] = t
        out["angle"][i] = mech.alpha * 180.0 / np.pi
        out["angle_cible"][i] = angle_cible
        out["couple_ext"][i] = couple_servo
        out["v_lin"][i] = mech.v            # vitesse linéaire (m/s), diagnostic
        for m_name in muscles:
            out.setdefault("A", {})[m_name] = out["A"].get(
                m_name, np.zeros(n_steps))
            out["A"][m_name][i] = muscles[m_name].A  # tension active (diagnostic)
        for s in spindles:
            out["ia"][s][i] = spindles[s].Ia
        for key in ('Flx', 'Ext'):
            out["ib"][key][i] = gto[key].Ib
        for m in muscles:
            out["muscles"][m][i] = muscles[m].T
        for n_name in out["vm_all"]:
            src = (neurons.get(n_name) or afferents.get(n_name))
            if src is not None:
                out["vm_all"][n_name][i] = src.Vm

    return out


# ----------------------------------------------------------------------------
#  Graphe
# ----------------------------------------------------------------------------

def trace(traj, label, t_start=5.0, out_png=None):
    t = traj['time']
    fig, axes = plt.subplots(5, 1, figsize=(13, 14), sharex=True)
    ax = axes[0]
    ax.plot(t, traj['angle_cible'], 'g--', lw=1, label='angle cible (servo)')
    ax.plot(t, traj['angle'], 'k-', lw=1, label='angle réel')
    ax.set_ylabel('angle (°)')
    ax.legend(fontsize=8); ax.grid(alpha=.3)

    ax = axes[1]
    ax.plot(t, traj['ia']['FlxSpindle'], 'r-', lw=.8, label='Ia FlxSpindle')
    ax.plot(t, traj['ia']['ExtSpindle'], 'b-', lw=.8, label='Ia ExtSpindle')
    ax.set_ylabel('Ia spindle (pps)')
    ax.legend(fontsize=8); ax.grid(alpha=.3)

    ax = axes[2]
    ax.plot(t, traj['ib']['Flx'], 'r-', lw=.8, label='Ib GTO Flx')
    ax.plot(t, traj['ib']['Ext'], 'b-', lw=.8, label='Ib GTO Ext')
    ax.set_ylabel('Ib GTO (pps)')
    ax.legend(fontsize=8); ax.grid(alpha=.3)

    ax = axes[3]
    va = traj['vm_all']
    ax.plot(t, va['FlxIa'], 'r-', lw=.8, label='afférent FlxIa')
    ax.plot(t, va['ExtIa'], 'b-', lw=.8, label='afférent ExtIa')
    ax.plot(t, va['FlxIb'], 'm-', lw=.8, label='afférent FlxIb')
    ax.plot(t, va['ExtIb'], 'c-', lw=.8, label='afférent ExtIb')
    ax.set_ylabel('Vm afférents (mV)')
    ax.legend(fontsize=8, ncol=2); ax.grid(alpha=.3)

    ax = axes[4]
    ax.plot(t, traj['muscles']['FlxMuscle'], 'r-', lw=.8, label='T fléchisseur')
    ax.plot(t, traj['muscles']['ExtMuscle'], 'b-', lw=.8, label='T extenseur')
    ax.set_ylabel('tensions (N)')
    ax.set_xlabel('temps (s)')
    ax.legend(fontsize=8); ax.grid(alpha=.3)

    for ax in axes:
        ax.axvspan(0, t_start, alpha=.07, color='gray')
    fig.suptitle(label, fontsize=12)
    fig.tight_layout()
    if out_png:
        fig.savefig(out_png, dpi=110)
        plt.close(fig)
        print("  graphe:", out_png)


# ----------------------------------------------------------------------------
#  Main
# ----------------------------------------------------------------------------

CONDITIONS = {
    "ref":       lambda p: p,
    "statx2":    lambda p: {**p, "FlxGammaStat.I_set": p["FlxGammaStat.I_set"] * 2},
    "stat0":     lambda p: {**p, "FlxGammaStat.I_set": 0.0},
    "dynx2":     lambda p: {**p, "FlxGammaDyn.I_set": p["FlxGammaDyn.I_set"] * 2},
    "dyn0":      lambda p: {**p, "FlxGammaDyn.I_set": 0.0},
    # côté Ext (Daniel 13 nov: diagnostic PBExtIa)
    "extstatx2": lambda p: {**p, "ExtGammaStat.I_set": p["ExtGammaStat.I_set"] * 2},
    "extstat0":  lambda p: {**p, "ExtGammaStat.I_set": 0.0},
    "extdynx2":  lambda p: {**p, "ExtGammaDyn.I_set": p["ExtGammaDyn.I_set"] * 2},
    "extdyn0":   lambda p: {**p, "ExtGammaDyn.I_set": 0.0},
    # les deux côtés
    "allx2":     lambda p: {**p, "FlxGammaStat.I_set": p["FlxGammaStat.I_set"] * 2,
                            "ExtGammaStat.I_set": p["ExtGammaStat.I_set"] * 2,
                            "FlxGammaDyn.I_set": p["FlxGammaDyn.I_set"] * 2,
                            "ExtGammaDyn.I_set": p["ExtGammaDyn.I_set"] * 2},
    "all0":      lambda p: {**p, "FlxGammaStat.I_set": 0.0, "ExtGammaStat.I_set": 0.0,
                            "FlxGammaDyn.I_set": 0.0, "ExtGammaDyn.I_set": 0.0},
}


def appliquer_overrides(p, args):
    """Réglages gamma explicites (--flx/ext-gamma-stat/dyn): écrasent la
    graine AVANT la transformation de la condition. None = garder la graine."""
    for val, cle in ((args.flx_gamma_stat, "FlxGammaStat.I_set"),
                     (args.flx_gamma_dyn, "FlxGammaDyn.I_set"),
                     (args.ext_gamma_stat, "ExtGammaStat.I_set"),
                     (args.ext_gamma_dyn, "ExtGammaDyn.I_set")):
        if val is not None:
            p[cle] = val
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vitesse", type=float, default=30.0,
                    help="vitesse de la rampe (°/s), défaut 30")
    ap.add_argument("--amplitude", type=float, default=40.0,
                    help="amplitude de la rampe (°), défaut 40")
    ap.add_argument("--t-start", type=float, default=1.0,
                    help="début de la rampe (s), défaut 1")
    ap.add_argument("--conditions", default="ref",
                    help="conditions à tester, séparées par virgules: "
                         "ref,statx2,stat0,dynx2,dyn0,extstatx2,extstat0,"
                         "extdynx2,extdyn0,allx2,all0")
    ap.add_argument("--outdir", default=None,
                    help="défaut: <model_dir>/GEP/rampes/")
    ap.add_argument("--model", default=MODEL,
                    help="json du modèle (défaut: Geom10mm_Aff-63_Tfix)")
    ap.add_argument("--seed", default=None,
                    help="json de graine: {param: val} | {\"seeds\": [...]} | "
                         "résultat CMA/rGEP; défaut: le premier x0*.json "
                         "du GEP du modèle")
    # réglages gamma explicites (défaut None = la valeur de la graine)
    ap.add_argument("--flx-gamma-stat", type=float, default=None)
    ap.add_argument("--flx-gamma-dyn", type=float, default=None)
    ap.add_argument("--ext-gamma-stat", type=float, default=None)
    ap.add_argument("--ext-gamma-dyn", type=float, default=None)
    args = ap.parse_args()

    p0 = trouver_seed(args.model, args.seed)
    p0 = appliquer_overrides(p0, args)
    if args.outdir is None:
        model_dir = os.path.dirname(os.path.dirname(os.path.abspath(args.model)))
        args.outdir = os.path.join(model_dir, "GEP", "rampes")
    os.makedirs(args.outdir, exist_ok=True)
    conds = [c.strip() for c in args.conditions.split(',')]

    for cname in conds:
        if cname not in CONDITIONS:
            print(f"condition inconnue: {cname}")
            continue
        p = CONDITIONS[cname](copy.deepcopy(p0))
        label = (f"Rampe {args.amplitude:.0f}° à {args.vitesse:.0f}°/s "
                 f"(début t={args.t_start}s) — {cname}")
        print(f"\n=== {label} ===", flush=True)
        traj = sim_servo(p, args.model, args.amplitude, args.vitesse,
                         t_start=args.t_start)
        out_png = os.path.join(args.outdir, f"rampes_{cname}.png")
        trace(traj, label, t_start=args.t_start, out_png=out_png)
        # résumé numérique
        t = traj['time']
        m_flex = (t >= args.t_start + 0.1) & \
                 (t <= args.t_start + args.amplitude / args.vitesse + 0.5)
        ia = traj['ia']['FlxSpindle']
        print(f"  Ia Flx pendant rampe: min={ia[m_flex].min():.3f} "
              f"max={ia[m_flex].max():.3f} pps", flush=True)
        ia_ext = traj['ia']['ExtSpindle']
        vm_ext = traj['vm_all']['ExtIa']
        ib_ext = traj['ib']['Ext']
        t_after = t >= args.t_start + args.amplitude / args.vitesse + 0.3
        print(f"  Ia Ext pendant rampe: min={ia_ext[m_flex].min():.3f} "
              f"max={ia_ext[m_flex].max():.3f} pps | fin (plateau): "
              f"{ia_ext[t_after].mean():.3f} pps | Vm ExtIa: "
              f"min={vm_ext[m_flex].min():.1f} max={vm_ext[m_flex].max():.1f} "
              f"fin={vm_ext[t_after].mean():.1f} mV | Ib Ext max pendant rampe: "
              f"{ib_ext[m_flex].max():.3f} pps", flush=True)


if __name__ == "__main__":
    main()
