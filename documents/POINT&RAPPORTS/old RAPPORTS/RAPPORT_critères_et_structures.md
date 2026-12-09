# POINT DE RÉFÉRENCE — Critères de validité, structures de données, conventions

*Établi le 26 octobre 2026 avec Daniel. Document de référence pour la suite du
projet GEP python (mod52par). Il fait foi en cas de doute.*

---

## 1. Le critère de validité : err < 1 — et rien d'autre

**Un comportement est VALIDE si et seulement si `err < 1`.**

```
err = varmse + coactP + otherP
```

- **varmse** : mse du mouvement par rapport à SON PROPRE template adapté
  (estimé par getbehavElts selon amplitude, durée, vitesse max réellement
  produites). Il ne teste que la **dynamique minimum jerk** du mouvement.
- **coactP** : pénalité de co-activation des MN alpha (2 fenêtres GEP :
  fin du SET [startEQM, endPos1] et dernière seconde [endPos−1s, endPos]),
  poids xCoactPenality1/2 = 100/100 dans le CMA/rGEP.
- **otherP** : les autres pénalités GEP — start_angle (le mouvement doit
  partir de **0° à t=5 s**, pénalité `start_angleP = 10×|startangle −
  startangle_tmpl|`), butées (max_endangle 115°, min_endangle 10°),
  max_endMN_pot, slowMvtP, oscillations.

**Point corrigé le 26 oct (Daniel)** : la varmse ne concerne QUE la dynamique
minimum jerk. Un comportement avec varmse<1 mais qui ne part pas de
start_angle=0, ou avec co-activation, ou avec butée, n'est **pas valide**.
Ne JAMAIS compter un comportement comme « graine » sur la seule varmse.
(Exemple : les 53 runs varmse<1 du CMA graine305 ont min err=7.39 — aucune
graine err<1 à ce jour.)

**Paramètres temporels du run** (gep_metrics.GEP_PARAMS) :
- rate = 100 Hz, dt simulation = 10 µs, durée totale 10 s
- SET (préparatoire) : [0, 5] s — le bras doit être à start_angle=0 à t=5 s
- GO : à t=5 s → flexion sur [5, 6.5] s (endMvt2=6.49)
- fenêtre EQM/template : [startEQM=3, endEQM=10] s

**Tolérances rGEP** (stratégie de Daniel) : dégressive 30 → 20 → 15 → 10 →
5 → 2 → 1. On ne lance un rGEP `err<thr` QUE si des graines avec `err<thr`
existent déjà (règle du 19 oct : inutile sinon).

---

## 2. Structures de données (homogénéisées le 26 oct)

### 2.1 Fichier json de résultat (CMA **et** rGEP — même structure)

```json
{
  "all_runs": [                         // TOUS les runs évalués (clé unifiée)
    {"params": {...52 valeurs réelles...},
     "bhv": {"startangle": ..., "endangle": ..., "amplitude": ...,
              "max_speed": ..., "duration": ..., "endMvt2T": ...,
              "oscil1": ..., "oscil2": ..., "ok": ...},
     "varmse": ..., "err": ..., "mse": ..., "coactP": ...,
     "sim_nb": N},
    ...
  ],
  "total_sims": N,
  "duration_s": ...,
  "sigma": ..., "popsize": ...,
  "x0": "description de la source",
  "param_names": [...],                 // (CMA)
  "diagnostic_final": {...}             // (facultatif, explore_valides)
}
```

- Clé **`all_runs`** (anciennement `family` dans le rGEP — migré le 26 oct).
- **`num` d'un run = son index dans `all_runs`** (0-based).
- Pour le rGEP, `all_runs` = la famille tolérée (seuls les err<thr sont
  ajoutés, + les seeds forcés).
- Pour le CMA, `all_runs` = tous les runs évalués (aucun filtre).
- Ancien format CMA (`valid_runs` sans params) : converti ; params complets
  absents — seul `xnorm` et `best_params.json` disponibles.

### 2.2 Fichier csv famille (CMA **et** rGEP — même structure)

`<préfixe>_family.csv`, séparateur **tabulation**, une ligne par run :

```
num  endangle  amplitude  max_speed  duration  endMvt2T  varmse  coactP  otherP  err  mse_cible
0    87.6549  20.9669    15.1646    2.4200    7.4200    7.3856  0.0000  0.0000  7.3856  0.0000
...
```

