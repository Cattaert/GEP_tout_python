MODÈLE mod52_PoulieHybride_friction_vortex
================================================================
LA LIGNÉE : mod52_Ia_G5_pm5_Tau83_PoulieHybride + LE VERROU VORTEX.

LA DIFFÉRENCE avec le parent (le seul changement de mécanique) :
  globals_parameters["friction_vortex"] = true
  -> le verrou Vortex du friction de joint est ACTIF dans les sims
     JIT ET RÉFÉRENCE (le friction comme contrainte : le couple moteur
     sous tau_fric = max_force × r_eff ET la vitesse sous v_seuil
     0,02 rad/s -> couple et vitesse annulés).

POURQUOI (30 nov) : l'analyse de sensibilité fine avec friction_vortex
montre les bassins ÉLARGIS d'un à deux ordres de grandeur :
  base16DC : 26 paramètres élargis (0 resserré), les hypersensibles
             1e-4 DISPARUS, ExtIb_ExtPn/FlxIa_FlxPn/FlxPn_St2 x100
  base8DC  : 24 paramètres élargis, ExtAlpha.I_set/ExtPn.I_set ×100
Les dérives lentes qui rendaient le réseau fragile sont supprimées.

LE PAS DE TEMPS : avec le verrou, Euler est stable jusqu'à dt=1ms
(x100 — la validation sur base8DC : err 0,02-0,05, ampl ±0,06°,
le gain ×66 par sim). Le parent reste à dt=10µs ; le choix du pas
de CE modèle se fera au lancement (à documenter ici).

CONTENU (UNIQUEMENT friction_vortex — les données sans fv sont
dans le modèle parent mod52_Ia_G5_pm5_Tau83_PoulieHybride) :
  json/V0.json                        : friction_vortex=true
  GEP/graines_10_mecanismes/          : les 10 graines (à RE-VÉRIFIER
                                        sur ce modèle avant campagne)
  GEP/seeds03/                        : la graine base16DC + l'origine
  GEP/seeds04/                        : la graine base8DC + l'origine
  GEP/rGEP_seeds03_.../               : la sensibilité fine + les spans
                                        AVEC friction_vortex (base16DC)
  GEP/rGEP_seeds04_.../               : idem (base8DC)

ATTENTION : les graines ont été calibrées SANS friction_vortex.
Leur validité sur CE modèle est à re-vérifier avant toute campagne
(le sweep des 10 graines en premier, comme au 24 nov).
