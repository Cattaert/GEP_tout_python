#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEP Python Backend — adaptateur entre le moteur GEP et la classe Model tout-Python.

Rôle (cf. NOTICE_Hermes_prise_en_main.md §4-6) :
    Remplace le couple AnimatLab (normToRealVal → .asim → AnimatSimulator.exe → chart)
    par :  set_params(json_model) → Model.run_model() → trajectoire standard.

Interface exposée (contrat avec le futur moteur GEP) :
    PyBackend(json_path_or_dict)
        .set_params({name: real_value})   # mêmes noms que le GEP: "<elem>.<prop>"
        .run() -> trajectory dict:
            {
              "time": [...],           # s
              "angle": [...],          # rad   (articulation, équivalent Elbow)
              "angle_deg": [...],      # deg
              "muscles": {"Flx": [...], "Ext": [...]},      # tensions N
              "mn": {"FlxAlpha": [...], "ExtAlpha": [...]},  # Vm
              "pn": {"FlxPn": [...], "ExtPn": [...]},
              "ia": {"FlxIa": [...], "ExtIa": [...]},
              "L":  {"Flx": [...], "Ext": [...]},           # longueurs musculaires m
            }
        .get_param_names() -> liste des paramètres pilotables (colonnes csv)

Le mapping nom_GEP -> chemin JSON est défini par PARAM_MAP (cf. build_mapping()).
Les stimulations SET/GO (I_set / I_go) et les commandes gamma (gamma_freq, F_gamma)
des fibres intrafusales sont pilotables comme paramètres.
"""

import copy
import json
import sys
import os

import numpy as np

# Permet l'import du paquet components depuis le dépôt
SLR_COMPONENTS = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "MyProj", "slr_components")
if os.path.isdir(SLR_COMPONENTS):
    sys.path.insert(0, SLR_COMPONENTS)

from components import (  # noqa: E402
    NonSpikingNeuron, NonSpikingSynapse, HillMuscle,
    MileusnicSpindle, MileusnicIntrafusal, BiomechModel, BiomechGeom,
    BiomechGeom3D,
    GolgiTendonOrgan,
)


# ---------------------------------------------------------------------------
#  Mapping entre les noms de paramètres du GEP et les chemins dans le JSON
# ---------------------------------------------------------------------------
# Format d'un chemin: liste de clés, la dernière étant la clé de valeur.
# Ex: ["descending_commands", "neuron", "FlxPn", "I_go"]  -> dic.get("descending_commands", dic.get("stimulations", {}))["neuron"]["FlxPn"]["I_go"]

# Alias de compatibilité : les graines antérieures à la migration afférente
# nommaient "FlxIb/ExtIb" les INTERNEURONES Ib (devenus FlxIbInt/ExtIbInt).
NAME_ALIASES = {
    # ancien nom interneurone -> nouveau
    "FlxIb.I_set": "FlxIbInt.I_set",
    "ExtIb.I_set": "ExtIbInt.I_set",
    "FlxIb_St2.CurrentOn": "FlxIbInt_St2.CurrentOn",
    "ExtIb_St2.CurrentOn": "ExtIbInt_St2.CurrentOn",
    # synapses transférées vers les afférents
    "FlxGolgi_FlxIb.g_max": "FlxIb_FlxIbInt.g_max",
    "ExtGolgi_ExtIb.g_max": "ExtIb_ExtIbInt.g_max",
    "FlxGolgi_FlxPn.g_max": "FlxIb_FlxPn.g_max",
    "ExtGolgi_ExtPn.g_max": "ExtIb_ExtPn.g_max",
    "FlxSpindle_FlxAlpha.g_max": "FlxIa_FlxAlpha.g_max",
    "ExtSpindle_ExtAlpha.g_max": "ExtIa_ExtAlpha.g_max",
    "FlxSpindle_FlxPn.g_max": "FlxIa_FlxPn.g_max",
    "ExtSpindle_ExtPn.g_max": "ExtIa_ExtPn.g_max",
    "FlxSpindle_FlxIaInt.g_max": "FlxIa_FlxIaInt.g_max",
    "ExtSpindle_ExtIaInt.g_max": "ExtIa_ExtIaInt.g_max",
    # synapses interneurones Ib renommées
    "FlxIb_FlxAlpha.g_max": "FlxIbInt_FlxAlpha.g_max",
    "ExtIb_ExtAlpha.g_max": "ExtIbInt_ExtAlpha.g_max",
    "FlxIb_ExtAlpha.g_max": "FlxIbInt_ExtAlpha.g_max",
    "ExtIb_FlxAlpha.g_max": "ExtIbInt_FlxAlpha.g_max",
    "FlxIb_ExtIb.g_max": "FlxIbInt_ExtIbInt.g_max",
    "ExtIb_FlxIb.g_max": "ExtIbInt_FlxIbInt.g_max",
}


def build_mapping(dic):
    """Construit automatiquement la liste des paramètres pilotables du modèle.

    Règles de nommage GEP-like (compatibles avec la convention AnimatLab) :
        stimulations.neuron.<Neuron>.I_set   -> <Neuron>.I_set        (courant SET)
        stimulations.neuron.<Neuron>.I_go    -> <Neuron>_St2.CurrentOn (courant GO)
        stimulations.synapse.<Syn>.g_max     -> <Syn>.SynAmp
        spindle.<X>.*.gamma_freq             -> <X>.<Fibre>.gamma_freq
        synapse.<Syn>.params.g_max etc.      -> <Syn>.<param>
        neuron.<Neuron>.params.<param>       -> <Neuron>.<param>
        muscle.<M>.params.<param>            -> <M>.<param>
    """
    mapping = {}
    # SET/GO neurones
    for neuron_name in dic.get("descending_commands", dic.get("stimulations", {})).get("neuron", {}):
        mapping[f"{neuron_name}.I_set"] = ["descending_commands", "neuron", neuron_name, "I_set"]
        mapping[f"{neuron_name}_St2.CurrentOn"] = ["descending_commands", "neuron", neuron_name, "I_go"]
    # g_max des stimulations de synapses
    for syn_name in dic.get("descending_commands", dic.get("stimulations", {})).get("synapse", {}):
        for key in dic.get("descending_commands", dic.get("stimulations", {}))["synapse"][syn_name]:
            mapping[f"{syn_name}.{key}"] = ["descending_commands", "synapse", syn_name, key]
    # commandes gamma des fibres intrafusales
    for sp_name, fibers in dic.get("spindle", {}).items():
        for fib_name, fib in fibers.items():
            for p in fib.get("params", {}):
                if p in ("gamma_freq", "F_gamma"):
                    mapping[f"{sp_name}.{fib_name}.{p}"] = ["spindle", sp_name, fib_name, "params", p]
    # paramètres de neurones
    for neuron_name, neur in dic.get("neuron", {}).items():
        for p in neur.get("params", {}):
            mapping[f"{neuron_name}.{p}"] = ["neuron", neuron_name, "params", p]
    # paramètres de synapses
    for syn_name, syn in dic.get("synapse", {}).items():
        for p in syn.get("params", {}):
            mapping[f"{syn_name}.{p}"] = ["synapse", syn_name, "params", p]
    # paramètres de muscles
    for muscle_name, mus in dic.get("muscle", {}).items():
        for p in mus.get("params", {}):
            mapping[f"{muscle_name}.{p}"] = ["muscle", muscle_name, "params", p]
    return mapping


class PyBackend:
    """Backend de simulation tout-Python pour le GEP.

    Usage :
        backend = PyBackend("json/V0.json")
        backend.set_params({"FlxPn_St2.CurrentOn": 25.0, ...})
        traj = backend.run()
    """

    def __init__(self, model_source, legacy_names=False):
        if isinstance(model_source, str) and os.path.exists(model_source):
            with open(model_source) as f:
                self.dic_model = json.load(f)
        elif isinstance(model_source, dict):
            self.dic_model = copy.deepcopy(model_source)
        else:
            raise ValueError("model_source doit être un chemin de JSON ou un dict")
        self.mapping = build_mapping(self.dic_model)
        self.legacy_names = legacy_names   # True: pas d'alias (ancien json)
        self._model = None

    # ---------------- paramètres -------------------------------------------

    def get_adjustable_params(self):
        """Retourne la liste des paramètres marqués "adjustable" dans les
        <param>_status de la section descending_commands du json (Daniel:
        « un élément qui indique si ce paramètre doit rester fixe ou s'il peut
        être ajusté par les descending_commands »)."""
        dic = self.dic_model
        dc = dic.get("descending_commands", dic.get("stimulations", {}))
        adj = []
        # neurones : I_set / I_go
        for neuron_name, d in dc.get("neuron", {}).items():
            for key, val in d.items():
                if key.endswith("_status") and val == "adjustable":
                    param = key[:-len("_status")]
                    if param == "I_go":
                        adj.append(f"{neuron_name}_St2.CurrentOn")
                    else:
                        adj.append(f"{neuron_name}.{param}")
        # synapses : g_max / g_set / g_go
        for syn_name, d in dc.get("synapse", {}).items():
            for key, val in d.items():
                if key.endswith("_status") and val == "adjustable":
                    adj.append(f"{syn_name}.{key[:-len('_status')]}")
        # spindles : GammaDyn/GammaStat.I_set = MÊMES paramètres que les MN gamma
        # (FlxGammaDyn.I_set etc.) déjà comptés via descending_commands.neuron —
        # ne pas dupliquer. Les gamma_freq/F_gamma par fibre, s'ils devenaient
        # adjustable, restent spécifiques (Spindle.Fibre.param).
        seen = set(adj)
        for sp_name, fibs in dc.get("spindle", {}).items():
            for fib_name, d in fibs.items():
                for key, val in d.items():
                    if key.endswith("_status") and val == "adjustable":
                        param = key[:-len("_status")]
                        if param in ("I_set", "I_go"):
                            continue  # déjà couvert par les MN gamma du même nom
                        name = f"{sp_name}.{fib_name}.{param}"
                        if name not in seen:
                            seen.add(name)
                            adj.append(name)
        return adj

    def set_param_status(self, name, status):
        """Change le _status d'un paramètre ("adjustable" / "dont_touch")."""
        dic = self.dic_model
        dc = dic.get("descending_commands", dic.get("stimulations", {}))
        # syntaxe: Neuron.param | Syn.g_max | Spindle.Fibre.param
        parts = name.split(".")
        if name.endswith("_St2.CurrentOn"):
            neuron = name[:-len("_St2.CurrentOn")]
            dc["neuron"][neuron]["I_go_status"] = status
        elif len(parts) == 2 and parts[1] in ("I_set",):
            dc["neuron"][parts[0]][f"{parts[1]}_status"] = status
        elif len(parts) == 2:
            dc["synapse"][parts[0]][f"{parts[1]}_status"] = status
        elif len(parts) == 3:
            dc["spindle"][parts[0]][parts[1]][f"{parts[2]}_status"] = status
        else:
            raise ValueError("nom de paramètre inconnu: %s" % name)


    def get_param_names(self):
        return sorted(self.mapping.keys())

    def set_params(self, params: dict):
        """Applique des valeurs réelles aux chemins JSON (écrit in place).
        Les noms des graines antérieures à la migration afférente sont
        traduits via NAME_ALIASES (FlxIb interneurone -> FlxIbInt...)."""
        for name, value in params.items():
            if not self.legacy_names:
                name = NAME_ALIASES.get(name, name) if "IbInt" not in name else name
            path = self.mapping.get(name)
            if path is None:
                raise KeyError(f"Paramètre inconnu: {name}")
            sub = self.dic_model
            for k in path[:-1]:
                sub = sub[k]
            sub[path[-1]] = float(value)

    # ---------------- modèle ------------------------------------------------
    def _build_model(self):
        dic = self.dic_model
        model = {"neuron": {}, "synapse": {}, "spindle": {},
                 "intrafusal": {}, "muscle": {}, "mech": None}
        for name, neur in dic["neuron"].items():
            model["neuron"][name] = NonSpikingNeuron(**neur["params"])
        for name, syn in dic["synapse"].items():
            model["synapse"][name] = NonSpikingSynapse(**syn["params"])
        for name, mus in dic["muscle"].items():
            model["muscle"][name] = HillMuscle(**mus["params"])
        for sp_name, fibers in dic["spindle"].items():
            intra = {}
            for fib_name, fib in fibers.items():
                intra[fib_name] = MileusnicIntrafusal(**fib["params"])
            model["intrafusal"][sp_name] = intra
            model["spindle"][sp_name] = MileusnicSpindle(
                intra["Bag1"], intra["Bag2"], intra["Chain"],
                L0=dic["muscle"][sp_name[:3] + "Muscle"]["params"]["L_rest"],
                S=dic["globals_parameters"][sp_name + "_S"],
            )
        # réflexe Ib autogène : gain de l'inhibition Ib -> MN alpha homonyme
        self._Ib_inhibition_gain = dic["globals_parameters"].get(
            "Ib_inhibition_gain", 0.05)
        # MN gamma (dyn/stat) : conversion courant -> fréquence de décharge par
        # sigmoïde de Hill (même forme que l'équation d'activation fusimotrice
        # de Mileusnic et al. 2006, appliquée en sens inverse) :
        #   freq = freq_sat * I^n / (I^n + I50^n)
        # satue physiologiquement à freq_sat, demi-saturation à I50.
        self._gamma_freq_sat = dic["globals_parameters"].get("gamma_freq_sat", 120.0)
        self._gamma_I50 = dic["globals_parameters"].get("gamma_I50", 15.0)
        self._gamma_n = dic["globals_parameters"].get("gamma_n", 2.0)
        for sp_name in dic["spindle"]:
            pre = sp_name[:3]  # Flx / Ext
            for mn_name in (pre + "GammaDyn", pre + "GammaStat"):
                if mn_name not in model["neuron"]:
                    raise KeyError("MN gamma manquant dans V0.json: %s" % mn_name)
        # neurones AFFÉRENTS sans spikes (convention Daniel): marqués
        # "status": "afferent" dans le json. Leur Vm est posé directement par
        # la boucle depuis l'activité de l'organe -> exclus de la boucle
        # neuronale standard (pas d'update LIF, pas de SET/GO).
        # NB: seulement ceux MARQUÉS (les json pré-migration ont des
        # FlxIb/ExtIb interneurones classiques qu'il ne faut PAS extraire).
        model["afferent"] = {}
        for name, neur in list(model["neuron"].items()):
            if dic["neuron"].get(name, {}).get("status") == "afferent":
                model["afferent"][name] = model["neuron"].pop(name)
        # les afférents n'ont pas de input_synapse et leurs synapses sortantes
        # lisent leur Vm posé par le backend.
        # Mécanique (Daniel 10 nov): "poulie" (défaut, historique — bras
        # mécanique futur) ou "geometrique" (tendon à 2 points, r(alpha))
        if dic["globals_parameters"].get("mecanique", "poulie") == "geometrique":
            model["mech"] = BiomechGeom(
                m=dic["globals_parameters"]["masse_avant_bras"],
                L_avant_bras=dic["globals_parameters"]["L_avant_bras"],
                dt=dic["globals_parameters"]["dt"],
                L_FlxMuscle=dic["muscle"]["FlxMuscle"]["params"]["L"],
                L_ExtMuscle=dic["muscle"]["ExtMuscle"]["params"]["L"],
                a_b=dic["globals_parameters"].get("tendon_a_biceps", 0.04),
                b_b=dic["globals_parameters"].get("tendon_b_biceps", 0.025),
                a_t=dic["globals_parameters"].get("tendon_a_triceps", 0.05),
                b_t=dic["globals_parameters"].get("tendon_b_triceps", 0.012),
                r_min=dic["globals_parameters"].get("levier_min", 0.005),
                inertie=dic["globals_parameters"].get(
                    "inertie_avant_bras"),
            )
        elif dic["globals_parameters"].get("mecanique") == "geometrique3d":
            # Geometrie 3D EXACTE AnimatLab (extraction aproj, 16 nov):
            # insertions/origines hors axe, leviers non nuls bras tendu,
            # masse 0.802 kg. Coordonnees par defaut = ArmNS26h_50 ;
            # surchargeables par globals_parameters["geom3d"].
            _g3 = dic["globals_parameters"].get("geom3d", {})
            model["mech"] = BiomechGeom3D(
                m=dic["globals_parameters"]["masse_avant_bras"],
                L_avant_bras=dic["globals_parameters"]["L_avant_bras"],
                dt=dic["globals_parameters"]["dt"],
                L_FlxMuscle=dic["muscle"]["FlxMuscle"]["params"]["L"],
                L_ExtMuscle=dic["muscle"]["ExtMuscle"]["params"]["L"],
                inertie=dic["globals_parameters"].get(
                    "inertie_avant_bras"),
                **_g3,
            )
        else:
            model["mech"] = BiomechModel(
                m=dic["globals_parameters"]["masse_avant_bras"],
                L_avant_bras=dic["globals_parameters"]["L_avant_bras"],
                dt=dic["globals_parameters"]["dt"],
                L_FlxMuscle=dic["muscle"]["FlxMuscle"]["params"]["L"],
                L_ExtMuscle=dic["muscle"]["ExtMuscle"]["params"]["L"],
            )
        # friction de joint (AnimatLab: coeff 0.01, max 1 N, static scale 1 —
        # Daniel 13 nov): lue des globals; absente = OFF (vieux json intacts)
        _gp = dic["globals_parameters"]
        model["mech"].friction_coeff = _gp.get("friction_coeff", 0.0)
        model["mech"].friction_max_force = _gp.get("friction_max_force", 1.0)
        model["mech"].friction_static_scale = _gp.get(
            "friction_static_scale", 1.0)
        model["mech"].friction_arm = _gp.get("friction_arm", 0.01)
        # LE VERROU VORTEX (Daniel 30 nov : « implémente le verrou Vortex ») :
        # le friction comme CONTRAINTE — le couple moteur sous tau_fric -> le
        # joint est bloqué (couple et vitesse annulés). Le mode ABSOLU (tau =
        # max_force × r_eff, indépendant de la charge) est nécessaire car les
        # tensions musculaires ~0 au repos rendent le friction proportionnel ~0.
        # Le seuil de vitesse (0,05 rad/s ≈ 2,9°/s) protège la phase balistique
        # des mouvements rapides (validé sur les 10 graines : ok=1 partout,
        # dérive 0,0000°/s, les amplitudes à -0,2..+3,3° des VM JIT).
        # Désactivable par le json : "friction_absolute_lock": false
        model["mech"].friction_absolute_lock = _gp.get(
            "friction_absolute_lock", True)
        model["mech"].friction_lock_v_seuil = _gp.get(
            "friction_lock_v_seuil", 0.02)
        # Organes tendineux de Golgi (Mileusnic & Loeb 2006, modèle réduit) :
        # un GTO par muscle, EN SÉRIE, entrée = tension active T du muscle
        gto_params = dic.get("golgi_tendon_organ", {})
        model["gto"] = {
            "Flx": GolgiTendonOrgan(dt=dic["globals_parameters"]["dt"],
                                    **gto_params.get("params", {})),
            "Ext": GolgiTendonOrgan(dt=dic["globals_parameters"]["dt"],
                                    **gto_params.get("params", {})),
        }
        return model

    # ---------------- simulation --------------------------------------------
    def run(self, collect=True, collect_all_neurons=False):
        """Exécute la simulation et retourne la trajectoire standard.
        collect_all_neurons: collecte en plus le Vm de TOUS les neurones
        (clé "vm_all" de la trajectoire) — utilisé par run_behaviour.py."""
        dic = self.dic_model
        self._model = self._build_model()
        dt = dic["globals_parameters"]["dt"]
        total_time = dic["globals_parameters"]["total_time"]
        n_steps = int(total_time / dt)
        t_go = dic["globals_parameters"].get("I_go_t", 5.0)

        neurons = self._model["neuron"]
        synapses = self._model["synapse"]
        spindles = self._model["spindle"]
        muscles = self._model["muscle"]
        mech = self._model["mech"]

        potmuscles = [n for n in neurons if "PotMuscle" in n]
        ib_neurons = [n for n in neurons if "Ib" in n]
        golgi_neurons = [n for n in neurons if "Golgi" in n]
        iaint_neurons = [n for n in neurons if "IaInt" in n]
        renshaw_neurons = [n for n in neurons if "Renshaw" in n]
        pnpre_neurons = [n for n in neurons if "PNPre" in n]
        out = {
            "time": np.zeros(n_steps),
            "angle": np.zeros(n_steps),
            "muscles": {m: np.zeros(n_steps) for m in muscles},
            "mn": {n: np.zeros(n_steps) for n in ("FlxAlpha", "ExtAlpha")},
            "pn": {n: np.zeros(n_steps) for n in ("FlxPn", "ExtPn")},
            "potmuscle": {n: np.zeros(n_steps) for n in potmuscles},
            "ib_int": {n: np.zeros(n_steps) for n in ib_neurons},
            "golgi": {n: np.zeros(n_steps) for n in golgi_neurons},
            "ia_int": {n: np.zeros(n_steps) for n in iaint_neurons},
            "renshaw": {n: np.zeros(n_steps) for n in renshaw_neurons},
            "pnpre": {n: np.zeros(n_steps) for n in pnpre_neurons},
            "ia": {s: np.zeros(n_steps) for s in spindles},
            "ib": {"Flx": np.zeros(n_steps), "Ext": np.zeros(n_steps)},
            "L": {m: np.zeros(n_steps) for m in muscles},
        }
        if collect_all_neurons:
            out["vm_all"] = {n: np.zeros(n_steps) for n in neurons}
            out["vm_all"].update(
                {n: np.zeros(n_steps) for n in self._model.get("afferent", {})})

        dc = dic.get("descending_commands", dic.get("stimulations", {}))
        gamma_mns = {n: neurons[n] for n in neurons if "Gamma" in n}
        for i in range(n_steps):
            t = i * dt
            # 0) neurones afférents SANS SPIKES: leur Vm est posé directement
            #    depuis l'activité de leur organe sensoriel (convention Daniel):
            #    - afférent Ia  <- spindle : Vm = 45*Ia - 65 (formule du spindle,
            #      Mileusnic: Ia en pps -> Vm; Ia=0 -> -65 mV, sous le seuil -65
            #      des synapses Ia... calibré pour que le décharge spontanée du
            #      fuseau (~0.05-0.1 pps au repos) reste sous/sur seuil comme avant)
            #    - afférent Ib  <- GTO     : Vm = -70 + Ib/5 (comme les Golgi)
            afferents = self._model.get("afferent", {})
            if afferents:
                for key in ("Flx", "Ext"):
                    n_ia = afferents.get(key + "Ia")
                    if n_ia is not None:
                        # conversion frequence->Vm (Daniel 9 nov): [0, 0.373 pps]
                        # -> [-65, -10 mV], pente 147.4 mV/pps (ancienne: 45)
                        # plancher -65 (Daniel 11 nov): une frequence negative
                        # (artifact spindle au repos) ne doit pas descendre
                        # l'afférence sous son potentiel de repos
                        _cible_ia = max(-65.0,
                                        147.4 * spindles[key + "Spindle"].Ia - 65.0)
                        _tau_ia = self.dic_model["globals_parameters"].get(
                            "tau_aff_ia", 0.0)
                        if _tau_ia > 0.0:
                            # constante de temps de la membrane du neurone Ia
                            # (charge du neurone sensoriel, comme les Ib —
                            #  Daniel 9 nov: freine la boucle Ia pour eviter
                            #  que la reponse ExtIa ne rattrape FlxIa et ne
                            #  genere des oscillations reflexives)
                            n_ia.Vm += dt * (_cible_ia - n_ia.Vm) / _tau_ia
                        else:
                            n_ia.Vm = _cible_ia
                    n_ib = afferents.get(key + "Ib")
                    if n_ib is not None:
                        # base -65 (Daniel 11 nov): l'afférence inactive est a
                        # son potentiel de repos -65 mV (aligne sur le V_rest
                        # -65 du 9 nov, avant: -70)
                        _cible_ib = max(-65.0, min(-65.0 + self._model["gto"][key].Ib / 5.0, 30.0))
                        _tau_aff = self.dic_model["globals_parameters"].get("tau_aff_ib", 0.0)
                        if _tau_aff > 0.0:
                            # constante de temps de la membrane du neurone Ib
                            # (correctif AnimatLab Daniel: 10 ms -> 100 ms
                            #  supprime les oscillations synchrones des Ib)
                            n_ib.Vm += dt * (_cible_ib - n_ib.Vm) / _tau_aff
                        else:
                            n_ib.Vm = _cible_ib
            # 0b) neurones Golgi : leur Vm code l'activité Ib du GTO
            #    (échelle: Vm = -70 + Ib/5, clampé [-70, +30] ;
            #     Ib 0 pps → -70 mV, 250 pps → -20 mV)
            for g_name, g_neur in [(n, neurons[n]) for n in neurons
                                   if "Golgi" in n]:
                key = g_name[:3]
                Ib = self._model["gto"][key].Ib
                # base -65 (Daniel 11 nov, aligne sur le V_rest -65 du 9 nov)
                g_neur.Vm = max(-65.0, min(-65.0 + Ib / 5.0, 30.0))
            # 0) MN gamma (SET sur toute la durée du run, cf. Daniel) ->
            #    fréquence gamma = gamma_freq_scale * max(0, Vm - V_rest)
            gamma_freqs = {}
            for mn_name, mn in gamma_mns.items():
                pre = mn_name[:3]
                kind = "GammaDyn" if "Dyn" in mn_name else "GammaStat"
                stim_g = dc["neuron"][mn_name]
                I_set_g = stim_g["I_set"]
                I_go_g = stim_g.get("I_go", 0.0) if t >= t_go else 0.0
                mn.update(0.0, I_set_g, I_go_g, dt)
                # sigmoïde de Hill : courant total -> fréquence de décharge
                I_tot = max(0.0, I_set_g + I_go_g)
                n = self._gamma_n
                freq = (self._gamma_freq_sat * I_tot ** n /
                        (I_tot ** n + self._gamma_I50 ** n))
                gamma_freqs[pre + kind] = freq
            # 1) fuseaux (longueurs mécaniques du pas précédent) ;
            #    gamma_freq de chaque fibre vient de son MN gamma :
            #    Bag1 <- GammaDyn ; Bag2 & Chain <- GammaStat
            for sp_name, sp in spindles.items():
                key = sp_name[:3]
                intra = self._model["intrafusal"][sp_name]
                intra["Bag1"].gamma_freq = gamma_freqs[key + "GammaDyn"]
                intra["Bag2"].gamma_freq = gamma_freqs[key + "GammaStat"]
                intra["Chain"].gamma_freq = gamma_freqs[key + "GammaStat"]
                sp.update(L=mech.L[key], dt=dt, dL=mech.dL[key], d2L=mech.d2L[key])
            # 2) neurones (somme des Isyn + SET/GO) — les afférents sont
            #    exclus (leur Vm est posé en 0), mais leurs synapses sortantes
            #    fonctionnent normalement via leur Vm
            for neuron_name, neur in neurons.items():
                if neuron_name in self._model.get("afferent", {}):
                    continue
                I_inj = sum(synapses[syn_name].Isyn
                            for syn_name in dic["neuron"][neuron_name]["input_synapse"]
                            if syn_name in synapses)
                stim = dic.get("descending_commands", dic.get("stimulations", {}))["neuron"][neuron_name]
                # I_go: impulsion par neurone — début I_go_t, fin I_go_end
                # (propre au neurone, defaut global I_go_end, None = sans fin)
                if t < t_go:
                    I_go = 0.0
                else:
                    _t_end = stim.get("I_go_end",
                                      dic["globals_parameters"].get("I_go_end"))
                    I_go = (stim.get("I_go", 0.0)
                            if (_t_end is None or t <= _t_end) else 0.0)
                neur.update(I_inj, stim["I_set"], I_go, dt)
            # 3) synapses (g depuis Vm pré, Isyn vers Vm post)
            for syn_name, syn in synapses.items():
                info = dic["synapse"][syn_name]
                pre_name = info["neuron_pre"]
                pre = (neurons.get(pre_name)
                       or self._model.get("afferent", {}).get(pre_name)
                       or spindles.get(pre_name))
                if pre is not None:
                    syn.update_g(pre.Vm)
                post = (neurons.get(info["neuron_post"])
                        or self._model.get("afferent", {}).get(info["neuron_post"]))
                syn.update_Isyn(syn.g, post.Vm)
            # 4) muscles
            for muscle_name, mus in muscles.items():
                key = muscle_name[:3]
                mus.update(
                    V=neurons[dic["muscle"][muscle_name]["neuron_pre"]].Vm,
                    dt=dt, L=mech.L[key], dL=mech.dL[key],
                )
            # 5) GTO (en série avec chaque muscle : entrée = tension active)
            for key, gto in self._model["gto"].items():
                gto.update(muscles[key + "Muscle"].T)
            # 6) mécanique
            mech.update(
                F_biceps=muscles["FlxMuscle"].T,
                F_triceps=muscles["ExtMuscle"].T,
            )
            # collecte
            for pm_name, pm in out.get("potmuscle", {}).items():
                out["potmuscle"][pm_name][i] = neurons[pm_name].Vm
            if collect_all_neurons:
                for n_name, arr in out["vm_all"].items():
                    src = neurons.get(n_name) or self._model.get("afferent", {}).get(n_name)
                    if src is not None:
                        out["vm_all"][n_name][i] = src.Vm
            for ib_name in out.get("ib_int", {}):
                out["ib_int"][ib_name][i] = neurons[ib_name].Vm
            for g_name in out.get("golgi", {}):
                out["golgi"][g_name][i] = neurons[g_name].Vm
            for ia_name in out.get("ia_int", {}):
                out["ia_int"][ia_name][i] = neurons[ia_name].Vm
            for rn_name in out.get("renshaw", {}):
                out["renshaw"][rn_name][i] = neurons[rn_name].Vm
            for pp_name in out.get("pnpre", {}):
                out["pnpre"][pp_name][i] = neurons[pp_name].Vm
            for key, gto in self._model["gto"].items():
                out["ib"][key][i] = gto.Ib
            out["time"][i] = t
            out["angle"][i] = mech.alpha
            for m in muscles:
                key = m[:3]
                out["muscles"][m][i] = muscles[m].T
                out["L"][m][i] = mech.L[key]
            out["mn"]["FlxAlpha"][i] = neurons["FlxAlpha"].Vm
            out["mn"]["ExtAlpha"][i] = neurons["ExtAlpha"].Vm
            out["pn"]["FlxPn"][i] = neurons["FlxPn"].Vm
            out["pn"]["ExtPn"][i] = neurons["ExtPn"].Vm
            out["ia"]["FlxSpindle"][i] = spindles["FlxSpindle"].Vm
            out["ia"]["ExtSpindle"][i] = spindles["ExtSpindle"].Vm

        out["angle_deg"] = np.degrees(out["angle"])
        return out


