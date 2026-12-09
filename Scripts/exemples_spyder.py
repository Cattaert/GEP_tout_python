# -*- coding: utf-8 -*-
# ============================================================================
#  exemples_spyder.py — Session Spyder type pour le GEP python (Daniel)
# ============================================================================
#  Utilisation dans Spyder :
#    1. Ouvrir ce fichier, régler la console sur le répertoire Scripts/
#       (ou exécuter cellule par cellule avec Ctrl+Entrée).
#    2. Adapter MODEL_DIR si votre dépôt n'est pas dans %USERPROFILE%\GEP.
#
#  Contenu :
#    Partie A — Charger le modèle et une graine, simuler, explorer
#    Partie B — Rejouer un comportement (GEPChart csv + graphe 13 panneaux)
#    Partie C — Comparer deux comportements (stratégie lente vs ample)
#    Partie D — Lancer un rGEP multi-graines (à préférer en console pour
#               les gros budgets)
# ============================================================================

import os, sys, json
import numpy as np
import matplotlib.pyplot as plt

# ----------------------------------------------------------------------------
# 0) Chemins — ADAPTER MODEL_ROOT si nécessaire
# ----------------------------------------------------------------------------
MODEL_ROOT = os.path.join(os.path.expanduser("~"), "GEP",
                          "Architecture_GEP_python")
SCRIPTS = os.path.join(MODEL_ROOT, "Scripts")
SIM = os.path.join(MODEL_ROOT, "Simulations")
sys.path.insert(0, SCRIPTS)

MODEL = os.path.join(SIM, "mod52par_with_Ia_Ib", "json", "V0.json")
RESULT = os.path.join(SIM, "mod52par_with_Ia_Ib", "GEP",
                      "rgep_multi20_result.json")
FAMILY = os.path.join(SIM, "mod52par_with_Ia_Ib", "GEP",
                      "rgep_multi20_family.csv")

import gep_backend as gpb

# ============================================================================
#  PARTIE A — Charger le modèle, une graine, simuler, explorer
# ============================================================================

# A1. Le modèle (24 neurones : 20 + 4 afférents Ia/Ib)
backend = gpb.PyBackend(MODEL)
ajustables = backend.get_adjustable_params()
print(f"{len(ajustables)} ajustables")

# A2. Choisir un comportement dans la famille du rGEP multi20 (419 graines).
#     La colonne "num" du csv = index dans d['family'] du json résultat.
d = json.load(open(RESULT))
fam = d["family"]

# les 16 graines strictement valides (varmse<1), classées par varmse:
strict = sorted((f for f in fam if f["varmse"] < 1), key=lambda f: f["varmse"])
for i, f in enumerate(fam):
    if f in strict[:4]:
        b = f["bhv"]
        print(f"run {i}: err={f['err']:.2f} varmse={f['varmse']:.3f} "
              f"ampl={b['amplitude']:.0f}° speed={b['max_speed']:.0f}°/s")

# A3. Simuler le comportement choisi (ici la meilleure : varmse 0.523)
NUM = 285                                   # <- changer ici
entry = fam[NUM]
backend.set_params(entry["params"])
traj = backend.run(collect_all_neurons=True)

# A4. Exploration rapide dans la console Spyder :
print("clés de la trajectoire:", sorted(traj.keys()))
print("Vm FlxAlpha (0-100ms):", traj["vm_all"]["FlxAlpha"][:10000:1000])
plt.plot(traj["time"], traj["angle_deg"]); plt.xlabel("t (s)")
plt.ylabel("angle coude (°)"); plt.title(f"run {NUM}"); plt.show()

# ============================================================================
#  PARTIE B — Rejouer un comportement avec GEPChart (csv + graphe 13 panneaux)
# ============================================================================
# En ligne de commande dans la console Spyder (préfixe !) :
#
#   !python run_behaviour.py --csv <famille.csv> --result <result.json> --num 285
#
# ou par F5 avec les arguments dans Exécuter > Configuration par fichier.
# En interactive, l'équivalent est déjà fait ci-dessus (traj["vm_all"]).
# Pour produire les FICHIERS GEPChart<NN>.csv et .png :

