#!/usr/bin/env python3
"""Réorganisation du dépôt GEP selon le schéma Architecture_GEP_python de Daniel:
- Scripts/: tous les scripts python (versions numérotées: script.py = courant,
  script_v00.py, script_v01.py = versions successives)
- Simulations/<modele>/:  _model_description, GEP/ (CMAes_N, GEP_seedsN_spanS, seeds_N)
Les anciens fichiers racine sont déplacés; les chemins des scripts courants
sont patchés. Idempotent: ne déplace que ce qui existe."""
import os, re, shutil, json

ROOT = os.path.dirname(os.path.abspath(__file__))
ARC = os.path.join(ROOT, "Architecture_GEP_python")
SCRIPTS = os.path.join(ARC, "Scripts")
SIM = os.path.join(ARC, "Simulations")
MODEL = os.path.join(SIM, "mod52par_complet_v0")
GEP = os.path.join(MODEL, "GEP")

for d in (SCRIPTS, MODEL, GEP):
    os.makedirs(d, exist_ok=True)

# ---------------------------------------------------------------- Scripts ----
# script courant -> Scripts/<nom>.py ; versions antérieures -> _v00, v01...
# (ordre: de la plus récente à la plus ancienne pour la numérotation)
scripts = {
    # ---- optimisation python (courant en premier) ----
    "cmaes_python.py": ["cmaes_python_parallel.py", "cmaes_python_V13.py",
                        "cmaes_python_V6.py", "cmaes_python_V3.py",
                        "cmaes_python_V0.py"],
    "rgep_python.py": ["rgep_python_V2.py", "rgep_python_VM.py",
                       "rgep_python_V0.py"],
    "gep_backend.py": ["gep_python_backend.py"],
    "gep_metrics.py": ["gep_metrics.py"],
    "extract_best.py": ["extract_best.py"],
    "seed_clusters.py": ["seed_clusters.py"],
    "dfFromFile.py": ["dfFromFile.py"],
    "makeGraphs.py": ["makeGraphs.py"],
    "testAnimatLab.py": ["testAnimatLab.py"],
    "backend_test_report.py": ["backend_test_report.py"],
    "param_model_migrate.py": ["param_model_migrate.py"],
    "t_vm_v13.py": ["t_vm_v13.py"],
    # ---- GEP original AnimatLab (référence, gardés à la racine Scripts/) ----
    "optimization.py": ["optimization.py"],
    "cmaes_tool_box.py": ["cmaes_tool_box.py"],
    "gep_tool_box.py": ["gep_tool_box.py"],
    "animatlabOptimSetting.py": ["animatlabOptimSetting.py"],
    "class_UiMainWindow.py": ["class_UiMainWindow.py"],
    "class_animatLabModel.py": ["class_animatLabModel.py"],
    "class_animatLabSimulationRunner.py": ["class_animatLabSimulationRunner.py"],
    "class_chartData.py": ["class_chartData.py"],
    "class_chartViz.py": ["class_chartViz.py"],
    "class_projectManager.py": ["class_projectManager.py"],
    "class_search_algorithm.py": ["class_search_algorithm.py"],
    "class_simulationSet.py": ["class_simulationSet.py"],
    "controlScriptGEP.py": ["controlScriptGEP.py"],
    "buildControlScript.py": ["buildControlScript.py"],
    "buildControlScriptGetSeeds.py": ["buildControlScriptGetSeeds.py"],
    "GEP_GUI.py": ["GEP_GUI.py"],
    "GUI_AnimatPar.py": ["GUI_AnimatPar.py"],
    "bhv_GUI.py": ["bhv_GUI.py"],
    "mvt_GUI.py": ["mvt_GUI.py"],
    "param_GUI.py": ["param_GUI.py"],
    "mainOpt.py": ["mainOpt.py"],
    "SeekValidParams.py": ["SeekValidParams.py"],
    "FoldersArm.py": ["FoldersArm.py"],
    "SaveInfoComputer.py": ["SaveInfoComputer.py"],
    "BurstDetect.py": ["BurstDetect.py"],
    "DialogChoose_in_List.py": ["DialogChoose_in_List.py"],
    "VSCD_tool_box.py": ["VSCD_tool_box.py"],
    "change_mesh_new.py": ["change_mesh_new.py"],
}
moved_scripts = []
for target, versions in scripts.items():
    found = [v for v in versions if os.path.exists(os.path.join(ROOT, v))]
    if not found:
        continue
    # versions classées: found[0] = la plus récente existante
    base, ext = os.path.splitext(target)
    # les autres (plus anciennes) prennent les numéros décroissants
    n_old = len(found) - 1
    for i, v in enumerate(found):
        src = os.path.join(ROOT, v)
        if i == 0:
            dst_name = target
        else:
            num = f"_v{n_old - i:02d}"   # ex: 2 anciens -> _v01 (1er ancien), _v00 (dernier)
            dst_name = base + num + ext
        dst = os.path.join(SCRIPTS, dst_name)
        shutil.move(src, dst)
        moved_scripts.append((v, dst_name))