# ---------------------------------------------------------------------------
#  Métrique — portage de testquality/getbehavElts sur la trajectoire standard
# ---------------------------------------------------------------------------

def get_max_speed(mvt, line_start, rate):
    """Vitesse maximale du mouvement (portage simplifié de getmaxspeed)."""
    mvt2 = np.asarray(mvt[line_start:], dtype=float)
    if len(mvt2) < 3:
        return 0.0
    speed = np.abs(np.diff(mvt2)) * rate
    return float(speed.max()) if len(speed) else 0.0


def movement_analysis(traj, start_mvt2=5.0, chart_start=0.5, rate=5000,
                      settle_window=0.3):
    """Analyse un mouvement : startangle, endangle, amplitude, max_speed, durée.

    Portage de getbehavElts : détecte le début du mouvement après start_mvt2,
    calcule la vitesse max, la durée et les angles de départ/fin.
    """
    time = traj["time"]
    mvt = traj["angle_deg"]
    rate = 1.0 / (time[1] - time[0]) if len(time) > 1 else rate

    # fenêtre de stabilisation avant le GO (position initiale)
    i_set_end = int(0.05 * len(time))
    startangle = float(np.mean(mvt[:i_set_end])) if i_set_end else mvt[0]

    i_go = int(np.searchsorted(time, start_mvt2))
    after_go = mvt[i_go:]
    t_after = time[i_go:]

    # détection du début de mouvement : premier écart > seuil
    threshold = 0.5  # deg
    moving = np.where(np.abs(after_go - startangle) > threshold)[0]
    if len(moving) == 0:
        return {"ok": False, "startangle": startangle, "endangle": startangle,
                "amplitude": 0.0, "max_speed": 0.0, "duration": 0.0,
                "varmse": 101.0}
    i_start = int(moving[0])
    # fin de mouvement : dernier point où |vitesse| reste > 2 deg/s
    speed = np.abs(np.diff(after_go)) * rate
    moving2 = np.where(speed > 2.0)[0]
    i_end = int(moving2[-1]) + 1 if len(moving2) else len(after_go) - 1

    amplitude = float(after_go[i_end] - after_go[i_start])
    max_speed = float(speed[i_start:i_end].max()) if i_end > i_start else 0.0
    duration = float(t_after[min(i_end, len(t_after) - 1)]
                     - t_after[i_start])
    return {"ok": True, "startangle": startangle,
            "endangle": float(after_go[i_end]),
            "amplitude": amplitude, "max_speed": max_speed,
            "duration": duration, "varmse": None}  # varmse via minimum-jerk fit


