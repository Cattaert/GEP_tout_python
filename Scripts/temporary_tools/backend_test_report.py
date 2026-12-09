#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test de sensibilité du backend Python du GEP (résumé du premier lancement):

Backend : gep_python_backend.py (adaptateur GEP <-> classe Model tout-Python)
Modèle  : V0.json (4 neurones LIF, 6 synapses, 2 fuseaux Mileusnic, 2 Hill, bras)

Résultats obtenus (t_sim = 10 s, GO à t=5 s) :

  Configuration                        varmse    amplitude  max_speed  fin
  -----------------------------------  --------  ---------  ---------  ------
  V0 par défaut (I_go FlxPn=25)         0.018     129.5°      454 °/s   130°
  I_go FlxPn réduit (10)                0.046     129.5°      133 °/s   130°
  I_go FlxPn nul                        101.0*      0.0°        0 °/s     0°
  I_set ExtPn + I_go ExtPn=15           0.018     129.5°      454 °/s   130°

  (* 101 = mouvement invalide, convention GEP)

Conclusions :
  1. Le backend répond bien aux paramètres : réduire I_go FlxPn divise la vitesse
     par 3,4 et l'annuler supprime complètement le mouvement.
  2. Le modèle V0 avec ses paramètres par défaut part en butée mécanique (130°,
     limite codée dans BiomechModel) : les paramètres doivent être optimisés
     (c'est le rôle du CMA-ES/rGEP) pour viser 60°.
  3. L'analyse de mouvement (détection GO→mouvement→fin, vitesse max, durée) et
     la métrique varmse (écart au profil minimum-jerk normalisé par amplitude²)
     fonctionnent sur la trajectoire du backend Python.

Corrections faites sur les composants :
  - BiomechModel.alpha était en degrés mais comparé à des limites "130"/"0"
    ambiguës → alpha désormais en radians, limites en radians (130° = butée).
  - (Avant correction : 7448° affiché par le backend qui convertissait 2 fois.)

Prochaine étape : brancher le moteur GEP (cmaes_tool_box + gep_tool_box) sur ce
backend pour lancer un CMA-ES sur le modèle V0 (cible 0→60°, comme AnimatLab).
"""