- **`num` = index dans `all_runs` du json** (0-based).
- Le csv du rGEP est trié par err croissant → `num` ≠ ordre chronologique.
- Le CMA génère désormais le même csv (`cmaes_graine305_family.csv`).

### 2.3 GEPChart<NN>.csv / .png (run_behaviour.py)

- Une ligne tous les **10 ms** (1000 lignes pour 10 s)
- Colonnes : `Time_ms` + `Vm_<neurone>` (24 neurones : 20 + 4 afférents,
  ordre par groupes) + `Angle_deg` + `T_FlxMuscle_N` + `T_ExtMuscle_N`
- Graphe : 13 panneaux (12 groupes neuroniques Flx/Ext + mécanique)

---

## 3. Conventions de nommage des neurones (mod52par_with_Ia_Ib)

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

---

## 4. Paramètres ajustables (52) et bornes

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

---

## 5. Scripts courants (Architecture_GEP_python/Scripts/)

| Script | Rôle | Options principales |
|---|---|---|
| `cmaes_python.py` | CMA-ES 52 ajustables | `--sigma --nb-runs --pop --workers --x0 --model --out` |
| `rgep_python.py` | rGEP (multi-graines ou mono) | `--x0 --err-thr --span --nb-extend --nb-per-iter --workers --model --out` |
| `run_behaviour.py` | rejoue un run (num csv) → GEPChart | `--csv --result --num --model --pas-ms --outdir` |
| `extract_best.py` | meilleure graine d'un résultat | `src dst` |
| `explore_valides.py` | diagnostic des 4 hypothèses physiologiques + correctifs | `--result --num --corriger` |
| `gep_backend.py` / `gep_metrics.py` | backend + métriques | — |

- `--x0` du rGEP accepte : `{"seeds": [...]}` (multi-graines), un dict de
  params, ou un json résultat CMA.
- `--model` : chemin du json du modèle (défaut mod52par_with_Ia_Ib).
- Warm-restart CMA : si `cmaes_best_params.json` existe, x0 = ce best.

---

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
  `/Run` — jamais de process dans la session SSH. 12 workers max.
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

---

## 7. Mécanismes physiologiques établis (explore_valides, 20-25 oct)

1. **g = 0** (gravité commentée dans BioMecaModel) : bras étendu sans
   activation → reste à 0° (vérifié).
2. **Contrôle de FlxAlpha par libération du FlxPn** : le spindle Flx chargé
   par FlxGammaStat en préparatoire + FlxPn hyperpolarisé (SET) ; au GO,
   l'excitation libère le Pn → FlxAlpha → flexion. Ne fonctionne que si la
   voie directe FlxIa→FlxAlpha ET la voie FlxIa→FlxPn sont faibles
   (g≤~5-7), sinon départ du bras à 48° en préparatoire (décharge
   spontanée du spindle −63.3 mV > seuil −65).
3. **ExtIa réponse dynamique transitoire** via ExtGammaDyn (H4 OK).
4. **FlxIbInt→ExtAlpha excitatrice** = régulation croisée volontaire
   (true antagonists) — nécessaire au maintien ; sa réduction → butée 130°.
5. **FlxIa→FlxIaInt** (inhibition autogène) : sans effet en post (déjà
   fermé), ne se déclenche qu'aux très fortes tensions (protection).
6. **Verrou actuel** : err min 7.39. La co-activation post-mouvement (H2)
   vient de FlxIbInt→ExtAlpha + ExtPNPre→ExtAlpha alimentés par les
   tensions maintenues (~31 N) ; piste : pourquoi cet équilibre de tension
   se maintient-il (hiérarchie MN/PotMuscle) ?
7. **Leçons de méthode** : leviers isolés insuffisants (recette fixe tue le
   mouvement) → modifier plusieurs éléments COUPLÉS par petits pas en
   gardant le réseau vivant ; le GO descendant ne remplace pas l'afférence.

---

## 8. État des graines (au 26 oct)

| Source | Nombre | err min | varmse<1 | err<1 |
|---|---|---|---|---|
| CMAes_V13 (multi20 famille) | 419 | 11.83 | 16 | 0 |
| CMA graine305 (25 oct) | 1008 runs, 53 varmse<1 | 7.39 | 53 | 0 |
| **Aucune graine err<1** | | **7.39 (best global)** | | |

**Prochaines étapes proposées** : CMA enchaîné sur best err 7.39 (sigma
réduit) et/ou rGEP multi-graines err<5 depuis les meilleures err — en
comptant désormais les graines strictement en err<1.
