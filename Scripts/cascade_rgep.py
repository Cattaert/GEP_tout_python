"""Cascade de rGEP (Daniel 18 nov): pieger les nouveaux mecanismes imparfaits
puis les affiner de stage en stage.

6 etages de 1000 expands, span/errThr decroissants:
  S1 span10 thr20, S2 span5 thr15, S3 span2 thr10, S4 span1.5 thr5,
  S5 span1.2 thr2, S6 span1 thr1.
Chaque etage repart des comportements de l'etage precedent avec
err < errThr de l'etage courant. nb_per_iter 20 (faisabilite: ~5-6 h/etage
sur la VM a ~0.94 s/sim, ~33 h total).
"""
import json, subprocess, sys, os, time

BASE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(BASE, "..", "Simulations",
                      "mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab", "json", "V0.json")
GEP = os.path.join(BASE, "..", "Simulations",
                   "mod52_Ia_G5_pm5_Tau83_Geom3D_AnimatLab", "GEP")
X0DC = os.path.join(GEP, "x0_geom3d_base3DC.json")
stages = [(10.0, 20.0), (5.0, 15.0), (2.0, 10.0),
          (1.5, 5.0), (1.2, 2.0), (1.0, 1.0)]
NB_EXT = 1000
NB_PER = 20

def sp(x):
    return str(x).replace(".", "")

prev_out = None
t_cascade = time.time()
for i, (span, thr) in enumerate(stages, 1):
    out = os.path.join(GEP, f"cascade_S{i}_span{sp(span)}_thr{sp(thr)}.json")
    if prev_out is None:
        x0 = X0DC
    else:
        d = json.load(open(prev_out))
        ok_seeds = [r["params"] for r in d["all_runs"] if r["err"] < thr]
        sf = os.path.join(GEP, f"cascade_S{i}_seeds.json")
        json.dump({"seeds": ok_seeds}, open(sf, "w"))
        x0 = sf
        print(f"[S{i}] {len(ok_seeds)} graines err<{thr} depuis {os.path.basename(prev_out)}",
              flush=True)
        if not ok_seeds:
            print(f"[S{i}] AUCUNE graine -> cascade stoppee", flush=True)
            sys.exit(1)
    print(f"[S{i}] DEBUT span={span} errThr={thr} nb_per_iter={NB_PER} -> "
          f"{os.path.basename(out)}", flush=True)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(BASE, "rgep_python.py"),
                        "--model", MODEL, "--x0", x0, "--out", out,
                        "--nb-extend", str(NB_EXT), "--span", str(span),
                        "--nb-per-iter", str(NB_PER), "--workers", "12",
                        "--rate", "1000", "--jit", "--err-thr", str(thr)])
    if r.returncode != 0:
        print(f"[S{i}] ERREUR rGEP code {r.returncode} -> cascade stoppee",
              flush=True)
        sys.exit(1)
    d = json.load(open(out))
    n_fam = len([r for r in d["all_runs"] if r["err"] < thr])
    print(f"[S{i}] FIN en {(time.time()-t0)/60:.0f} min | "
          f"{d['total_sims']} sims | famille err<{thr}: {n_fam}", flush=True)
    prev_out = out
print(f"CASCADE TERMINEE en {(time.time()-t_cascade)/3600:.1f} h", flush=True)
