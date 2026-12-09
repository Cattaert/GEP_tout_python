# RAPPORT — Organisation du dépôt et conventions de nommage des neurones

*Date : 20 octobre 2026 — Hermes, à la demande de Daniel*

---

## 1. Organisation actuelle des répertoires

```
GEP/
├── Architecture_GEP_python/          ← la version "tout Python" du GEP
│   ├── Scripts/                      ← TOUS les scripts python de cette version
│   │   ├── cmaes_python.py           ← CMA-ES courant (52 ajustables, --x0,
│   │   │                               warm-restart auto, --model)
│   │   ├── cmaes_python_v00.py       ← versions successives (v00 = V0 original,
│   │   ├── cmaes_python_v01.py         v01 = V3, v02 = V6, v03 = V13)
│   │   ├── cmaes_python_v02.py
│   │   ├── cmaes_python_v03.py
│   │   ├── rgep_python.py            ← rGEP courant (multi-graines {"seeds":[…]},
│   │   │                               --err-thr tolérance, --model)
│   │   ├── rgep_python_v00.py        ← versions antérieures (v00 = V0,
│   │   ├── rgep_python_v01.py          v01 = VM)
│   │   ├── gep_backend.py            ← backend de simulation (modèle json →
│   │   │                               réseau, run(), collect_all_neurons)
│   │   ├── gep_metrics.py            ← métriques GEP (getbehavElts, varmse…)
│   │   ├── run_behaviour.py          ← rejoue un comportement (num du csv
│   │   │                               famille) → GEPChart<NN>.csv/png
│   │   ├── extract_best.py           ← extrait la meilleure graine d'un résultat
│   │   ├── seed_clusters.py, dfFromFile.py, param_model_migrate.py,
│   │   │   backend_test_report.py, test_*.py, diag_*.py, migrate_afferents.py
│   │   └── json/                     ← json d'essais anciens uniquement
│   │                                   (V1.json, mouvementOK.json — les
│   │                                   modèles courants sont dans Simulations/)
│   │
│   └── Simulations/                  ← les résultats, PAR MODÈLE
│       ├── mod52par_with_Ia_Ib/      ← modèle COURANT (avec afférents)
│       │   ├── json/V0.json          ← LE MODÈLE vit dans son répertoire
│       │   ├── _model_description.txt (caractéristiques complètes)
│       │   └── GEP/
│       │       ├── CMAes_VN/         ← un dossier par essai CMA-ES
│       │       ├── seeds_N/          ← graines + README (provenance)
│       │       │     seeds_0  : issues de CMAes_V13 (err<30)
│       │       │     seeds_1  : err<20 du rGEP multi-graines err<30
│       │       ├── GEP_seedsN_spanS/ ← un dossier par run rGEP
│       │       │     GEP_seeds0_span5        (err<30, 139 graines)
│       │       │     GEP_seeds0-139_span5    (multi-graines err<30, 278)
│       │       │     GEP_seeds1_span5        (multi-graines err<20, 419)
│       │       │     GEP_seeds0_span5_err20/15/10/5  (série dégressive)
│       │       └── GEPChart<NN>.csv/png (rejeux de comportements)
│       ├── mod52par_complet_v0/      ← modèle précédent (pré-afférents),
│       │   │                           gardé pour comparaison
│       │   ├── json/V0.json
│       │   └── GEP/ (mêmes conventions)
│       └── model_0/                  ← l'exemple d'origine du schéma
│
├── Scripts_for_animatLab/            ← la version AnimatLab (GUI originale)
│   ├── GEP_GUI.py, GUI_AnimatPar.py, bhv/mvt/param_GUI.py, DialogChoose…
│   ├── optimization.py, animatlabOptimSetting.py, class_*.py
│   ├── cmaes_tool_box.py, gep_tool_box.py, VSCD_tool_box.py
│   ├── controlScriptGEP.py, buildControlScript*.py, mainOpt.py
│   ├── makeGraphs.py, FoldersArm.py, SaveInfoComputer.py, SeekValidParams.py
│   ├── Functions/                    ← (lodd, border, robp… pour gep_tool_box)
│   ├── AnimatLabModel/               ← ArmNS26_14.aproj, aform
│   └── MaleSkeleton/
│
├── Documents_toutPython/             ← documentation
├── NOTICE_Hermes_prise_en_main.md, RAPPORT_GEP_python_metrics_cma_parallel.md
└── README.md
```

**Principes retenus :**
- Un **modèle = un répertoire** dans `Simulations/` ; le json du modèle vit
  dedans (`json/V0.json`) → chaque modèle est auto-contenu et chargeable par
  `--model Simulations/<modèle>/json/V0.json`.
- Les **scripts courants** n'ont pas de numéro ; les versions successives sont
  suffixées `_v00`, `_v01`… (de la plus ancienne à la plus récente).
- Les **.bat de lancement** sont stockés avec le run qu'ils ont lancé.
- Prochaine étape : aligner la VM (`C:\GEP_python`) sur ce layout.

---

## 2. Conventions de nommage des neurones (modèle mod52par_with_Ia_Ib)

### Les 24 neurones (20 neurones + 4 afférents)

