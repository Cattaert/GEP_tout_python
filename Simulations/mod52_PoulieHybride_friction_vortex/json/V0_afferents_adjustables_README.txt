V0_afferents_adjustables.json — le V0 variant (Daniel/Hermes 25 nov)
=====================================================================
L'OBJECTIF : tester si le verrouillage du domaine comportemental du
PoulieHybride venait des dont_touch sur les afférents (la remarque Daniel).

LES CHANGEMENTS vs V0.json :
  - les I_set/I_go des afférents (FlxIa, ExtIa, FlxIb, ExtIb) : adjustable
    (les valeurs de départ : 0.0 — le tonus afférent pourra varier) ;
  - les g_set/g_go des synapses afférentes (FlxIa_FlxAlpha, FlxIa_FlxPn,
    ExtIa_ExtAlpha, ExtIa_ExtPn…) : adjustable (les poids set/go variables) ;
  - les St2.CurrentOn des afférents : adjustable.

CONSÉQUENCE : les paramètres ajustables passent de 52 à 60 (+8 :
les I_set et St2.CurrentOn des afférents — les g_set/g_go supprimés comme reliques).

ATTENTION :
  1. les graines existantes (52 params) RESTENT UTILISABLES (les 16 nouveaux
     prennent les valeurs du V0 : I_set=0, g_set=0) ;
  2. les NOUVELLES graines produites avec ce V0 auront 60 paramètres —
     le run_x0.py/explore_x0.py refusent actuellement ≠52 (le check à adapter) ;
  3. les dont_touch RESTANTS (16) : les I_go des MN/gammas, les I_set/I_go des
     PotMuscles et PNPre, les g_max de Pn→PNPre (les seuils des muscles préservés).

LE TEST PROPOSÉ : rGEP span 0,5, 1000 ext, la graine base7DC ou les 10 —
comparer l'étendue du domaine avec le V0 verrouillé (599 valides à 74,5°).
