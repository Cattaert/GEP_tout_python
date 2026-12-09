# Géométrie AnimatLab extraite de ArmNS26h_50_bestGEP-91.aproj

## Hiérarchie et repères
- `Right Humerus` (racine, lp 0,0,0)
- `Right Forearm` (lp **[5.94, 3.78, −284.08] mm** dans le repère humérus)
- `Right hand` (lp [8.51, 0, −259.52] mm dans le repère forearm)

## Centre de rotation du coude (Joint Elbow)
- LocalPosition (repère forearm) = **[0.039, 9.311, 139.53] mm** ✓ (confirme Daniel)
- Limites: **−15° (extension) à +140° (flexion)**, damping 250 N·s, stiffness 1000
- **Friction**: Proportional, Coefficient 0.01, **MaxForce 1 N**, StaticFrictionScale 1 ✓

## Attachments (mm, repères locaux)

| attachment | body | X | Y | Z |
|---|---|---|---|---|
| init_biceps1 (origine) | humérus | 0 | −26.54 | 150.68 |
| init_Triceps1 (origine chef latéral) | humérus | 0 | 21.48 | 151.13 |
| **Term_biceps1** (insertion) | forearm | **−19.82** | **27.48** | **94.07** |
| Term_triceps1 (olécrane) | forearm | 0.74 | −1.63 | 180.95 |
| Body_1 (passage tendon triceps?) | forearm | 6.79 | −11.11 | 167.31 |

## Distances au centre de rotation du coude

| point | distance 3D | offset XY (hors axe Z) |
|---|---|---|
| **b_biceps** (Term_biceps1) | **52.8 mm (5.28 cm)** | **26.9 mm hors axe** |
| **b_triceps** (Term_triceps1) | **42.8 mm (4.28 cm)** | 11.0 mm hors axe |
| **a_biceps** (init_biceps1) | **37.5 mm (3.75 cm)** | 26.6 mm hors axe |
| **a_triceps** (init_Triceps1) | **16.8 mm (1.68 cm)** | 12.3 mm hors axe |

**Interprétation Z (os = axe Z)** : le coude est à Z=139.5 du repère forearm ;
l'insertion biceps à Z=94.1 → **45.5 mm DISTAL du coude** (vers la main) ;
l'olécrane à Z=181.0 → **41.4 mm PROXIMAL du coude** (dépasse l'articulation ✓ anatomique) ;
le biceps a **−19.8 mm de X et +27.5 de Y** : décalage latéral/antérieur massif.
Le triceps a une origine à 16.8 mm seulement du coude (chef court huméral) et passe
par Body_1 ([6.8,−11.1,167.3]) — probablement un point de passage/wrapping.

## Paramètres des muscles (LinearHillMuscle)

| paramètre | Biceps1 | Triceps1 | Biceps2 | Triceps2 |
|---|---|---|---|---|
| **MaximumTension** | **400 N** | **300 N** | 1000 | 1000 |
| Kse | 1000 | 1000 | 100 | 100 |
| StimTension A | −0.02 | −0.03 | −0.03 | −0.03 |
| StimTension B | **400** | **300** | 1000 | 990 |
| StimTension C | 100 | 100 | 100 | 100 |
| StimTension D | −4.5 | −4 | −4.5 | −4 |
| StimTension limites Vm | −80→40 mV | −70→40 | −70→40 | −70→40 |
| StimTension sortie max | 400 | 190 | 1995 | 990 |
| RestingLength | 0.385 m | 0.385 | 0.357 | 0.305 |
| Lwidth | 0.14 | 0.35 | 0.107 | 0.092 |
| LengthTension sortie max | 82 % | 82 % | 1 | 1 |

**Note** : Biceps1/Triceps1 sont les VRAIS muscles actionneurs (mat 400/300 N,
courbe de tension Vm −20 mV→400 N). Biceps2/Triceps2 (mat 1000, sortie 1)
sont probablement les muscles "capteurs" pour les stretch receptors.

## Stretch receptors (spindles)

| paramètre | Strech_Biceps1 | Strech_Triceps1 | Stretch_Biceps2 | Stretch_Triceps2 |
|---|---|---|---|---|
| RestingLength | 0.36 | 0.34 | 0.36 | 0.34 |
| Lwidth | 0.19 | 0.158 | 0.19 | 15.8(?) |
| Ia/Ib/II Discharge | 100 pps | 100 | 100 | 100 |
| MaximumTension | 10 | 10 | 10 | 10 |

## Masse
- **Right Forearm: 0.802 kg** (valeur physique principale)

## Friction (déjà vérifiée par Daniel)
Coefficient 0.01, MaxForce 1 N, StaticFrictionScale 1, Proportional=True

## Les écarts avec notre modèle TfixVrest65Friction

| paramètre | toutPython | AnimatLab | facteur |
|---|---|---|---|
| b_biceps | 2.5 cm sur l'axe | 5.28 cm dont 2.69 cm hors axe | 2.1× |
| b_triceps | 1.2 cm sur l'axe | 4.28 cm (41 mm distal de olécrane!) | 3.6× |
| a_biceps | 4 cm | 3.75 cm | ~1× ✓ |
| a_triceps | 5 cm | 1.68 cm | 3× (mais le triceps passe par Body_1) |
| mat flexor | 400 N | 400 N | ✓ IDENTIQUE |
| mat extensor | 300 N | 300 N | ✓ IDENTIQUE |
| masse avant-bras | 1.7 kg (notre hypothèse?) | 0.802 kg | 2.1× |
| limites joint | 0-130°? | −15° à +140° | différent |
