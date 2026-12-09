#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GolgiTendonOrgan.py — Modèle d'organe tendineux de Golgi (GTO) réduit,
fidèle à Mileusnic & Loeb 2006 (J Neurophysiol 96:1789-1802, "Mathematical
Models of Proprioceptors. II").

Physiologie conservée de l'article :
- GTO EN SÉRIE : il capte la tension active du muscle (entrées = tensions des
  fibres insérant dans le récepteur).
- Réponse à un échelon de tension : burst DYNAMIQUE initial puis décroissance
  vers la réponse STATIQUE (Fig. 3 de l'article ; decay à 10% du pic en ~1.4 s).
- La décroissance vient de la viscosité du collagène lâchement tassé, dont le
  coefficient dépend NON-LINÉAIREMENT de la force (Eq. 6 : B_eff = B_col*T^a,
  a = 0.4, Table 2).
- Réponses statiques de référence : ~56-67 pps après 0.5 s de tétanos d'une UM
  (Fig. 3) ; ici calé : Ib_ss = Ib_ref * (T/T_ref), Ib_ref = 100 pps à T_ref.

Simplification assumée (documentée) : un seul réseau de collagène commun et un
seul site générateur par GTO (l'article utilise 2 sites + occlusion complète
pour la sommation non-linéaire de PLUSIEURS unités motrices ; notre entrée est
la tension globale du muscle — la sommation d'UM est déjà faite en amont).

Entrée : T (tension du muscle, N)
Sortie : Ib (fréquence de décharge de l'afférence Ib, pps)
"""

import math
from collections import deque


class GolgiTendonOrgan:
    def __init__(
        self,
        T_ref: float = 100.0,     # tension de référence (N) -> Ib_ref pps statique
        Ib_ref: float = 100.0,    # réponse statique à T_ref (pps)
        G: float = 44.2,          # gain sensoriel imp/(s·µm²) — Table 2 (info)
        B_col: float = 1.47e-4,   # coeff. de viscosité — Table 2 (info)
        a: float = 0.4,           # exposant non-linéaire de la viscosité — Table 2
        T_norm: float = 100.0,    # tension de normalisation de la viscosité (N)
        tau_fast: float = 0.02,   # constante de temps du collagène raide (s)
        dt: float = 1e-5,
        Ib_max: float = 250.0,    # saturation de l'afférence Ib (pps)
        k_burst: float = 0.3,     # pps par N/s : burst à l'activation
        tau_max: float = None,    # plafond de tau_dyn (s): sans lui, x_dyn reste
                                  # figé quand T->0 (tau_dyn -> inf) et les Ib
                                  # traînent à une valeur parasite après le
                                  # mouvement (constat replay 62, 3 nov 2026)
        lissage_dTdt: int = 1,    # fenêtre de lissage du dT/dt du burst, en pas
                                  # (5 ms = 500 pas à dt=10 µs): le collagène ne
                                  # résout pas le kHz, le dT/dt brut à 100 kHz
                                  # transforme le ripple numérique en rafales Ib
        mode: str = "mileusnic",  # "mileusnic": burst + x_dyn (comportement
                                  # d'origine, artefact en fin de flexion);
                                  # "suivi": Ib suit la force avec une constante
                                  # de temps tau_follow — silencieux quand T=0,
                                  # pas de pic transitoire (référence AnimatLab
                                  # Daniel, 4 nov 2026)
        tau_follow: float = 0.05, # constante de temps du mode "suivi" (s)
    ):
        self.T_ref = T_ref
        self.Ib_ref = Ib_ref
        self.G = G
        self.B_col = B_col
        self.a = a
        self.T_norm = T_norm
        self.tau_fast = tau_fast
        self.dt = dt
        self.Ib_max = Ib_max
        self.k_burst = k_burst
        self.tau_max = tau_max
        self.lissage_dTdt = max(1, int(lissage_dTdt))
        self.mode = mode
        self.tau_follow = tau_follow
        # état interne
        self.x_dyn = 0.0    # composante dynamique (excès transitoire)
        self.T_prev = 0.0   # tension du pas précédent
        self.Ib = 0.0       # fréquence de décharge Ib (pps)
        self._T_hist = deque([0.0] * self.lissage_dTdt,
                             maxlen=self.lissage_dTdt)  # T d'il y a n pas

    def Ib_static(self, T):
        """Réponse statique (quasi-linéaire dans la gamme opérationnelle du
        collagène, cf. 2.5% de strain max — Eq. 2) : Ib_ss = Ib_ref*T/T_ref."""
        return self.Ib_ref * max(T, 0.0) / self.T_ref

    def update(self, T: float):
        """Mise à jour à chaque pas de temps. T : tension du muscle (N).

        mode "suivi" (référence AnimatLab, Daniel 4 nov 2026) : Ib suit la
        force statique avec une constante de temps tau_follow — silencieux
        dès que T=0, aucun pic transitoire en fin de flexion.

        mode "mileusnic" (d'origine) : Ib = Ib_ss(T) + excès dynamique x_dyn.
        Le collagène lâchement tassé (viscosité B_eff = B_col*T^a) retient
        transitoirement l'excès : le pic initial (burst) décroît en ~1.4 s
        (article : decay à 10% du pic en 1.43-1.475 s pour une UM).
        ⚠️ artefact constaté : quand T->0, tau_dyn->inf et x_dyn reste figé
        (d'où l'option tau_max)."""
        Ib_ss = self.Ib_static(T)
        if self.mode == "suivi":
            # filtre du 1er ordre vers la force statique: silencieux quand T=0
            self.Ib += self.dt * ((Ib_ss - self.Ib) /
                                  max(self.tau_follow, 1e-6))
            self.Ib = min(max(self.Ib, 0.0), self.Ib_max)
            self.T_prev = T
            return self.Ib
        # viscosité dépendant non-linéairement de la force (Eq. 6 de l'article)
        B_eff = (max(T, 1e-6) / self.T_norm) ** self.a
        # constante de temps du relâchement de l'excès dynamique :
        # à T=T_norm, tau_dyn ≈ 0.45 s (decay à 10% en ~1.4 s → 3*tau=1.35 s)
        tau_dyn = 0.45 / max(B_eff, 1e-6)
        # burst initial : proportionnel à la VITESSE de montée de la tension
        # (clampée à une valeur physiologique : les vraies montées de tension
        # d'un muscle en contraction isométrique sont ~500-2000 N/s)
        dTdt_raw = (T - self.T_prev) / self.dt   # N/s
        dTdt = max(-2000.0, min(2000.0, dTdt_raw))
        # lissage du dT/dt du burst (le collagène ne résout pas le kHz):
        # dT/dt mesuré sur une fenêtre de lissage_dTdt pas au lieu de 1 pas
        if self.lissage_dTdt > 1:
            dTdt_lisse = (T - self._T_hist[0]) / (self.dt * self.lissage_dTdt)
            dTdt = max(-2000.0, min(2000.0, dTdt_lisse))
        self._T_hist.append(T)   # deque maxlen: O(1), éjecte le plus vieux
        self.T_prev = T
        burst = self.k_burst * max(dTdt, 0.0)  # pps par N/s
        # l'excès dynamique décroît avec tau_dyn (restructuration du collagène)
        tau_dyn = 0.45 / max(B_eff, 1e-6)
        if self.tau_max is not None:
            tau_dyn = min(tau_dyn, self.tau_max)
        self.x_dyn += self.dt * ((burst - self.x_dyn) / max(tau_dyn, 1e-6))
        self.T_prev = T
        self.Ib = min(max(Ib_ss + self.x_dyn, 0.0), self.Ib_max)
        return self.Ib
