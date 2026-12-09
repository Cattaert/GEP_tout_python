# POINT DE SITUATION DU PROJET GEP — 24 novembre 2026
*Référence pour la suite — Daniel Cattaert / Hermes. Sera mis à jour à chaque étape majeure.*

---

## 1. LES MODÈLES — l'état, les familles, les rôles

### 1.1 mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab — LE MODÈLE PRINCIPAL
**La géométrie 3D exacte d'AnimatLab** (les insertions/origines 3D hors axe,
les leviers variables 10-50 mm, la masse 0,802 kg, l'inertie 0,0426).
- **Les courbes de force** : les params AnimatLab (mat 400/300 N, L_rest 0,34, Lw 0,12)
- **La famille : 2846 valides uniques** (28,6-114,7°, 110-252°/s, 0,53-0,80 s)
  — la fusion des runs DC3/DC4/fin2/fin3, les extinctions gérées
- **LE RÔLE : le modèle comportemental principal** — le seul au répertoire
  ouvert (voir §2.1)
- Les 50 meilleures graines : `GEP/rGEP_1seedDC3_2000exp_span05/`

### 1.2 mod52_Ia_G5_pm5_Tau83_Poulie_AnimatLab — LE MODÈLE ROBOTIQUE AUX COURBES ANIMATLAB
**La mécanique poulie 1 cm** + les courbes de force AnimatLab exactes
(StimTension : pente 100, centre −20 mV, offset −4,5 N ; L_rest 0,385,
Lw 0,14/0,35 — le triceps peu sensible à la longueur).
- **Le fix baseline** : y_offset −7,2 N (l'annulation exacte au Vm −60 mV
  des PotMuscles — les 2 N parasites à t=0 éliminés, Daniel 24 nov)
- **Les familles** : 240 valides (le rGEP span 0,1 base5DC, 97-101,5°) +
  509 (S2) + 242 (S3) — **TOUTES ~101,1°**
- **LE RÔLE : la référence robotique aux courbes exactes** — et la preuve
  du verrouillage (§2.2)

### 1.3 mod52_Ia_G5_pm5_Tau83_PoulieHybride — LE BRAS ROBOTIQUE (les courbes anciennes)
**La mécanique poulie 1 cm** + les courbes anciennes (steep 150, centre
−40 mV, y_offset −20 N, L_rest 0,34, Lw 0,12).
- **La famille : 599 valides uniques** (47 899 sims, les 3 runs) —
  **TOUTES 74,4-74,7°** : le deuxième attracteur
- **La friction de joint : APPLIQUÉE** (la correction de la doc du 24 nov)
- **LE RÔLE : le modèle robotique historique** — la comparaison des courbes

### 1.4 Les modèles archivés (les étapes du projet)
- `mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63_TfixVrest65Friction` : le modèle
  2D géométrique (la lignée principale avant le 3D — les 1387→33608
  valides de la grande cartographie)
- `mod52_Ia_G5_pm5_Tau83_Geom10mm_Aff-63` (pré-fix triceps),
  `_Tfix`, `_TfixVrest65` : les étapes des correctifs
- `Poulie10mm_Aff-63`, `Geom1mm/5mm/10mm_Aff-63` : les variantes anciennes
- **Tous conservés avec leurs familles pour l'historique.**

---

## 2. LES DÉCOUVERTES FONDAMENTALES — la science établie

### 2.1 LA GÉOMÉTRIE VARIABLE OUVRE LE RÉPERTOIRE — la leçon centrale
**Prouvée par deux expériences indépendantes (les 47 899 + 23 759 sims)** :
- **La poulie (le levier constant 1 cm)** : l'angle final VERROUILLÉ —
  le PoulieHybride : 599 valides toutes 74,4-74,7° ; le Poulie_AnimatLab :
  242 valides toutes 101,1°. Les perturbations massives (le span 0,5-10)
  ne déplacent PAS l'angle final.
- **La géométrie 3D (les leviers variables)** : le même réseau couvre
  28,6-114,7° — les paramètres modulent le mouvement final.
