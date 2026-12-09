# RAPPORT — Conventions des scripts et organisation du dépôt

*Référence pour la suite (Daniel + Hermes, 3 nov 2026)*

## 1. Organisation de `Scripts/`

**Principe** : `Scripts/` ne contient que le **pipeline courant** (CMAes → graines → rGEP)
et les **outils d'exploitation**. Tout ce qui a servi à valider, diagnostiquer ou
déboguer va dans `Scripts/temporary_tools/`.

```
Scripts/
├── gep_backend.py           moteur de simulation (PyBackend, 52 ajustables)
├── gep_metrics.py           métriques (mse_cible, CMA_err, varmse, err, coactP)
├── jit_backend.py           simulation numba JIT (gain ×100, err à ~1e-5)
├── cmaes_python.py          CMA-ES canonique (--jit, --x0, --seed, --model)
├── rgep_python.py           rGEP multi-graines (--jit)
├── extract_best.py          extraction d'une graine d'un résultat
├── extrait_seeds_err1.py    extraction des graines err<1 d'un résultat
├── revalide_carte_v0h.py    revalidation d'une carte sur un modèle
├── creer_v0_depuis_run.py   V0.json instancié depuis un run choisi
├── carte_comportements.py   carte amplitude/vitesse des graines err<1
├── run_behaviour.py         rejeu d'un run → GEPChartxx.csv + graphe
├── rampes_gamma.py          rampes d'étirement servo-angle (Ia/Ib vs gamma)
├── .gitignore               fichiers d'état exclus du dépôt
├── MyProj/                  composantes (Hill, Mileusnic, BioMeca, GTO…)
│   ├── slr_components/      (components.py: MileusnicSpindle, Hillmodel…)
│   ├── Unit_test/           scripts de test unitaire d'origine
│   └── Unit_test_FPGA/
└── temporary_tools/         TOUT le reste: diagnostics, tests, debug
    ├── comparaison_unit_test.py, test_*.py, diag_*.py, debug_*.py,
    ├── probe_*.py, corrige_*.py, paquet2_*.py, verif_*.py,
    ├── bench_*.py, sweep_*.py, cmaes_station.py, vieilles _v00-03…
```

**Règles** :
1. Un nouveau script de **diagnostic/debug/validation** est créé **directement
   dans `temporary_tools/`** — jamais dans `Scripts/`.
2. Un script de `Scripts/` obsolète est **déplacé** (jamais supprimé) vers
   `temporary_tools/` — l'historique git conserve le rename.
3. Un script ne retourne à `Scripts/` que s'il devient **partie du pipeline**
   (alors il est nettoyé, documenté, et son chemin de sortie est conforme §3).

## 2. Conventions d'écriture des scripts (pour qu'ils tournent de partout)

Tous les scripts doivent être **lanceables depuis n'importe quel répertoire**
(Spyder F5, console Anaconda, cron) :

1. **Chemins dérivés de `__file__`**, jamais du cwd :
   ```python
   _HERE = os.path.dirname(os.path.abspath(__file__))          # dossier du script
   _SCRIPTS = _HERE (ou os.path.join(_HERE, '..')) si dans temporary_tools/
   _RACINE = os.path.normpath(os.path.join(_HERE, '..', '..')) # racine dépôt
   os.chdir(_SCRIPTS)   # si des chemins relatifs ../Simulations/... sont utilisés
   ```
   ⚠️ Depuis `temporary_tools/`, la racine du dépôt est à **2 niveaux**
   (`_HERE/../..`) et `Scripts/` à **1 niveau** — vérifier chaque `..`.

2. **Imports cross-répertoires** : ajouter au `sys.path` les dossiers visés
   (ex. `MyProj/slr_components` pour les composantes Mileusnic).

3. **Sorties** : chemin absolu construit depuis `_RACINE` + **création du
   dossier** (`os.makedirs(..., exist_ok=True)`) + **incrément du nom** si le
   fichier existe (`nom.png`, `nom_1.png`, `nom_2.png`… — ne jamais écraser).

