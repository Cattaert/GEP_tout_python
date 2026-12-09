# CHECK-LIST — Création et validation d'un nouveau modèle toutPython
### (Daniel Cattaert + Hermes, 13 nov 2026 — issues des correctifs du 9-13 nov)

Chaque point = un bug réellement rencontré et corrigé. À vérifier DANS L'ORDRE
sur tout nouveau modèle, avant toute campagne CMA/rGEP.

---

## 1. Potentiels de repos (conforme AnimatLab, vérifié par Daniel)
- [ ] **TOUS les neurones à V_rest = −65 mV** — sauf :
  - les 2 MN Alpha (FlxAlpha, ExtAlpha) : **−70 mV**
  - les 2 PotMuscles : **−60 mV**
- [ ] Les afférents (Ia, Ib) : −65 mV
- ⚠️ Bug rencontré : 12 neurones à −70 (2 PNPre, 4 Gamma, 4 Int, 2 Renshaw)
  → le chemin PN→PNPre→Alpha ne transmettait que la POINTE des pics
  (T_Flx 27 N au lieu de 273 N). Correctif du 13 nov.
- Vérification : table des V_rest de tous les neurones du json vs la règle.

## 2. Afférences : conversion fréquence → Vm
- [ ] **Plancher Ia à −65 mV** : les fréquences négatives (artifact spindle au
  repos) ne doivent pas descendre l'afférence sous son repos
  (`Vm = max(-65, 147.4*Ia - 65)`)
- [ ] **Base Ib à −65 mV** (pas −70) : `Vm = max(-65, min(-65 + Ib/5, 30))`
- ⚠️ Bug rencontré : ExtIa à −85 mV au repos (fréquences négatives non
  clippées) ; Ib basée à −70 incohérente avec le V_rest −65 du 9 nov.
- Vérification : le Vm pré-GO de chaque afférence = pile son repos.

## 3. Géométrie des tendons (mode géométrique)
- [ ] **Chaque tendon doit varier conformément à son rôle** :
  - fléchisseur : SE RACCOURCIT pendant la flexion
    `Lt = sqrt(a² + b² + 2ab·cos(α))`
  - extenseur (olecrane du côté opposé) : **S'ALLONGE**
    `Lt = sqrt(a² + b² − 2ab·cos(α))`
- ⚠️ Bug rencontré (grave) : la formule biceps appliquée aux deux → le
  triceps se RACCOURCISSAIT en flexion → ExtIa muette pendant le mouvement
  (hyperpolarisation −65 clippée) → frein mort → butée.
- Vérification numérique : table Lt(α) de 0° à 130° pour les deux tendons ;
  tracer la réponse Ia d'une RAMPE PURE (rampes_gamma.py) : l'Ia doit SUIVRE
  l'étirement (montée + plateau soutenu, JAMAIS de chute à −65 pendant
  l'étirement).

## 4. Friction de joint (AnimatLab : coeff 0.01, max 1 N, static scale 1)
- [ ] Force = min(coeff × charge, max_force), couple opposé à la rotation
- [ ] **Verrou statique** à l'arrêt : si |couple| < friction statique → v = 0
- [ ] Paramètres dans globals (absents = OFF, vieux json intacts)
- ⚠️ Enseignement : la friction (0,01 N·m) ne peut RIEN contre un frein qui
  reste actif (couples résiduels 0,5-0,75 N·m). Elle n'élimine que les
  dérives lentes quand les forces musculaires retombent ~0 (comme AnimatLab).
- Vérification : le frein doit RETOMBER après le pic (chute de l'Ia quand
  l'étirement s'arrête) — sinon c'est le servo qu'il faut régler, pas la
  friction.

## 5. Métrique (gep_metrics.py)
- [ ] **Seuil de fin de détection : 0,1°/s** (pas 0,01) — les stabilisations
  asymptotiques (~0,05°/s) doivent être détectées ; début strict 0,01
- [ ] **varmse = le MEILLEUR lag** (min sur −1 s..+1 s de décalages) — la
  forme compte, pas l'ancrage à t=5 s