import subprocess
cmd = (f'"{sys.executable}" run_behaviour.py '
       f'--csv "{FAMILY}" --result "{RESULT}" --num {NUM} '
       f'--outdir "{os.path.join(SIM, "mod52par_with_Ia_Ib", "GEP")}"')
print("lancement:", cmd)
subprocess.run(cmd, shell=True)
# -> GEPChart285.csv (Vm des 24 neurones à pas 10 ms) + GEPChart285.png

# ============================================================================
#  PARTIE C — Comparer deux stratégies : lente vs ample
# ============================================================================
# Les 16 graines varmse<1 se répartissent en 2 familles de stratégies :
#   - LENTES  : amplitudes 13-56°   (6 graines)
#   - AMPLES  : amplitudes 87-116°  (9 graines)
# On compare ici leur Vm MN alpha et leur angle.

def simuler(num):
    be = gpb.PyBackend(MODEL)
    be.set_params(fam[num]["params"])
    return be.run(collect_all_neurons=True)

lente = next(f for f in fam if f["varmse"] < 1 and f["bhv"]["amplitude"] <= 56)
ample = next(f for f in fam if f["varmse"] < 1 and f["bhv"]["amplitude"] >= 87)
num_lente = fam.index(lente)
num_ample = fam.index(ample)
print(f"stratégie LENTE: run {num_lente} (ampl {lente['bhv']['amplitude']:.0f}°)")
print(f"stratégie AMPLE: run {num_ample} (ampl {ample['bhv']['amplitude']:.0f}°)")

traj_L = simuler(num_lente)
traj_A = simuler(num_ample)      # ~75 s chacune

fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
axes[0].plot(traj_L["time"], traj_L["angle_deg"], label=f"Lente (run {num_lente})")
axes[0].plot(traj_A["time"], traj_A["angle_deg"], label=f"Ample (run {num_ample})")
axes[0].set_ylabel("angle (°)"); axes[0].legend(); axes[0].grid(alpha=.3)

for tr, c in ((traj_L, "tab:blue"), (traj_A, "tab:orange")):
    axes[1].plot(tr["time"], tr["vm_all"]["FlxAlpha"], color=c, lw=.8)
    axes[2].plot(tr["time"], tr["muscles"]["FlxMuscle"], color=c, lw=.8)
axes[1].set_ylabel("Vm FlxAlpha (mV)")
axes[2].set_ylabel("T fléchisseur (N)"); axes[2].set_xlabel("temps (s)")
axes[1].axvspan(0, 5, alpha=.07, color="gray")   # période SET
fig.suptitle("Deux stratégies pour produire un mouvement valide")
fig.tight_layout(); plt.show()

# Pour comparer les PARAMÈTRES des deux stratégies (quelles synapses
# dominent dans chaque famille ?) :
par_L, par_A = lente["params"], ample["params"]
diffs = sorted(((k, par_L[k], par_A[k]) for k in par_L if abs(par_L[k]-par_A[k]) > 1),
               key=lambda t: -abs(t[1]-t[2]))
print("paramètres très différents (|Δ|>1):")
for k, vl, va in diffs[:15]:
    print(f"  {k}: lente={vl:.2f} ample={va:.2f}")

# ============================================================================
#  PARTIE D — Lancer un rGEP multi-graines (gros budget -> plutôt en console)
# ============================================================================
# Préparer un fichier de graines multi (ex: toutes les err<15 de la famille):
seeds = [f["params"] for f in fam if f["err"] < 15]
json.dump({"seeds": seeds,
           "source": f"graines err<15 de {os.path.basename(RESULT)}"},
          open(os.path.join(os.path.dirname(FAMILY), "seeds_2_err15.json"), "w"),
          indent=1)
print(f"seeds_2_err15.json: {len(seeds)} graines")

# Puis dans une console cmd (la station ne doit pas dormir pendant le run) :
#   cd %USERPROFILE%\GEP\Architecture_GEP_python\Scripts
#   python rgep_python.py --x0 ..\Simulations\mod52par_with_Ia_Ib\GEP\seeds_2_err15.json
#       --err-thr 15 --span 5 --nb-extend 100 --workers 12
#       --out ..\Simulations\mod52par_with_Ia_Ib\GEP\rgep_multi15_result.json
#       > rgep_multi15_out.txt 2>&1
# (enlever les retours à la ligne : tout sur une seule commande)