4. **Fichiers d'état non versionnés** (`.gitignore` de Scripts/) :
   `cmaes_best_params.json`, `cmaes_state.pkl`, `cmaes_parallel_state.pkl`,
   `rgep_VM2_family_err1.csv`. ⚠️ Supprimer `cmaes_best_params.json` avant un
   nouveau CMA « from scratch » (warm restart sinon).

5. **Encodage VM** : pas d'accents ni de lettres grecques dans les `print`
   (cp1252 sur la VM Windows).

6. **Multiprocessing** : les arguments passés aux workers doivent être
   sérialisables (pas de globale non initialisée côté fils) — les options type
   `use_jit` voyagent **dans le tuple** du worker.

## 3. Organisation des modèles (`Simulations/<modèle>/`)

```
Simulations/mod52IaIbNew/          ← modèle courant (spindles harmonisés)
├── _model_description.txt         caractéristiques propres
├── json/
│   ├── V0.json                    modèle de référence (52 ajustables)
│   └── V0_passif.json             Alpha→PotMuscle g_max=0 (rampes passives)
└── GEP/
    ├── seeds_0/                   graines de départ d'une campagne
    │   ├── seeds_0_err1.json      (all_runs: params, bhv, err revalidée)
    │   └── ORIGINE.txt            provenance (convention)
    └── <run>/                     résultats (cmaes_…_result.json, csv famille)
```

- `mod52par_with_Ia_Ib/` = modèle historique (ancienne calibration des spindles),
  conservé tel quel.
- Tout nouveau modèle = répertoire auto-contenu + `_model_description.txt`.

## 4. Conventions de fond (rappel des décisions Daniel)

- **Deux métriques** : `CMA_err = mse_cible + coactP + otherP + slowMvtP`
  (objectif CMA, cible invariable 0°→60°) ; `err = varmse + coactP + otherP`
  (critère rGEP, template adapté). **Validité = err < 1**, jamais varmse seule.
- **Conversion des afférents** : Vm_Ia = 45×Ia − 65 ; Vm_Ib = −70 + Ib/5 ;
  seuil des synapses −65 mV.
- **dt = 10 µs** imposé (≥20 µs dégrade ; bench 20→200 µs concluant).
- **52 ajustables** = 14 I_set + 8 GO + 30 g_max ; stim = (x−0,5)×40 nA,
  SynAmp = x×50.
- **Veq** : excitatrices 0.0, inhibitrices −90.0.
- **Tous les neurones sont sans spikes** (NonSpikingNeuron / NonSpikingSynapse) ;
  afférents marqués `"status": "afferent"`.
- **GTO en série**, Ib de référence 100 pps ; γ via sigmoïde
  freq = freq_sat×Iⁿ/(Iⁿ+I50ⁿ) (sat 120, I50 15, n 2).
- **Nommage** : `FlxIa_FlxAlpha.g_max`, interneurones `*IbInt`/`*IaInt`,
  pas de neurones `*Golgi` (afférent Ib = `FlxIb`/`ExtIb`).

## 5. État des résultats (au 3 nov 2026)

- **mod52IaIbNew** (courant) : 12 graines err<1 dans `GEP/seeds_0/` (meilleure
  err 0,158, 100,8°, 72,5°/s) — issues de la revalidation des 163 de
  `mod52par_with_Ia_Ib` (carte historique : 163 graines, err 0,13–0,99).
- **Repeuplement** à lancer sur la VM : rGEP multi-graines partant de
  `mod52IaIbNew/GEP/seeds_0/seeds_0_err1.json`.
- **Découvertes oscillations** : ~4,7 Hz post-mouvement = boucle Ia (sensorielle) ;
  transitoire rapide 0,56 Hz = mécanique (inertie) ; servo = PID
  (k_p 50, k_d 1, k_i 100). Tension parasite de l'ancienne calibration attribuée :
  drive Ia tonique (γ) amplifié par la boucle Ib interne — supprimée par
  `V0_passif.json` ou réduite par la nouvelle calibration des spindles.
