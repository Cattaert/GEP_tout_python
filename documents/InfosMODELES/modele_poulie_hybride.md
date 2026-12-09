# Modèle PoulieHybride — le bras robotique AnimatLab-fidèle

## Origine
Le rGEP DC2 (17 nov) a tourné **en poulie** sur les fichiers du modèle 3D
(le bug du JIT : `geometrique3d` non reconnu → le fallback poulie). Les
812 comportements valides de ce run décrivent donc **ce modèle hybride** :
la mécanique poulie + les masses/muscles/senseurs AnimatLab. Le modèle
est ici **formalisé** (mecanique = "poulie" explicite) pour le rendre
reproductible et le distinguer du modèle géométrique 3D.

## Identité
- Répertoire : `mod52_Ia_G5_pm5_Tau83_PoulieHybride`
- Graine ancêtre : **x0_geom3d_base2DC.json** (Daniel, err 0,163 en poulie)
- Famille : **812 comportements valides** (rGEP 300 exp × 100 span 0,1,
  `rgep_300_span01_base2DC.json` dans le GEP du modèle Geom3D_AnimatLab)

## MÉCANIQUE (la poulie — le bras robotique)
| paramètre | valeur | note |
|---|---|---|
| **Rayon de poulie** | **0,01 m (1 cm)**, constant | le bras de levier invariant, codé en dur dans BiomechModel |
| **masse_avant_bras** | **0,802 kg** | la valeur AnimatLab (Right Forearm) |
| **inertie_avant_bras** | **0,0426 kg·m²** | le cylindre (1/3)·m·L², L=0,399 m |
| L_avant_bras | 0,35 m | (inutilisée par la poulie, conservée) |
| **Viscosité musculaire** | **B = 1 N·s/m par muscle** | 2 dashpots : couple amortisseur −2·B·v·r_poulie |
| **Limite articulaire** | **0° à 130°** | v=a=0 à la butée |
| **FRICTION DE JOINT** | **APPLIQUÉE** | coeff 0,01, max 1 N, static scale 1 (AnimatLab) — `_appliquer_friction` appelée dans le update avec le bras r_poulie (vérifié dans le code le 24 nov) |
| Gravité | absente | (commentée dans le code d'origine) |

## MUSCLES (identiques au modèle 3D — les valeurs AnimatLab)
| paramètre | FlxMuscle | ExtMuscle |
|---|---|---|
| max_active_tension | **400 N** | **300 N** |
| steepness | 150 | 150 |
| x_offset | −0,04 (−40 mV) | −0,04 |
| y_offset | −20 | −20 |
| L_rest | 0,34 m | 0,34 m |
| L_width | 0,12 m | 0,12 m |
| Kse | 1000 | 1000 |
| Kpe | 100 | 100 |
| B (dashpot) | 1 N·s/m | 1 N·s/m |
| **L initiale** | **0,33898 m** | **0,2725 m** |

La courbe force-longueur : parabole 1 − ((L−L_rest)/L_width)² — **différente
d'AnimatLab** (rampe 0,25→0,34 m puis plateau 82 %).

## NEURONES ET SENSEURS (identiques aux autres modèles)
- 52 paramètres ajustables (la convention dont_touch respectée)
- V_rest : −65 mV partout, **les 2 Alpha MN à −70 mV, les 2 PotMuscles à −60 mV**
- Alpha→PotMuscle : le seuil synaptique −60 mV (AnimatLab)
- Spindles Mileusnic : Ia/Ib/II à 100 pps
- Golgi en série, les I_set/I_go par le descending_commands

## Différences structurantes avec AnimatLab (à connaître)
1. **Le bras de levier constant 1 cm** vs les leviers 3D variables
   (10-14 mm bras tendu, 39-50 mm fléchi) — la géométrie squelettique
   est ABSENTE de ce modèle : la poulie n'a pas d'os ;
2. **Pas de friction de joint** (AnimatLab : 0,01/1 N/scale 1) ;
3. **La courbe force-longueur parabole** vs la rampe AnimatLab ;
4. **Les limites 0-130°** vs −15/+140°.

## Usage
C'est LE modèle pour les expériences de type robotique (le contrôle par
la coactivation avec un levier constant) et la référence de comparaison
avec les géométries. La famille de 812 graines (le DC2) est sa carte
comportementale initiale.