print(f"Scripts déplacés: {len(moved_scripts)}")

# ------------------------------------------------------------- Simulations ---
def mv(src_name, dst_dir, dst_name=None):
    src = os.path.join(ROOT, src_name)
    if os.path.exists(src):
        os.makedirs(dst_dir, exist_ok=True)
        shutil.move(src, os.path.join(dst_dir, dst_name or src_name))
        return True
    return False

# --- résultats CMA (essais V4..V13, V10b, V6_1k) -> CMAes_N ---
cma_runs = [
    # (fichiers result, nom sous-dossier)
    (["cmaes_V13_result.json", "cmaes_V13_best_params.json",
      "cmaes_V13_state.pkl", "run_cma_v13.bat", "run_cma_v13b.bat",
      "cmaes_V13b_result.json", "x0_daniel_52.json", "seeds_err30_139.json",
      "t_vm_v13.py"], "CMAes_V13_52par_x0V0",   # run principal 52 params
     ["cmaes_V13_result.json", "cmaes_V13_best_params.json",
      "cmaes_V13_state.pkl", "run_cma_v13.bat", "run_cma_v13b.bat",
      "cmaes_V13b_result.json", "x0_daniel_52.json"]),
    (["cmaes_V12_result.json"], "CMAes_V12_potmuscle_gamma",
     ["cmaes_V12_result.json"]),
    (["cmaes_V11b_result.json", "x0_v11b_16params.json"], "CMAes_V11b_16par",
     ["cmaes_V11b_result.json", "x0_v11b_16params.json"]),
    (["cmaes_V10b_result.json"], "CMAes_V10b", ["cmaes_V10b_result.json"]),
    (["cmaes_V9_result.json", "v9_requal.json", "x0_v9best.json"],
     "CMAes_V9", ["cmaes_V9_result.json", "v9_requal.json", "x0_v9best.json"]),
    (["cmaes_V8_result.json", "v8_requal.json", "x0_v8best.json"],
     "CMAes_V8", ["cmaes_V8_result.json", "v8_requal.json", "x0_v8best.json"]),
    (["cmaes_V7_result.json", "v7_requal.json", "x0_v7best.json"],
     "CMAes_V7", ["cmaes_V7_result.json", "v7_requal.json", "x0_v7best.json"]),
    (["cmaes_V6_1k_0.json", "cmaes_V6_1k_2.json", "x0_v6_multi0.json",
      "x0_v6_multi1.json", "x0_v6_multi2.json", "x0_v6_multi3.json"],
     "CMAes_V6_multi", ["cmaes_V6_1k_0.json", "cmaes_V6_1k_2.json",
                        "x0_v6_multi0.json", "x0_v6_multi1.json",
                        "x0_v6_multi2.json", "x0_v6_multi3.json"]),
    (["cmaes_python_V6_result.json", "x0_v6_1k.json"], "CMAes_V6",
     ["cmaes_python_V6_result.json"]),
    (["cmaes_python_V5_result.json", "x0_v5best.json", "x0_v5sim33.json"],
     "CMAes_V5", ["cmaes_python_V5_result.json", "x0_v5best.json", "x0_v5sim33.json"]),
    (["cmaes_python_V4_result.json", "x0_v4best.json"],
     "CMAes_V4", ["cmaes_python_V4_result.json", "x0_v4best.json"]),
    (["cmaes_python_V3_result.json"], "CMAes_V3",
     ["cmaes_python_V3_result.json"]),
    (["cmaes_python_V2_result.json"], "CMAes_V2",
     ["cmaes_python_V2_result.json"]),
    (["cmaes_python_V0_result.json", "cmaes_parallel_state.pkl",
      "cmaes_v3_state.pkl"], "CMAes_V0",
     ["cmaes_python_V0_result.json"]),
]
n_cma = 0
for files, run_dir, keep in cma_runs:
    done = any(mv(f, os.path.join(GEP, run_dir)) for f in files)
    if done:
        n_cma += 1
# x0_v11_16params et x0_v12_v8clamp restants
mv("x0_v11_16params.json", os.path.join(GEP, "CMAes_V11b_16par"))
mv("x0_v12_v8clamp.json", os.path.join(GEP, "CMAes_V12_potmuscle_gamma"))
print(f"Dossiers CMAes remplis: {n_cma}")

# --- graines issues des CMA/rGEP -> seeds_N + note ---
def make_seed(seed_dir, json_files, note, extra=None):
    d = os.path.join(GEP, seed_dir)
    os.makedirs(d, exist_ok=True)
    for jf in json_files:
        mv(jf, d)
    if extra:
        for ef, ename in extra:
            mv(ef, d, ename)
    with open(os.path.join(d, "README.txt"), "w") as f:
        f.write(note + "\n")
    return os.path.exists(d)

make_seed("seeds_0", ["cmaes_V13_result.json"],
          "Graines issues de CMAes_V13_52par_x0V0 (best err=25.32, warm-restart "
          "json inclus). CMA-ES 52 paramètres, x0=défauts V0, sigma 0.08, "
          "2004 sims. Modèle mod52par_complet_v0.")

