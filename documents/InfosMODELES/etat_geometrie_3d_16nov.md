# État géométrie 3D AnimatLab — 16 novembre 2026

## Implémenté (commit 5282c47, déployé VM md5 vérifiés)
- **BiomechGeom3D** (BioMecaModel.py) : vecteurs 3D exacts relatifs au coude,
  rotation de l'avant-bras autour de l'axe X, leviers exacts
  (distance axe↔tendon), masse 0,802 kg, inertie 0,0426, limites paramétrables.
- Modèle **mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab** (V0 = friction + geom3d).
- Vérifié : forces T_flx 110-120 N (gamme AnimatLab ✓) ; leviers non nuls
  bras tendu (biceps 10,3 mm, triceps 14,0 mm) ; biceps raccourcit /
  triceps allonge naturellement (le fix _lt_ext devient inutile) ;
  l'excursion : Lt_b 346→260 mm, Lt_t 255→332 mm sur 0-130°.

## Échec de la recalibration automatique
1. **rGEP 300 ext × 100 span 0,5 depuis 18h48 : 0/30 187 valides**
   (la famille reste figée à 1, elle-même ok=False err 78-103).
2. **Grille 120 configs** (st2 1,5-4 × FlxIb 0,005-0,05 × I_set −7-0) :
   **0 valide** — les 3 régimes : butée 130° / rampe lente 110-120° (vmax 0) /
   réseau mort (ampl <20°).
3. **Cause profonde** : TOUTE la chaîne sensorielle (spindles, gammas, seuils
   PN) est accordée sur l'ancienne excursion (±20 mm) et voit ±43 mm — les
   boucles de rétroaction ne trouvent aucun équilibre.
4. Le recentrage des L musculaires (L_Flx 0,375/L_Ext 0,302) est **pire**
   (T_flx 283 N) : les spindles se déréglent davantage. Revenu aux L
   anatomiques (0,339/0,2725).

## La divergence structurelle restante : les courbes de force
- Notre LengthTension : **parabole symétrique** 1−((L−L_rest)/L_width)².
- AnimatLab (aproj) : **rampe** du LowerLimit au UpperLimit puis plateau
  (biceps : 0 % à 0,25 m → 82 % à 0,34 m ; rest 0,385 ; Lwidth 0,14 ;
  triceps : 0,27→0,35, Lwidth 0,35). À L=0,30 : AnimatLab 55 %, nous 89 %.
- Le StimTension AnimatLab : A −0,02, B 400, C 100, D −4,5 (biceps) —
  différent du nôtre.

## Les deux voies pour la suite
1. **Porter les courbes de force AnimatLab exactes** (tous les params sont
   dans le aproj) — l'étape 2 de la migration, puis re-grille.
2. **Calibration à la main d'une première graine** par Daniel sur la
   géométrie 3D (le workflow établi de la check-list pour chaque nouveau
   modèle), puis rGEP.

## Notes techniques
- explore_x0_agg n'existe plus → import explore_x0 (simuler identique).
- La grille : Scripts/temporary_tools/grille_geom3d.py (locale, ~5 min).
- VM libre depuis le rGEP geom3d (le done.txt dans C:\GEP_python racine).