def minimum_jerk_template(amplitude, duration, t):
    """Profil minimum jerk (modèle de la métrique varmse du GEP)."""
    tau = np.clip((t - t[0]) / duration, 0, 1)
    return amplitude * (10 * tau**3 - 15 * tau**4 + 6 * tau**4 + 0*tau) * 0 - \
           amplitude * (10 * tau**3 - 15 * tau**4 + 6 * tau**5) * -1


def varmse(traj, start_mvt2=5.0, rate=5000):
    """varmse : variance résiduelle entre le mouvement produit et le profil
    minimum jerk adapté au mouvement produit (normalisation par amplitude²
    comme dans le GEP original)."""
    bhv = movement_analysis(traj, start_mvt2=start_mvt2)
    if not bhv["ok"] or bhv["amplitude"] < 1:
        return 101.0, bhv  # 101 = mouvement invalide (convention GEP)
    time = traj["time"]
    mvt = traj["angle_deg"]
    i_go = int(np.searchsorted(time, start_mvt2))
    after = mvt[i_go:]
    t_after = time[i_go:]
    t0 = t_after[0]
    # fenêtre du mouvement détecté
    threshold = 0.5
    moving = np.where(np.abs(after - bhv["startangle"]) > threshold)[0]
    i_start = int(moving[0])
    speed = np.abs(np.diff(after)) * (1.0 / (time[1] - time[0]))
    moving2 = np.where(speed > 2.0)[0]
    i_end = int(moving2[-1]) + 1 if len(moving2) else len(after) - 1
    duration = t_after[i_end] - t_after[i_start]
    if duration <= 0:
        return 101.0, bhv
    seg_t = (t_after[i_start:i_end+1] - t_after[i_start]) / duration
    seg_mvt = after[i_start:i_end+1] - bhv["startangle"]
    template = bhv["amplitude"] * (10*seg_t**3 - 15*seg_t**4 + 6*seg_t**5)
    resid = seg_mvt - template
    var = float(np.sum(resid**2) / len(resid) / (bhv["amplitude"]**2))
    bhv["varmse"] = var
    bhv["duration"] = duration
    return var, bhv


