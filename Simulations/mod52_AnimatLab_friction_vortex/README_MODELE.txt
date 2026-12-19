MODÈLE mod52_AnimatLab_friction_vortex (créé le 17 déc 2026)
================================================================
La lignée (la convention : un changement de codage = un nouveau modèle) :

mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab
        + le mécanisme de friction selon Vortex (le verrou de
          PoulieHybride_friction_vortex : friction_vortex=true,
          coeff 0,01, max_force 1 N, arm 0,01 m, static_scale 1)
        = mod52_AnimatLab_friction_vortex (CE modèle)

CONTENU (vérifié par comparaison structurelle complète des json le 17 déc) :
- la géométrie 3D AnimatLab EXACTE (mecanique=geometrique3d, les coordonnées
  org_b/ins_b/org_t/ins_t/coude/fore_lp_hum extraites du .aproj) ;
- les propriétés des muscles IDENTIQUES au Geom3D et au
  PoulieHybride_friction_vortex ;
- le réseau de neurones IDENTIQUE au PoulieHybride_friction_vortex ;
- les retours proprioceptifs spindle (Ia) et Golgi (Ib) IDENTIQUES au
  PoulieHybride_friction_vortex ;
- les g_set/g_go des 4 synapses Ia_* du Geom3D (des reliques AnimatLab à 0,0,
  dont_touch, JAMAIS implémentées dans le port) ne sont PAS reportées —
  conformément au RAPPORT 4.1.

V0.json        : le modèle actif (friction_vortex=true)
V0_passif.json : les muscles purement passifs (g_max=0 sur Alpha→PotMuscle)
