# RAPPORT — Critères, conventions et structures du GEP Python
*Référence pour la suite — fusion des RAPPORT_critères_et_structures.md et
RAPPORT_organisation_et_conventions.md (le 26 nov 2026). Sera mis à jour à
chaque évolution.*

---

# PARTIE I — CRITÈRES ET STRUCTURES DE DONNÉES

## 1. Le critère de validité : err < 1 — et rien d'autre

- **err = varmse + coactP + otherP** (la convention du 26-27 oct) :
  - **CMA** : minimise **CMA_err** = mse_cible + toutes les pénalités
    (mse_cible = l'écart au template cible INVARIABLE 0°→60°) — JAMAIS err ;
  - **rGEP** : le critère de validité = **err < 1** (varmse + coactP + otherP,
    l'écart au template ADAPTÉ au mouvement produit) ;
- **varmse pur** : mse du template adapté HORS pénalités (le bug du 11 nov :
  dureeP/deriveP insérées avant → varmse négative — corrigé).
- Les autres conditions (start_angle=0 à t=5s, butées, stabilisation,
  co-activation) sont incluses dans err via les pénalités GEP.
- **Le seuil de fin de détection** : 0,1 °/s (le 12 nov — les stabilisations
  asymptotiques ~0,05 °/s sont maintenant détectées ; le début reste 0,01).
- **L'amplitude > 20° obligatoire** (les mouvements morts sinon — les leçons
  du Poulie_AnimatLab : les « valides » à ampl 0-10° sont des artefacts).

## 2. Structures de données (homogénéisées le 26 oct)

- **rGEP et CMA** : le même format {all_runs: [params, bhv, varmse, err,
  coactP, sim_nb], total_sims, ...} + le csv famille.
- **L'ancien résultat CMA converti** au nouveau format.
- **Le x0** : le format plat {52 params} ou {"params": {...}} acceptés ;
  le rGEP accepte aussi le multi {"seeds": [...]} et les résultats CMA
  ({"best": ...}).

## 3. Conventions de nommage des neurones

**Règle** : préfixe `Flx`/`Ext` (muscle contrôlé) + type.

| Suffixe | Signification | Exemples | Implémentation |
|---|---|---|---|
| **vide** | **AFFÉRENT** (relais organe→réseau) | `FlxIa`, `FlxIb` | sans spikes, Vm posé par le backend |
| **`Int`** | **INTERNEURONE** | `FlxIaInt`, `FlxIbInt` | NonSpikingNeuron (LIF) |

- **Tous** les neurones sont `NonSpikingNeuron` — **aucun spike** dans le
  réseau ; toutes les synapses sont `NonSpikingSynapse` (convention Daniel :
  pas de « neurones LIF à spikes »).
- Afférent **Ia** ← spindle : `Vm = 45×Ia − 65` (formule Mileusnic du
  spindle). Afférent **Ib** ← GTO : `Vm = −65 + Ib/5` (clampé [−65, +30]),
  même échelle que les neurones Golgi. **CORRIGÉ le 26 nov** (Daniel) :
  l'ancien −70 était faux — la règle AnimatLab du 13 nov : tous les
  neurones à −65 mV (sauf les MN alpha −70 et les PotMuscles −60).
- Afférents marqués `"status": "afferent"` dans le json (exclus de la boucle
  LIF standard, non pilotables : I_set/I_go = 0 dont_touch).
- Golgi : `Vm = −65 + Ib/5` (identique à l'afférent Ib — corrigé le 26 nov,
  l'ancien −70 était faux).
- **24 neurones** (20 classiques + 4 afférents), 34 synapses.
- Veq : excitatrices **0.0**, inhibitrices **−90.0** (20 EXC / 14 INH).
- Synapse croisée `FlxIbInt→ExtAlpha` **excitatrice (Veq=0) VOLONTAIRE**
  (true antagonists) — sa valeur doit rester raisonnable pour ne pas
  dépolariser l'ExtAlpha en post-mouvement.
- Vieilles graines (pré-migration) : noms `FlxIb*/ExtIb*` pour les
  interneurones — traduits automatiquement par `NAME_ALIASES`
  (gep_backend.set_params). Json pré-migration : `PyBackend(src,
  legacy_names=True)`.

## 4. Paramètres ajustables et bornes

- **22 stimulations** : 14 `I_set` (SET, St1 AnimatLab) + 8 GO (`_St2.CurrentOn`,
  St2 AnimatLab). Bornes réelles **[−20, +20] nA**.
- **30 g_max** de synapses. Bornes réelles **[0, 40]** en uS.
- Conversion x normalisé AnimatLab ↔ réel (vérifiée sur les données CMA_V2) :
  - stimulations : `real = (x − 0.5) × 40` nA (maxStim=2e-8 A)
  - SynAmp : `real = x × 50` (maxSynAmp=50, PAS 40)
- `get_adjustable_params()` lit les marqueurs `<param>_status:
  "adjustable"` de la section descending_commands du json.
- 4 synapses dont_touch : Alpha→PotMuscle ×2, Pn→PNPre ×2.

### 4.1 Les g_set/g_go des synapses : des reliques à NE PAS utiliser
Les V0 historiques contiennent pour les synapses afférentes (FlxIa_FlxAlpha,
FlxIa_FlxPn, ExtIa_ExtAlpha, ExtIa_ExtPn) des champs `g_set`, `g_go` et
leurs statuts `g_set_status`, `g_go_status` — hérités d'AnimatLab où une
synapse pouvait avoir une conductance différente pendant le SET et le GO.
**Dans le port Python, ces champs ne sont JAMAIS utilisés** : la section
`synapse/` du V0 ne définit que `Veq, g_max, V_thr, V_sat`, et le calcul
de simulation ne lit que ces 4 paramètres.
- **Nettoyé le 25 nov** (le PoulieHybride) : les 16 champs morts supprimés
  des V0.json, V0_passif.json et V0_afferents_adjustables.json.
- **Règle** : ne pas ajouter g_set/g_go dans les nouveaux V0 ; si un jour
  les conductances par phase sont nécessaires, c'est un développement
  à part (le backend ET le rGEP à modifier).

### 4.2 Ce qui DOIT être dont_touch vs adjustable dans les V0
**dont_touch (les invariants structurels)** :
- les I_set/I_go des **PotMuscles** (le seuil −60 mV du muscle : les toucher
  décale toute la courbe de tension) ;
- les I_set/I_go des **PNPre** ;
- les **I_go des MN alpha et des gammas** (le GO : fixé à 0/25 nA, le
  mouvement déclenché par le I_set) ;
- les **g_max de Pn→PNPre** (les 2 synapses dont_touch).

**adjustable (les paramètres du contrôle)** :
- les **I_set des MN alpha, PN, gammas, Int, Renshaws** ;
- les **I_go des PN, Int, Renshaws** ;
- les **g_max des synapses** (sauf les 4 dont_touch) ;
- **À PARTIR DU TEST 25 NOV** (le V0_afferents_adjustables.json) : les
  **I_set et les St2.CurrentOn des AFFÉRENTS** (FlxIa, ExtIa, FlxIb, ExtIb)
  + les **g_set/g_go des synapses afférentes** — levés pour tester si le
  verrouillage du domaine comportemental venait de ces verrous (l'audit
  c407eb7 : les dont_touch identiques PH/Geom3D ne peuvent pas expliquer
  la différence, mais ils limitaient le rGEP depuis que les afférents sont
  devenus des acteurs du contrôle — le fix du 12 nov).

**Le V0_passif** (l'imposition d'un mouvement pour mesurer la réponse des
afférences Ia) : **les mêmes statuts que le V0 actif** — les dont_touch
structurels y restent, les adjustable y restent (inutilisés en passif mais
cohérents).

### 4.3 Le nombre d'ajustables varie selon les V0 variants
- Le V0 standard : **52** ajustables ;
- Le V0_afferents_adjustables.json (le test du 25 nov) : **60** (+8 : les
  I_set et St2.CurrentOn des afférents — les g_set/g_go supprimés comme
  reliques) ;
- **ATTENTION** : les graines produites avec un V0 variant ont le nombre
  de params de CE V0 (60 ≠ 52) — les scripts avec le check `≠52`
  (run_x0.py, explore_x0.py) les refuseront (le check à adapter si besoin).

## 5. Scripts courants (Architecture_GEP_python/Scripts/)

- `gep_backend.py` : le chargement du V0, les 52+ ajustables, la simulation
  REFERENCE ;
- `jit_backend.py` : le noyau numba (les 3 mécaniques : poulie flag 0,
  geometrique 2D flag 1, geometrique3d flag 2) — le gain ~100× ;
- `rgep_python.py` : le rGEP multi-graines (le Pool unique, le cache
  backend, les optimisations du 19-20 nov) ;
- `cmaes_python.py` : le CMA-ES (le param_bounds, les bornes [-20,20] /
  [0,40]) ;
- `run_x0.py` : le rejouage d'un x0 avec la sélection des 27 traces
  (les 12 groupes, le dialog, l'affichage par os.startfile) ;
- `explore_x0.py` : l'explorateur interactif (l'édition des params, le RUN) ;
- `creer_seeds.py` : la création des fichiers seeds_ (les x0 cochables, le
  nom et l'origine éditables — le dialog du 25 nov) ;
- `carte_comportements_param.py` : la carte des comportements paramétrable
  (le result.json en entrée, les modes scatter/densite/les2) ;
- `explore_traj.py`, `run_behaviour.py` : le rejeu avec les 24 traces ;
- `rampes_gamma.py` : les tests des afférences (les rampes Ia/Ib).

## 6. Organisation des répertoires (modèle auto-contenu)

```
Architecture_GEP_python/
├── Scripts/                     ← scripts python courants + _vNN
│   └── json/                    ← json anciens uniquement
└── Simulations/
    ├── mod52par_with_Ia_Ib/     ← MODÈLE COURANT
    │   ├── json/V0.json         ← le modèle vit dans son répertoire
    │   ├── _model_description.txt
    │   └── GEP/
    │       ├── CMAes_VN/        ← essais CMA (un dossier par essai)
    │       ├── seeds_NN/        ← graines + README (provenance) — NN = numéro
    │       │                      croissant à partir de 00 (seeds00, seeds01…)
    │       ├── rGEP_seedsNN_errthrXX_spanY_<n>ext/  ← runs rGEP (le nom complet
    │       │                      ci-dessous)
    │       └── <run>_family.csv, GEPChart<NN>.csv/png
    ├── mod52par_complet_v0/     ← modèle précédent (pré-afférents)
    └── model_0/                 ← exemple d'origine
Scripts_for_animatLab/           ← version AnimatLab (GUI, optimization,
                                   tool_box, class_*, Functions/, modèles)
```

- **Un modèle = un répertoire auto-contenu** (json + description + résultats).
- Lancement VM : `schtasks /Create ... /TN <nom> /TR "<bat>"` puis
  `/Run` — jamais de process dans la session SSH.
- VM PAS encore alignée sur ce layout (C:\GEP_python plat + Scripts\ partiel) ;
  le modèle with_Ia_Ib y est sous `C:\GEP_python\Simulations\mod52par_with_Ia_Ib\`.

### 6.1 Les répertoires de graines : seeds_NN (numéro croissant dès 00)
- **Chaque lot de graines utilisé pour un rGEP vit dans un sous-répertoire
  `GEP/seeds_NN/`** — NN = numéro croissant à partir de 00, dans l'ordre
  de création (seeds00, seeds01, seeds02…).
- **Le répertoire contient** : le(s) fichier(s) json des graines
  **+ un fichier texte (README) indiquant l'origine de la ou des graines**
  (le x0 parent, le run, la date, l'err).
- **Avant de lancer un rGEP** : créer le sous-répertoire seeds_NN suivant
  (compter les seeds_ existants), y placer les graines + le README.
- **Le script `creer_seeds.py`** : crée le json multi + le README à partir
  des x0_*.json cochables (le dialog : le répertoire source, le nom du
  fichier seeds, l'origine éditable).

### 6.2 Nomenclature des répertoires de rGEP — le nom complet
**`rGEP_seedsNN_errthr<T>_span<S>_<n>ext`** — les 4 informations :
- `seedsNN` : le répertoire de graines utilisé (la provenance) ;
- `errthr<T>` : le seuil de validité du rGEP (ex : errthr1, errthr20) ;
- `span<S>` : le span d'exploration (ex : span1, span05, span05 = 0,5) ;
- `<n>ext` : le nombre d'expansions (ex : 1000ext, 300ext).

Exemples :
```
rGEP_seed02_errthr1_span1_1000ext          (le cas cité par Daniel)
rGEP_seeds02_errthr20_span10_1000ext       (le S1 de la cascade)
rGEP_seeds02_errthr1_span05_1000ext        (le span 0,5)
```
- **L'ancienne nomenclature** (GEP_seedsN_spanS_errXX, rGEP_1000_span05_…) :
  à renommer au prochain contact du répertoire ; les json internes gardent
  leurs noms d'origine.
- **Le nombre d'extends DOIT figurer** : deux rGEP identiques en span/errthr
  mais de longueurs différentes ne sont pas comparables.

### 6.3 Les fichiers de graines : le format multi
`{"seeds": [params, ...], "source": "..."}` — le rGEP accepte aussi le
format plat (un seul dict 52 params) et les résultats CMA ({"best": ...}).
Le champ "source" est fortement recommandé (la provenance dans le json lui-même).

### 6.4 Les fichiers résultats d'un rGEP ou d'un CMAes (Daniel 30 nov)
Après un rGEP ou un CMAes, **deux fichiers** sont sauvés dans le répertoire
`rGEP_...` / `CMAes_...` :
- **`<nom_du_répertoire>_result.json`**
- **`<nom_du_répertoire>_result.csv`**

Le nom des deux fichiers reprend **le nom du répertoire (sans le chemin)** +
`_result.json` / `_result.csv`. Exemples :
```
rGEP_seeds03_spanSensAdapt1_err1_500ext/
    rGEP_seeds03_spanSensAdapt1_err1_500ext_result.json
    rGEP_seeds03_spanSensAdapt1_err1_500ext_result.csv
```
**Pourquoi** : le nom du répertoire apparaît dans le titre du graphe, et un
fichier copié reste identifiable par son nom (la provenance toujours visible).

**Les colonnes du `_result.csv`** (Daniel 1er déc) :
1. `num` : le N° de ligne (1 à N) ;
2. `sim_nb` : le N° de simulation (la référence au json) ;
3. les métriques : `endangle, amplitude, max_speed, duration, endMvt2T,
   varmse, coactP, otherP, err, mse_cible` ;
4. **toutes les valeurs des paramètres** de la sim (une colonne par
   paramètre, triées alphabétiquement) — le csv est AUTONOME : chaque ligne
   permet de rejouer le comportement sans relire le json.

## 7. Mécanismes physiologiques établis (explore_valides, 20-25 oct)

Les mécanismes validés par l'exploration des familles (les détails dans les
BILAN des répertoires GEP) :
- **Le démarrage du mouvement est contrôlé par FlxIb** (le Daniel, le 13 nov)
- **Pas de fin de GO** : l'arrêt vient de la diminution du retour FlxIa
  (le spindle déchargé par le raccourcissement) qui fait retomber le
  FlxAlpha sous le seuil
- **Le frein extenseur** : ExtIa → ExtPN → ExtAlpha (le fix triceps du
  13 nov : le triceps S'ALLONGE en flexion)
- **La friction de joint** (AnimatLab : coeff 0,01, max 1 N) élimine les
  dérives lentes — appliquée dans les 3 mécaniques

## 8. État des graines (mise à jour au 24-26 nov)

**Les 10 mécanismes du Daniel sur le PoulieHybride** (toutes valides, le
sweep du 24 nov) — la progression des interneurones impliqués (sauf les
Renshaws) :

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

**Les 3 familles des 3 modèles** (la comparaison, voir le
POINT_DE_SITUATION_24nov2026.md) :
| modèle | la famille | le répertoire |
|---|---|---|
| Geom3D_AnimatLab | 2846 valides, 28,6-114,7° | **OUVERT** |
| Poulie_AnimatLab | 240+509+242, ~101,1° | verrouillé |
| PoulieHybride | 599, 74,4-74,7° | verrouillé |

**La dégénérescence du modèle à poulie** (le 26 nov) : 590 jeux de
paramètres uniques → **16 comportements identiques** (487 → 38,11°/202,7°/s
exactement) : le levier constant rend le réseau insensible aux paramètres
individuels. **Le Geom3D reste LE modèle de l'exploration comportementale.**

---

# PARTIE II — ORGANISATION DU DÉPÔT ET CONVENTIONS

## I.1 Organisation actuelle des répertoires

(La même arborescence que le §6 de la PARTIE I — le modèle auto-contenu,
les GEP/seeds_NN, les rGEP_seedsNN_errthrT_spanS_next.)

Les répertoires modèles actuels (le 26 nov) :
| modèle | les courbes | la mécanique | la famille | le rôle |
|---|---|---|---|---|
| **Geom3D_AnimatLab** | les params AnimatLab | **la géométrie 3D exacte** | 2846 | **LE PRINCIPAL** |
| **Poulie_AnimatLab** | les courbes AnimatLab exactes | la poulie 1 cm | 240+509+242 | la référence robotique exacte |
| **PoulieHybride** | les courbes anciennes | la poulie 1 cm | 599 | le bras robotique historique |
| les autres (mod52IaIbNew*, Geom1-10mm*, withTau*) | — | — | archivées | les étapes du projet |

## I.2 Conventions de nommage des neurones

(La même que le §3 de la PARTIE I — les préfixes Flx/Ext, les suffixes
vide/Int, les Vm des afférents corrigés à −65.)

## I.3 Scripts utiles pour la suite

### CMA-ES (52+ ajustables) sur le modèle courant
```
python cmaes_python.py --model "<V0.json>" --nb-runs 2000 --sigma 0.02 \
  --pop 24 --workers 24 --jit --out "<DIR>/cmaes_result.json" --x0 "<x0.json>"
```
⚠️ **TOUTE fonction qui lance un sous-script doit passer `--model`** —
sinon le DEFAULT_MODEL (l'ancien mod52par_with_Ia_Ib) est utilisé
silencieusement (les bugs des launch_rGEP/CMAesNB/CMAesB corrigés le 26 nov).

### rGEP multi-graines (diversité des stratégies)
```
python rgep_python.py --model "<V0.json>" --x0 "<seeds.json>" \
  --err-thr 1 --span 0.5 --nb-extend 1000 --workers 24 --rate 1000 \
  --jit --out "<DIR>/rgep_result.json"
```
- `--x0` accepte : {"seeds":[...]} (multi-graines) | un dict | un résultat
  CMA ({"best": ...}) ;
- le span S → la perturbation **±S/200 de la plage** de chaque variable
  (span 1 = ±0,5 % — PAS ±50 % ! ; voir la dégénérescence, §8) ;
- le Pool unique + le cache backend (les optimisations du 19-20 nov).

### Rejouer un comportement et produire GEPChart<NN>.csv/png (24 traces)
```
python run_x0.py --model "<V0.json>" --x0 "<x0.json>" --jit \
  --groupes "MN alpha,PN,Spindles Ia"     # ou --traces "..." ou --dialog
```
- la sélection persistante, les 27 traces, l'affichage par os.startfile
  (le PNG dans le visualiseur Windows — la solution définitive du 25 nov).

### Extraire la meilleure graine d'un résultat
```python
d = json.load(open(result_json))
best = min(d["all_runs"], key=lambda r: r["err"])
json.dump(best["params"], open("x0_best.json", "w"), indent=1)
```

---

*Fin du RAPPORT_Criteres_conventions_structures.md — la référence unique
pour la suite.*

## I.4 Les machines de travail et le flux de déploiement (1er déc)

**Trois environnements, un flux obligatoire** :

| machine | le chemin | le rôle |
|---|---|---|
| **Gitea** | `dcattaert/GEP` | la source unique (les commits) |
| **le PC de Daniel** (la station de travail) | `C:\Labo\Simulations\_Py3_Simuls\GEP\GEP_Tout_Python_DC\` | **le travail quotidien** : Spyder, les rejeux `explore_traj`/`run_x0`, les analyses — alimenté par copie manuelle depuis git |
| **la VM DELL** (Hyper-V) | `C:\GEP_python\` | **l'exécution des campagnes** (les rGEP/CMA 24 workers) — déployé par Hermes, les md5 vérifiés (2 emplacements : `Scripts\` et `Architecture_GEP_python\Scripts\`) |

**⚠️ LA RÈGLE CRITIQUE (le 1er déc)** : tout déploiement d'un script modifié
doit couvrir **LE PC ET LA VM** — jamais la VM seule. Le 1er déc : le verrou
Vortex déployé sur la VM seule ; les rejeux de Daniel depuis son PC (l'arbre
Labo avec un `jit_backend.py` ancien sans le verrou) montraient des dérives
fortes sur les runs friction_vortex, alors que les mêmes jeux rejoués avec le
backend à jour étaient parfaits (dérive 0,0000).

**La vérification avant tout diagnostic de rejet** : comparer les md5 des
scripts entre les machines (`certutil -hashfile <fichier> MD5` côté Windows).
Les scripts sensibles (le comportement des sims) : `jit_backend.py`,
`gep_backend.py`, `rgep_python.py`, `cmaes_python.py`, `explore_traj.py`,
`run_x0.py`, `explore_x0.py`.

**Le piège du modèle du dialog** : le `launch_python_GEP_v3.py` fixe `MODEL`
au démarrage (le dialog « Select model directory ») — tout rejeu utilise CE
modèle-là, pas celui du run. Depuis le 1er déc, `explore_traj.charge_run`
déduit le V0 du chemin du result.json (`model=None` le défaut) : le rejeu
utilise toujours le modèle du run. Pour les autres outils, vérifier le
`meta['model']` ou le chemin passé.