# ---------------------------------------------------------------------------
#  Pénalités du GEP original (cf. optimization.py testquality / getbehavElts)
# ---------------------------------------------------------------------------

def gep_penalities(traj, bhv, aim_amplitude=60.0, aim_max_speed=75.0,
                   t_go=5.0, total_time=10.0, max_endangle=120.0,
                   min_amplitude=10.0, coactP_weight=100.0):
    """Calcule les pénalités du GEP original sur la trajectoire standard :

    - max_endangleP  = 1 * (endangle - max_endangle)       si endangle > max_endangle
                       (Daniel: l'angle max était ~120°)
    - min_endangleP  = 10 * (min_amplitude - amplitude)    si amplitude < min_amplitude
    - slowMvtP       = 100 * (endMvt2T - total_time + 2)   si le mouvement se termine
                       après total_time-2 s (trop lent, non stabilisé à la fin)
    - coactP         = coactP_weight * fraction de temps de co-activation
                       des MN alpha Flx/Ext (fenêtre dernière seconde + fin SET)

    Retourne (penalities dict, total_P).
    """
    P = {"max_endangleP": 0.0, "min_endangleP": 0.0, "slowMvtP": 0.0,
         "coactP_set": 0.0, "coactP_end": 0.0}
    endangle = bhv.get("endangle", 0.0)
    ampl = bhv.get("amplitude", 0.0)

    # 1) butée d'angle
    if endangle > max_endangle:
        P["max_endangleP"] = 1.0 * (endangle - max_endangle)

    # 2) amplitude minimale
    if ampl < min_amplitude:
        P["min_endangleP"] = 10.0 * (min_amplitude - ampl)

    # 3) mouvement trop lent (fin de mouvement après total_time - 2 s)
    endMvt2T = t_go + bhv.get("duration", 0.0) + (bhv.get("startangle", 0.0) and 0.0)
    # fin réelle du mouvement dans le temps de simu
    if endMvt2T > total_time - 2:
        P["slowMvtP"] = 100.0 * (endMvt2T - total_time + 2)

    # 4) co-activation MN : fenêtre fixe t=8s à t=10s (Daniel: « pour ne pas
    #    interférer avec ce qui se passe pendant le mouvement »)
    mnF = traj["mn"]["FlxAlpha"]
    mnE = traj["mn"]["ExtAlpha"]
    actF = mnF > -60.0
    actE = mnE > -60.0
    coact = actF & actE
    # fenêtre SET : avant le GO (positions stables)
    i_set = int(np.searchsorted(traj["time"], t_go))
    P["coactP_set"] = coactP_weight * float(np.mean(coact[:i_set])) if i_set else 0.0
    # fenêtre fin de flexion : t=8s à t=10s (fin de simulation)
    i_coact_start = int(np.searchsorted(traj["time"], 8.0))
    P["coactP_end"] = coactP_weight * float(np.mean(coact[i_coact_start:]))
    return P, sum(P.values())


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Backend Python du GEP — test")
    ap.add_argument("--json", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "json", "V0.json"))
    ap.add_argument("--start-mvt2", type=float, default=5.0)
    args = ap.parse_args()

    backend = PyBackend(args.json)
    names = backend.get_param_names()
    print(f"{len(names)} paramètres pilotables, ex: {names[:6]} ...")
    traj = backend.run()
    v, bhv = varmse(traj, start_mvt2=args.start_mvt2)
    print("varmse =", v)
    for k in ("startangle", "endangle", "amplitude", "max_speed", "duration"):
        print(f"  {k}: {bhv[k]:.3f}" if isinstance(bhv[k], float) else f"  {k}: {bhv[k]}")
    # petit graphe de contrôle
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(traj["time"], traj["angle_deg"], label="angle coude (deg)")
    ax.axvline(args.start_mvt2, color="gray", ls="--", lw=0.8, label="GO")
    ax.set_xlabel("temps (s)"); ax.set_ylabel("angle (deg)")
    ax.set_title("Backend Python — " + os.path.basename(args.json))
    ax.legend(); ax.grid(alpha=0.3)
    plt.tight_layout()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend_test.png")
    plt.savefig(out, dpi=110)
    print("graphe:", out)