- [ ] templateLag = le lag du MINIMUM ; pour tracer le template aligné :
  **retarder de −lag** (convention tx = x + lag)
- [ ] Les pénalités (dureeP, deriveP, max_endangleP…) insérées APRÈS le
  calcul de varmse (varmse doit rester PUR)
- [ ] Le codage synaptique : `I_syn = g × (V_eq − Vm_post)` — le g dépend du
  Vm PRÉ (g ∝ (Vm_pre − V_thr)/(V_sat − V_thr)) : un pic pré faible → g nul

## 6. CMA-ES / rGEP (les 3 bugs du 12 nov + 1)
- [ ] **Le x0 doit être ÉVALUÉ** (injecté comme premier individu) — le CMA
  n'échantillonne jamais le point de départ lui-même
- [ ] **Pas de clamp « strictement intérieur »** (1e-3) sur la normalisation :
  il réactivait les 8 synapses coupées à g_max=0 → clamper aux bornes [0,1]
- [ ] **Le socle x0 complet doit atteindre le worker** : les paramètres
  dont_touch de la graine (ex FlxIb 0,1) sinon le V0 les écrase et le
  mécanisme disparaît (butée 908°/s au lieu de 255)
- [ ] Le rGEP ne peut pas reprendre son propre json comme --x0 : extraire
  les params en {"seeds": [...]} (multi-seeds accepté nativement)
- [ ] L'ordre correct d'évaluation : set_params → _build_model → (patch) →
  extract ; et toujours --model avec le json du modèle testé

## 7. Procédure de validation d'une nouvelle graine (dans l'ordre)
1. err/varmse/ampl/vmax sur le modèle (ok=True, 0 pénalité attendus)
2. **Le voisinage** : rGEP span 0,1, 300 ext — 25+ valides = équilibre stable
3. **La variabilité** : rGEP 1000 ext span 0,1 multi-seeds — jusqu'où va la
   stratégie (notre record : 1364 valides, 79-102°)
4. ⚠️ Le span 0,1 ne peut pas changer le BASSIN : si l'amplitude reste
   bloquée, il faut une calibration guidée explore_x0 (le changement de
   bassin = un saut COORDONNÉ de plusieurs paramètres, ex ExtPn.I_set −7→−9
   avec FlxIb qui suit), puis le rGEP reprend
5. Figures générées avec LE BON modèle (piège classique : chemin resté sur
   l'ancien modèle → « comportement sans mouvement »)

## 8. Les leviers de calibration (par ordre d'usage)
| levier | rôle | fenêtre typique |
|---|---|---|
| ExtPn.I_set | **l'amplitude** (le frein) | continue mais étroite (~0,5-1 nA) |
| FlxIb_FloxPn.g_max | **le démarrage** (le boost) | ~0,04-0,1 ; <0,05 mort |
| FlxPn_St2.CurrentOn | l'amorce de la chaîne Flx | seuil bas (~3-4) |
| ExtGammaStat.I_set | la sensibilité statique Ext | 1-14 ; trop haut = plateau+adaptation |
| ExtGammaDyn.I_set | la réponse à la VITESSE | ~19 ; utile si mouvement rapide |
| ExtAlpha.I_set | la force du frein | faible effet ; >10 mort |
| ExtIb_ExtPn | ⚠️ boucle POSITIVE instable | garder à 0 |
| Rapport forces Flx/Ext | doit rester ~0,6 | les deux côtés bougent ENSEMBLE |

## 9. Rappels d'environnement
- Les backends sont PARTAGÉS : un fix de code s'applique à tous les modèles
  → créer un nouveau répertoire par lignée de résultats et marquer les
  anciens (PRÉ_FIX_TRICEPS, PRÉ_VREST65, pré-afférences…) dans leur
  _model_description.txt
- Toujours vérifier le md5 local↔VM après déploiement
- Les graines ne se transplantent JAMAIS entre modèles différents
  (mécanique ou V_rest différents)
- Veille station interdite tant qu'un run tourne ; vérifier l'horloge VM
  (W32Time arrêté) avant de conclure à un deadlock