- **La mécanique** : l'angle final à la poulie est fixé par les SEUILS
  (les I_set), les L_rest et les centres des sigmoïdes — pas par les
  gains (les g_max ne changent que la dynamique d'approche).

### 2.2 LE COMPORTEMENT ATTRACTEUR
Le span 10 (±1000 %) autour d'une graine : **406 graines valides TOUTES
à la même amplitude** (101,1° le PA, 74,5° le PH) — les paramètres
changents massivement, le mouvement reste : **les bassins sont profonds**.
→ Les rGEP spans restreints densifient un bassin ; les nouvelles
AMPLITUDES exigent des graines manuelles dans d'autres bassins.

### 2.3 LES COURBES DE FORCE DÉTERMINENT LA PLAGE COMPORTEMENTALE
**À mécanique poulie identique** : les courbes anciennes → la famille
~74,5° (le PoulieHybride) ; les courbes AnimatLab → ~101,1° (le PA).
**Les courbes de force déplacent l'angle d'équilibre** — le port des
courbes exactes au Geom3D changera la plage accessible.

### 2.4 LA FRICTION DE JOINT : appliquée dans les TROIS mécaniques
La ligne 95 (la poulie), 252 (le 2D geom), 392 (le 3D) — `_appliquer_friction`
appelée partout (le coeff 0,01, le max 1 N, le scale 1). La doc du
PoulieHybride corrigée le 24 nov (elle disait le contraire).

### 2.5 LE FREIN EXTENSEUR : le L_width AnimatLab (0,35) est peut-être la clé
Le rapport L_rest/L_width : 2,75 (le biceps AnimatLab, ~notre 2,83) mais
**1,1 (le triceps AnimatLab)** vs notre 2,83 — le triceps AnimatLab est
PEU sensible à la longueur → le frein constant. Notre triceps module trop.
**À tester au Geom3D : le L_width 0,35 sur l'ExtMuscle.**

### 2.6 LA BASELINE DE TENSION : le y_offset doit annuler le repos
Les PotMuscles au repos à −60 mV + le centre −20 mV → la sigmoïde donne
7,19 N spontanés : **le y_offset doit être ≤ −7,2 N** (le fix du 24 nov).
La règle générale : y_offset ≤ −(la force au V_rest du PotMuscle).

### 2.7 LES RENSHAWS : exclus volontairement des graines
Les boucles Renshaw (l'inhibition récursive) : instables dans les essais
du Daniel. **Toutes les graines à venir : les Renshaws à leur état
par défaut** (sauf décision contraire).

---

## 3. LES INFRASTRUCTURES ET LES OUTILS

### 3.1 Le jit_backend.py — les 3 mécaniques
- **Le flag mech[15]** : 0 = poulie, 1 = geometrique 2D, **2 = geometrique3d**
- **La géométrie 3D** (le commit 8cabacb-ère) : les vecteurs au coude,
  la rotation axe X, les leviers exacts, le dLt par différence centrale
- **VALIDÉ vs REFERENCE à 2,5 % près** (le 19 nov)

### 3.2 rgep_python.py — les 3 optimisations (le commit a7c4dc1 + 7a1b08d)
1. **Le Pool unique** (l'ancien : recréé à chaque extension = ~90 s de
   spawn Windows × 300 ext !) ;
2. **Le cache backend par worker** (`_backend_cache` : le PyBackend ~8-9 s
   économisés par job) — **validé A→B→A identique** ;
3. **L'évaluation initiale par lots de 100** (la progression visible).
**Le rythme mesuré : ~0,3-0,46 s/sim effectif (les 24 workers, la RAM 40 Go).**

### 3.3 run_x0.py — la sélection des traces (le commit 7420176 + la chaîne)
- **Les 27 traces des 12 groupes** sélectionnables : le dialog (le wait_window),
  `--groupes`, `--traces` ;
- **La sélection persistante** (`_SEL_MEMOIRE`) ;
- **L'affichage par os.startfile** (le PNG dans le visualiseur Windows —
  les 4 tentatives Tk matplotlib abandonnées : le conflit des boucles) ;
- **Le courbe() complet** : les sections vm_all/ia/ib/muscles (le KeyError fixé) ;
- **Le backend Agg permanent** : le PNG toujours, jamais les fenêtres Tk.

### 3.4 Les pilotes de cascade
- `cascade_rgep.py` : les 6 étages enchaînés (le S1 → S6), le NB_PER configurable
- `cascade_reprise.py` : la reprise S1 (les 802 ext) + les S2-S6
- `cascade_S2S6.py` (l'autre session) : le S2-S6 seul
- **Le pattern** : chaque étage : le json périodique → la reprise par les
  seeds du partiel (le rodé 5 fois)

### 3.5 Le déploiement DELL (la station de travail)
- **Pas de git sur la DELL** : la copie manuelle via le scp/zip
- **Les 2 emplacements** : `C:\GEP_python\Scripts\` et
  `C:\GEP_python\Architecture_GEP_python\Scripts\` — **les deux à mettre à jour** !
- **L'Expand-Archive ne remplace pas les fichiers** : le scp direct + les md5
- La RAM : **40 Go** (le 24 nov, était 16) — les 12-24 workers OK

---

## 4. LES BUGS CORRIGÉS — l'historique et les leçons

| # | le bug | la cause | le fix | le commit |
|---|---|---|---|---|
| 1 | **Le JIT simulait en poulie sur le 3D** | `mecanique == "geometrique"` ne couvrait pas "geometrique3d" | la branche 3D dans le kernel + le flag 2.0 | 8186def/5282c47 |
| 2 | **Les 812 du DC2 invalides** | le conséquence du bug 1 (les courbes anciennes + la poulie) | la lignée reprise sur le vrai 3D (la base3DC) | 431e934 |
| 3 | **Le Pool recréé à chaque extension** | le `with Pool` dans la boucle (depuis e5b4d11, le 19 oct !) | le Pool unique + le close final | a7c4dc1 |
| 4 | **La saturation mémoire à 12 workers** | la RAM dynamique Hyper-V (le ballooning) | **les 40 Go statiques** (le Daniel) + les 8-24 workers | — |
| 5 | **Les extinctions mystères** | **la mise en veille auto de la VM** (le powercfg ne la réglait pas) | la veille désactivée + le réglage du Daniel + le cron de reprise | — |
| 6 | **Les déclencheurs schtasks refusés** | l'horloge VM dérivée (le -9 h) + les sessions | les /SD/ST selon l'heure VM + **/RU hermes /RP** (le run sans session console) | — |
| 7 | **Le vmax=0 dans explore_x0 (la DELL)** | le gep_metrics.py ancien (avant le 12 nov) | le déploiement direct (la DELL n'a pas git) | 617b80b |
| 8 | **Les 2 N parasites à t=0** | le V_rest PotMuscle −60 + le centre −20 mV → 7,19 N spontanés | **y_offset −7,2 N** (l'annulation exacte) | 7025ea7 |
| 9 | **Le blocage du dialog Tk** | le d.destroy() ne quitte pas le mainloop de la root cachée | **rac.quit()** puis **wait_window** (le définitif) | 99fbff4/7420176 |
| 10 | **Les panneaux vides avec les traces hors défaut** | les groupes = les 5 de base filtrés | **les groupes déduits des traces cochées** | 6017a80 |
| 11 | **Le KeyError Ia/Ib/GTO** | le courbe() ne lisait que vm_all/muscles | le mapping complet des 27 traces | 6017a80 |
| 12 | **Les fenêtres fantômes au x0 suivant** | les figures accumulées peintes par la boucle Tk du dialog | **plt.close(fig)** + **os.startfile** (le PNG au visualiseur) | 1077e21 |
| 13 | **La fusion avec 575 doublons** | le dedup par sim_nb (les sim_nb se répètent entre les runs) | **l'union par params uniques** (le meilleur err) | cbe5948 |
| 14 | **Les graines non-reproductibles entre les runs** (5/220, 12/406) | les sims différentes entre les exécutions (les seeds np.random ?) | **À INVESTIGUER** (le BILAN_S1_reprise_v5.md) | — |

---

## 5. L'ÉTAT DES DONNÉES — les fichiers et les emplacements

### 5.1 Sur Gitea (dcattaert/GEP, la branche main)
- `Architecture_GEP_python/Simulations/mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab/GEP/rGEP_1seedDC3_2000exp_span05/` — **les 2846 valides** (la fusion corrigée + la carte)
- `Architecture_GEP_python/Simulations/mod52_Ia_G5_pm5_Tau83_Poulie_AnimatLab/GEP/rGEP_1seedDC5_300exp_span01/` — **les 240 valides** + la carte
- `Architecture_GEP_python/Simulations/mod52_Ia_G5_pm5_Tau83_PoulieHybride/GEP/rGEP_1seedDC7_1000exp_span05/` — **les 599 valides** + la carte du point unique
- `Architecture_GEP_python/Simulations/mod52_Ia_G5_pm5_Tau83_Poulie_AnimatLab/GEP/cascade_S2_span50_thr150.json` + `cascade_S3_span20_thr100.json` — les étages S2/S3
- `Documentation/` : la check-list, la géométrie aproj, le PoulieHybride, l'état 3D du 16 nov

### 5.2 Sur la VM DELL (C:\GEP_python)
- Les 3 modèles + les json V0 (les md5 vérifiés)
- **Les Scripts à jour** (le md5 3a6850c0 vérifié sur les 2 emplacements)
- Les json cascade_S1/S2/S3 (les résultats des étages)
- **La mémoire : 8 Go disponibles** (le compteur fiable) — les 12-24 workers OK

### 5.3 Les graines du Daniel (les 10 mécanismes, le PoulieHybride)
**TOUTES VALIDES sur le PoulieHybride** (le sweep du 24 nov) :
| graine | err | ampl | vmax | T_f/T_e |
|---|---|---|---|---|
| base8DC | 0,047 | 38,1° | 202,7 | 120/97 |
| base9DC | 0,107 | 41,4° | 217,6 | 129/99 |
| base10DC | 0,050 | 50,5° | 260,8 | 155/107 |
| base11DC | 0,060 | 65,6° | 327,9 | 190/119 |
| **base7DC** | **0,035** 🏆 | 74,7° | 259,4 | 99/82 |
| base12DC | 0,083 | 79,7° | 387,3 | 216/128 |
| base13DC | 0,065 | 91,0° | 388,5 | 216/129 |
| base15DC | 0,064 | 91,4° | 390,1 | 219/129 |
| **base16DC** | **0,040** | 93,3° | 265,1 | 158/84 (tous les Int !) |
| base14DC | 0,225 | 89,4° | 389,0 | 218/129 |

**Les groupes de mécanismes** : les 4 premières (les forces douces, ~0,33 s),
les 5-11 (les forces croissantes), les 12-15 (les forces fortes ~0,41 s),
la 16 (tous les Int, la durée 0,62 s).

---

## 6. LES PISTES POUR LA SUITE

### 6.1 La cascade sur le Geom3D (la priorité si le but = le répertoire)
Les 6 étages sur les 2846 valides — **le pilote à adapter** (le modèle + la
base7DC ? non : les seeds_2846...) — **l'ETA : ~15-18 h avec les 24 workers**.

### 6.2 Le port des courbes de force AnimatLab au Geom3D
**La dernière pièce de la fidélisation** : les L_rest/L_width AnimatLab
(0,385/0,14-0,35) + le StimTension (100/−0,02/−4,5) — **mais ATTENTION :
l'expérience du PA suggère que les courbes déplacent l'angle d'équilibre**
(la famille 101,1° vs 74,5°) — à faire AVEC la recalibration attendue.

### 6.3 Le test du L_width 0,35 sur l'ExtMuscle du Geom3D
**La clé du frein constant** (la leçon 2.5) — un seul paramètre à changer,
le test : le comportement du frein sur la graine base7DC.

### 6.4 La non-reproductibilité des graines entre les runs (le BILAN_S1_reprise_v5.md)
**5/220 puis 12/406 graines non-reproduites** — les seeds np.random non-fixées ?
**À investiguer** (la reproductibilité critique pour la science).

### 6.5 Les 10 graines du Daniel : la validation croisée sur le Geom3D
**Les 10 mécanismes testés sur le modèle 3D** : quels errs ? — **la cartographie
de la transférabilité des stratégies entre les mécaniques**.

---

## 7. LA RÉFÉRENCE TECHNIQUE

### 7.1 La VM DELL (192.168.0.120, DESKTOP-M02FJ5G)
- **40 Go RAM statiques** (le 24 nov — le ballooning tué), les 12 vCPUs (les 24 threads)
- **L'horloge : −9 h sur le réel** (le W32Time arrêté) — les schtasks : les /SD/ST selon l'heure VM
- **La mise en veille** : désactivée (le powercfg + le réglage du Daniel) — **mais vérifier après chaque boot**
- **L'accès** : `sshpass -e ssh hermes@192.168.0.120` (SSHPASS='hermes@IAmanager')
- **Pas de git** : le déploiement par le scp direct + les md5 vérifiés
- **Les 2 emplacements des scripts** : `C:\GEP_python\Scripts\` ET
  `C:\GEP_python\Architecture_GEP_python\Scripts\` — **les deux à mettre à jour !**
- **Le lancement des runs qui survivent à la déconnexion** : **schtasks /RU hermes /RP "hermes@IAmanager"** (le ssh tue ses enfants sinon !)
- **La mémoire** : le compteur fiable = `Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory AvailableMBytes` (le FreePhysicalMemory WMI exclut le standby)

### 7.2 Les commandes de déploiement type
```
# le fichier script
sshpass -e scp -q <local> 'hermes@192.168.0.120:C:/GEP_python/Scripts/<f>'
# la tache planifiee qui survit
sshpass -e ssh ... 'schtasks /Create /F /TN <NOM> /TR C:\GEP_python\<f.bat> /SC ONCE /SD <date VM> /ST <heure VM+2min> /RU hermes /RP "hermes@IAmanager"'
sshpass -e ssh ... 'schtasks /Run /TN <NOM>'
# la verification md5
sshpass -e ssh ... 'cmd /c "certutil -hashfile <f> MD5"' | grep -iv 'certutil\|hash'
```

### 7.3 Les pièges récurrents
- **Les fichiers json des x0 : les 52 params** (le format plat ou {"params": ...})
- **Les graines non-transplantables entre les mécaniques** (la leçon du Poulie10mm et du DC2)
- **Les spans : 0,1 = ±10 %, 0,5 = ±50 %, 10 = ±1000 %**
- **L'err = varmse + coactP + otherP** ; la validité : err < 1 ; **l'amplitude > 20° obligatoire** (les morts sinon)
- **Le rate 1000** : les durées à la ms (la demande Daniel du 12 nov)
- **Les 12 workers minimum pour le pace optimal ; les 24 : le +10 % avec la RAM 40 Go**

---

## 8. LES DATES CLÉS DE LA SEMAINE
| date | les événements |
|---|---|
| 16 nov | La géométrie aproj extraite + le Geom3D créé + le fix triceps + le PH7 tué (le bug poulie découvert le 17) |
| 17 nov | Le V_rest fix + la base7DC validée (0,035) + le PH7 1000 ext lancé + les 2 N baseline fixés |
| 18 nov | Les 10 graines reçues + le dt 50 testé (rejeté) + le RAM 32-40 Go décidé |
| 19 nov | Le Pool unique + le cache backend + les extinctions mystères (le sleep découvert le 24) |
| 20 nov | La RAM 40 Go installée + le DC4 mort + le fin4 préparé |
| 21 nov | La base7DC validée à nouveau + le PH7 fini + la comparaison des courbes |
| 23 nov | La fusion des lignes git + le run_x0 avec la sélection des traces + le crash recovery complet |
| 24 nov | **L'audit santé + les tests de parallélisme + LE BILAN PoulieHybride (les 599, l'angle verrouillé) + le S2S6 tué + ce document** |
