# POINT DE SITUATION — Repeuplement mod52IaIbNew (5 nov. 2026, ~17h)

**À lire en début de nouvelle session.** Le grand run CMA tourne sur la VM.

## État du run EN COURS (ne pas relancer, vérifier d'abord)
- **GEP_CMA_GRAND** sur VM 192.168.0.120 : CMA 10 000 sims, **σ=0.001, objectif err**
  (métrique rGEP), x0 = best 9.913 (`x0_best_s001.json`), 12 workers JIT.
- Démarré ~16h30, ETA ~66 min → fini vers **17h40**. Départ err 9.913, **9.255 @ gen 46**.
- Log : `C:\GEP_python\cma_grand_out.txt` — marqueur fin : `cma_grand_done.txt`
- Résultat : `C:\GEP_python\Simulations\mod52IaIbNew\GEP\CMAes_repeuplement\cmaes_9992_err_grand.json`
- Cron Hermes « Suivi CMA grand err » (id 9d8e678d52cb) : rapporte le bilan à la fin
  (distribution, best, commit+push), **ne relance rien** — Daniel décide.

## Chaîne des découvertes (5 nov.)
1. **Principe adaptatif Daniel** : explorer abondamment (1000 extends) puis choisir le
   seuil suivant d'après la distribution réelle (≥10 graines de départ). VALIDÉ.
2. **rGEP err<20, 1000 extends, span 2** : 717 → **1384 graines** (err 9.99–15).
   Distribution : <10: **1** (9.992, 106.3°/133°/s) · <11: 2 · <12: 4 · <13: 13 · <14: 450.
   Plage : 70–115°, 84–181°/s. Mur **13–14** : 450 graines entassées, quasi rien <13.
3. **Conflit d'objectifs découvert** : la graine 9.992 a err=9.99 mais **CMA_err=839**
   (mse_cible 679 : amplitude 106° vs cible invariable 60°). Le CMA sur CMA_err
   descend 839→103 en **détruisant** err (9.99→37). → les objectifs sont orthogonaux ;
   pour le repeuplement (validité err<1 = varmse+pénalités, template adapté), le CMA
   doit optimiser **err**.
4. **Paysage en aiguille** : σ=0.01 (1% des 52 params simultanés) → TOUS err ≥151.
   σ=0.001 → descente réelle : **9.992 → 9.913** en 108 sims.
5. **Grand run lancé** sur ces bases (voir plus haut).

## Modifications code (poussées)
- `f28b673` : cmaes_python.py `--objectif err|CMA_err` (défaut CMA_err).
- `c3faa2b` : fix tracking best (`best_fit` séparé de la clé CMA_err — le mélange
  corrompait le best sauvegardé quand objectif=err).
- `8237b2a` : rgep_adaptatif_err15.json (1384 graines) archivé dans le dépôt.
- Déployé sur VM (Scripts/cmaes_python.py à jour).

## Conventions rappelées
- Validité Daniel : **err<1** (varmse + coactP + otherP, template adapté). CMA_err
  (mse_cible cible 0→60° + pénalités) = autre objectif, incompatible ici.
- Format x0 pour cmaes : **dict de params simple** (pas `{"seeds": [...]}` — c'est
  le format rGEP). Extraction best : `min(all_runs, key=err)` → `json.dump(params)`.
- Sur VM : schtasks persiste ; del `cmaes_best_params.json` au début des bats
  (warm restart) SAUF si c'est le x0 — le copier avant.
- JIT ×100 : 100 sims ≈ 1 min, 10 000 sims ≈ 75 min. Revalider les candidats finaux
  avec le backend de référence.
- SSH : SSHPASS + sshpass -e (jamais en clair). Python VM : `C:\Users\hermes\Miniconda3\python.exe`.

## Suite après le bilan (décision Daniel)
- Si descente se poursuit → relancer un grand run depuis le nouveau best, ou élargir
  σ progressivement (CMA adaptatif le fait seul).
- Si err<1 atteint → revalidation backend référence + extraction vers
  `Simulations/mod52IaIbNew/GEP/seeds_0/seeds_0_err1.json` + rejeu run_behaviour.
- Alternative si plateau : rGEP err<13.5 depuis la zone 13–14 (~100 graines).