# --- résultats rGEP -> GEP_seedsN_spanS ---
rgep_runs = [
    (["rgep_err30_result.json", "rgep_VM2_family_err30.csv"], "GEP_seeds0_span5",
     ["rgep_err30_result.json", "rgep_VM2_family_err30.csv"]),
    (["rgep_err20_result.json", "rgep_VM2_family_err20.csv"], "GEP_seeds0_span5_err20",
     ["rgep_err20_result.json", "rgep_VM2_family_err20.csv"]),
    (["rgep_err15_result.json", "rgep_VM2_family_err15.csv"], "GEP_seeds0_span5_err15",
     ["rgep_err15_result.json", "rgep_VM2_family_err15.csv"]),
    (["rgep_err10_result.json", "rgep_VM2_family_err10.csv"], "GEP_seeds0_span5_err10",
     ["rgep_err10_result.json", "rgep_VM2_family_err10.csv"]),
    (["rgep_err5_result.json", "rgep_VM2_family_err5.csv"], "GEP_seeds0_span5_err5",
     ["rgep_err5_result.json", "rgep_VM2_family_err5.csv"]),
    (["rgep_multi30_result.json", "rgep_VM2_family_err30_multi30_new.csv"],
     "GEP_seeds0-139_span5", ["rgep_multi30_result.json"]),
]
n_rgep = 0
for _files, run_dir, keep in rgep_runs:
    if any(mv(f, os.path.join(GEP, run_dir)) for f in keep):
        n_rgep += 1
print(f"Dossiers GEP remplis: {n_rgep}")

# anciens rGEP python V0/VM (modèle 4 neurones, historique)
mv("rgep_python_V0_result.json", os.path.join(GEP, "GEP_ancien_V0"))
mv("rgep_python_V0_family.csv", os.path.join(GEP, "GEP_ancien_V0"))
mv("rgep_VM_result.json", os.path.join(GEP, "GEP_ancien_VM"))
mv("rgep_VM_family.csv", os.path.join(GEP, "GEP_ancien_VM"))
mv("rgep_V2_err10.json", os.path.join(GEP, "GEP_ancien_V2_err10"))
mv("rgep_V2_family_err10.csv", os.path.join(GEP, "GEP_ancien_V2_err10"))
mv("rgep_err2_partial.log", os.path.join(GEP, "GEP_seeds0_span5_err2"))

# x0 historiques (anciens essais CMA) -> dossier fourre-tout x0_hist
x0_hist = [f for f in os.listdir(ROOT) if f.startswith("x0_") and f.endswith(".json")]
for f in x0_hist:
    mv(f, os.path.join(GEP, "seeds_hist_x0"))
print(f"x0 historiques déplacés: {len(x0_hist)}")

# ---------------------------------------------------------------- notes ------
desc = os.path.join(MODEL, "_model_description.txt")
with open(desc, "w") as f:
    f.write(
"Modèle mod52par_complet_v0\n"
"===========================\n"
"Réseau spinal complet en Python pur (backend gep_python_backend.py, "
"équations AnimatLab implémentées à l'identique) contrôlant un coude "
"1-DOF (muscles Hill Flx/Ext).\n"
"\n"
"Caractéristiques:\n"
"- 52 paramètres ajustables: 22 stimulations (14 I_set SET + 8 GO CurrentOn)\n"
"  + 30 g_max de synapses (4 dont_touch: Alpha->PotMuscle x2, Pn->PNPre x2).\n"
"- 20 neurones LIF: 4 MN alpha/Pn, 4 gamma (dyn/stat), 2 PotMuscle (tau 5ms, "
"  relais 1:1), 2 Golgi + 2 Ib (interneurones), 2 IaInt, 2 Renshaw, 2 PNPre.\n"
"- 34 synapses: réflexes myotatiques, réseau Ib (Mileusnic & Loeb II: GTO en "
"  série, 100pps@100N), inhibition réciproque Ia, Renshaw récurrent, PN "
"  (inhibition présynaptique croisée).\n"
"- Conventions Veq (Daniel, 18 oct): excitatrices Veq=0.0, inhibitrices "
"  Veq=-90.0 (20 EXC / 14 INH).\n"
"- Métriques GEP fidèles (gep_metrics.getbehavElts): varmse vs template "
"  adapté HORS pénalités; err = varmse + coactP + otherP; valide si varmse<1.\n"
"- Fichier modèle: Architecture_GEP_python/Scripts/json/V0.json\n"
"- Résultats marquants: CMAes_V13 best err=25.32; rGEP err<10: 52 graines "
"  varmse<1 (zone ampl 13-56°); multi-graines err<30: 278 graines dont 8 "
  "varmse<1 en zone ample 87-105° (2 familles de stratégies distinctes).\n")
print("model_description écrit")

json.dump({"scripts": sorted(moved_scripts)},
          open(os.path.join(SCRIPTS, "_migration_log.json"), "w"), indent=1)
print("Terminé.")
