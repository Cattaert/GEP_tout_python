# AUDIT des dont_touch (25 nov, la remarque Daniel) — PoulieHybride vs Geom3D_AnimatLab

## LA COMPARAISON : les dont_touch sont IDENTIQUES (32 chacun)
Les I_set/I_go des afférents (FlxIa, ExtIa, FlxIb, ExtIb), les PotMuscles,
les PNPre, et les g_set/g_go des synapses afférentes : **dont_touch dans les
DEUX modèles** — donc ils n'expliquent PAS la différence de comportement
des rGEP (le Geom3D a fonctionné avec les mêmes verrous).

## MAIS la remarque du Daniel reste FONDÉE : ces verrous limitent le rGEP

### Ce que les dont_touch empêchent de faire varier
| élément | I_set | I_go | l'impact |
|---|---|---|---|
| **FlxIa, ExtIa** (les spindles Ia) | ✗ | ✗ | **le tonus de base des Ia fixé à 0** — pas de variation du set afférent |
| **FlxIb, ExtIb** (les Golgi) | ✗ | ✗ | idem pour le frein autogène |
| **FlxPotMuscle, ExtPotMuscle** | ✗ | ✗ | **les drives des muscles fixes** (le seuil −60 mV ne bouge pas) |
| **FlxPNPre, ExtPNPre** | ✗ | ✗ | les premoteurs : le set/go fixes |
| FlxAlpha, ExtAlpha | ✓ | ✗ | le set du MN ajustable, le go fixe |
| FlxPn, ExtPn | ✓ | ✓ | ajustables |
| les gammas dyn/stat | ✓ | ✗ | le set ajustable |
| les Int, les Renshaws | ✓ | ✓ | ajustables |
| les synapses afférentes | g_set ✗ | g_go ✗ | les poids set/go des afférents fixes (les g_max ajustables) |

### La conséquence mécaniste
Le tonus afférent de base (les I_set des Ia/Ib = 0) et les drives des
muscles (les PotMuscles) **ne peuvent pas être recalibrés par le rGEP**.
Or les courbes de tension A(Vm) des PotMuscles dépendent du Vm — dont le
point de repos est fixé — donc **l'équilibre des tensions au repos et
l'angle final sont contraints par les dont_touch**.

## LE TEST PROPOSÉ (la prochaine session)
Créer un V0 variant avec les dont_touch LEVÉS sur :
1. les I_set des afférents (FlxIa, ExtIa, FlxIb, ExtIb) ;
2. les g_set/g_go des synapses afférentes ;
3. éventuellement les PotMuscles/PNPre (le plus risqué : les seuils −60).

Puis un rGEP span 0,5 : **l'étendue du domaine s'ouvre-t-elle ?**
Si oui → la cause du verrouillage était bien ces verrous (en plus de la
mécanique poulie). Si non → la dégénérescence est purement mécanique
(le levier constant) et les dont_touch ne changent rien.

## NOTE HISTORIQUE
Les dont_touch venaient du modèle 2D historique (mod52par_with_Ia_Ib) —
ils avaient un sens quand les afférents étaient « purs » (les senseurs).
Depuis les fixes des afférences (le 12 nov : les planchers −65, les
Ia/Ib actifs sur les PN), **ces neurones sont devenus des acteurs du
contrôle** — leurs I_set/g_set devraient être ajustables.

## LA DÉCISION À PRENDRE (Daniel)
- [ ] Lever les dont_touch des afférents dans un V0 variant
- [ ] Relancer un rGEP span 0,5 avec la base7DC ou les 10 graines
- [ ] Comparer l'étendue du domaine avec/sans les verrous