| Groupe | Fléchisseur | Extenseur | Nature |
|---|---|---|---|
| **MN alpha** | FlxAlpha | ExtAlpha | NonSpikingNeuron (LIF, sans spikes) |
| **Pn** (commandes descendantes) | FlxPn | ExtPn | NonSpikingNeuron (LIF) |
| **MN gamma dynamiques** | FlxGammaDyn | ExtGammaDyn | NonSpikingNeuron (SET continu) |
| **MN gamma statiques** | FlxGammaStat | ExtGammaStat | NonSpikingNeuron |
| **PotMuscle** (relais MN→muscle) | FlxPotMuscle | ExtPotMuscle | NonSpikingNeuron (tau 5 ms) |
| **Afférent Ia** (spindle) | **FlxIa** | **ExtIa** | **sans spikes** — Vm posé |
| **Afférent Ib** (GTO) | **FlxIb** | **ExtIb** | **sans spikes** — Vm posé |
| **Golgi** (codent l'Ib du GTO) | FlxGolgi | ExtGolgi | Vm posé = −65 + Ib/5 |
| **Interneurones Ib** | **FlxIbInt** | **ExtIbInt** | NonSpikingNeuron |
| **Interneurones Ia** | **FlxIaInt** | **ExtIaInt** | NonSpikingNeuron |
| **Renshaw** | FlxRenshaw | ExtRenshaw | NonSpikingNeuron |
| **PNPre** (pré-moteurs) | FlxPNPre | ExtPNPre | NonSpikingNeuron |

### La logique du suffixe (convention Daniel)

- **Suffixe vide (`FlxIa`, `FlxIb`) = AFFÉRENT** : neurone relais sans spikes
  qui transpose l'activité de l'organe sensoriel en potentiel de membrane.
  - `FlxIa` ← spindle (fuseau) : `Vm = 45×Ia − 65` (formule Mileusnic du
    spindle ; l'Ia en pps est converti en Vm pour attaquer des synapses sans
    spikes).
  - `FlxIb` ← GTO : `Vm = −65 + Ib/5` (clampé [−65, +30] ; 0 pps → −65 mV,
    250 pps → −15 mV), même échelle que les neurones Golgi. **CORRIGÉ le 26 nov**
    (Daniel) : l'ancien −70 était faux — la règle AnimatLab du 13 nov : tous
    les neurones à −65 mV (sauf les MN alpha −70 et les PotMuscles −60).
- **Suffixe `Int` (`FlxIaInt`, `FlxIbInt`) = INTERNEURONE** : neurone sans
  spikes (NonSpikingNeuron, intégration LIF de ses courants d'entrée)
  recevant les afférences (ou d'autres interneurones) et projetant sur les MN
  ou entre eux.
  - `FlxIaInt` reçoit l'afférent Ia (`FlxIa_FlxIaInt`) + inhibition réciproque
    croisée ; inhibe le MN alpha controlatéral.
  - `FlxIbInt` reçoit l'afférent Ib (`FlxIb_FlxIbInt`) + inhibition mutuelle
    IbInt↔IbInt ; inhibe le MN alpha homonyme (voie autogène).

### Conséquences pratiques (attention à la compatibilité)

- **Avant la migration** (modèle `mod52par_complet_v0`, json .bak), les
  interneurones Ib s'appelaient `FlxIb`/`ExtIb` — les vieilles graines
  (419 du multi20 et antérieures) utilisent ces noms.
- **Le backend traduit automatiquement** les anciens noms via `NAME_ALIASES`
  (dans `gep_backend.set_params`) : `FlxIb.I_set` → `FlxIbInt.I_set`,
  `FlxSpindle_FlxAlpha.g_max` → `FlxIa_FlxAlpha.g_max`, etc.
- Pour charger un json **pré-migration**, utiliser `PyBackend(json,
  legacy_names=True)` (pas d'alias).
- Les afférents sont repérés dans le json par `"status": "afferent"` ;
  leur Vm est posé à chaque pas par la boucle (ils sont exclus de la boucle
  LIF standard), mais leurs synapses sortantes fonctionnent normalement.
- Les afférents ne sont **pas pilotables** (I_set/I_go fixés à 0,
  `dont_touch`) : les 52 paramètres ajustables sont inchangés.

---

## 3. Scripts utiles pour la suite

```bash
# CMA-ES (52 ajustables) sur le modèle courant
python cmaes_python.py --nb-runs 2000 --sigma 0.08 --workers 12 \
    --out cmaes_result.json

# rGEP multi-graines (diversité des stratégies)
python rgep_python.py --x0 seeds.json --err-thr 20 --span 5 \
    --nb-extend 100 --workers 12 --out rgep_result.json
#   --x0 accepte: {"seeds":[...]} (multi-graines) | un dict | un résultat CMA

# Rejouer un comportement et produire GEPChart<NN>.csv/png (24 traces)
python run_behaviour.py --csv <famille.csv> --result <result.json> \
    --num 285 [--model <autre modèle>]

# Extraire la meilleure graine d'un résultat
python extract_best.py rgep_result.json x0.json
```

Les deux modèles (`with_Ia_Ib` et `complet_v0`) rejouent la même graine avec
un écart de 0,1° — la migration afférente est transparente.
