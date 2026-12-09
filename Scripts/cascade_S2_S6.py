# -*- coding: utf-8 -*-
"""Cascade Poulie_AnimatLab, etages S2-S6, depuis cascade_S1_final.json
(le S1 etant termine par les reprises v1+v5: 576 valides err<20).

S2 span5 thr15, S3 span2 thr10, S4 span1.5 thr5, S5 span1.2 thr2, S6 span1 thr1.
Chaque etage repart des comportements de l'etage precedent avec
err < errThr de l'etage courant.

NB: les S2/S3 du 24 nov (partis de l'ancien S1 a 406 valides) sont refaits
depuis la famille S1 complete (576 valides).

WORKERS=6: coexistence avec rgep_ph1000 (12 workers) sur la VM 12 coeurs.
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(BASE, "..", "Simulations",
                     "mod52_Ia_G5_pm5_Tau83_Poulie_AnimatLab", "json", "V0.json")
GEP = os.path.join(BASE, "..", "Simulations",
                   "mod52_Ia_G5_pm5_Tau83_Poulie_AnimatLab", "GEP")
S1_FINAL = os.path.join(GEP, "cascade_S1_final.json")
NB_EXT = 1000
NB_PER = 50
WORKERS = 6


def sp(x):
    return str(x).replace(".", "")


prev_out = S1_FINAL
t_cascade = time.time()

stages = [(5.0, 15.0, 2), (2.0, 10.0, 3), (1.5, 5.0, 4),
          (1.2, 2.0, 5), (1.0, 1.0, 6)]
for span, thr, i in stages:
    out = os.path.join(GEP, "cascade_S%d_span%s_thr%s.json" % (i, sp(span), sp(thr)))
    d = json.load(open(prev_out))
    ok_seeds = [r["params"] for r in d["all_runs"] if r["err"] < thr]
    sf = os.path.join(GEP, "cascade_S%d_seeds.json" % i)
    json.dump({"seeds": ok_seeds}, open(sf, "w"))
    x0 = sf
    print("[%d] %d graines err<%s depuis %s" % (i, len(ok_seeds), thr,
          os.path.basename(prev_out)), flush=True)
    if not ok_seeds:
        print("[%d] AUCUNE graine -> cascade stoppee" % i, flush=True)
        sys.exit(1)
    print("[%d] DEBUT span=%s errThr=%s nb_per_iter=%d workers=%d -> %s" %
          (i, span, thr, NB_PER, WORKERS, os.path.basename(out)), flush=True)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(BASE, "rgep_python.py"),
                        "--model", MODEL, "--x0", x0, "--out", out,
                        "--nb-extend", str(NB_EXT), "--span", str(span),
                        "--nb-per-iter", str(NB_PER), "--workers", str(WORKERS),
                        "--rate", "1000", "--jit", "--err-thr", str(thr)])
    if r.returncode != 0:
        print("[%d] ERREUR rGEP code %d -> cascade stoppee" % (i, r.returncode),
              flush=True)
        sys.exit(1)
    d = json.load(open(out))
    n_fam = len([r for r in d["all_runs"] if r["err"] < thr])
    print("[%d] FIN en %.0f min | %d sims | famille err<%s: %d" %
          (i, (time.time() - t0) / 60, d["total_sims"], thr, n_fam), flush=True)
    prev_out = out
print("CASCADE S2-S6 TERMINEE en %.1f h" % ((time.time() - t_cascade) / 3600),
      flush=True)
