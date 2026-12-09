#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bench_dt.py — Banc d'essai du pas de simulation (demande Daniel, 30 oct).

Compare le même jeu de graines à différents pas (dt) en créant des variantes
du V0.json (globals_parameters.dt). Pour chaque dt et chaque graine:
  - err (varr_err rGEP), varmse, CMA_err
  - amplitude, max_speed, startangle, coactP
  - temps de calcul par sim
Critère: err doit rester <1 et proche de la référence dt=10 µs; les
comportements (amplitude/vitesse) ne doivent pas se dégrader.

Usage: python bench_dt.py [--dts 10,20,50,100,200] [--nseeds 4]
"""
import sys, os, json, time, random, copy, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

MODEL0 = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
CARTE = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/carte_reference_err1.json'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts", default="10,20,50,100,200",
                    help="pas à tester en µs, séparés par virgules")
    ap.add_argument("--nseeds", type=int, default=4)
    args = ap.parse_args()
    dts = [int(x) for x in args.dts.split(",")]

    import gep_backend as gpb  # noqa: F401 (charge les composantes)
    import cmaes_python as cma

    d0 = json.load(open(MODEL0))
    print(f"dt de référence dans V0.json: "
          f"{d0['globals_parameters']['dt']*1e6:.0f} µs", flush=True)

    # variantes de json par dt
    variantes = {}
    for dt_us in dts:
        d = copy.deepcopy(d0)
        d['globals_parameters']['dt'] = dt_us * 1e-6
        path = f"/tmp/V0_dt{dt_us}.json"
        json.dump(d, open(path, 'w'))
        variantes[dt_us] = path

    # graines: 2 meilleures + 2 aléatoires + la pire (si nseeds>=5)
    carte = json.load(open(CARTE))
    runs = carte['all_runs']
    tries = sorted(range(len(runs)), key=lambda i: runs[i]['err'])
    idx = tries[:2] + random.Random(11).sample(range(len(runs)),
                                               max(0, args.nseeds - 3))
    if args.nseeds >= 4:
        idx = idx + [tries[-1]]
    print(f"graines testées: {idx} (err carte: "
          f"{[round(runs[i]['err'],4) for i in idx]})\n", flush=True)

    resultats = {}
    for dt_us in dts:
        cma.MODEL_PATH = variantes[dt_us]
        lignes = []
        t0 = time.time()
        for i in idx:
            r = runs[i]
            t1 = time.time()
            res = cma.evaluate_worker((r['params'], 5.0, 10.0, 100.0, 60.0))
            dt_wall = time.time() - t1
            lignes.append({
                "run": i,
                "err": res.get("err"), "varmse": res.get("varmse"),
                "CMA_err": res.get("CMA_err"), "coactP": res.get("coactP"),
                "ampl": res["bhv"]["amplitude"],
                "speed": res["bhv"]["max_speed"],
                "start": res["bhv"]["startangle"],
                "wall": dt_wall,
            })
            print(f"  dt={dt_us:3d}µs run {i:3d}: err={res.get('err'):9.4f} "
                  f"varmse={res.get('varmse'):8.4f} "
                  f"ampl={res['bhv']['amplitude']:6.1f}° "
                  f"v={res['bhv']['max_speed']:5.1f}°/s "
                  f"start={res['bhv']['startangle']:5.1f}° "
                  f"coactP={res.get('coactP'):.3f} "
                  f"[{dt_wall:.1f}s]", flush=True)
        resultats[dt_us] = lignes
        tot = time.time() - t0
        print(f"  -> dt={dt_us}µs: {tot/len(idx):.1f} s/sim en moyenne\n",
              flush=True)

    # ---------------- synthèse comparative ----------------
    print("=" * 78)
    print(f"{'dt':>6} | {'err min':>8} {'err max':>8} | {'Δampl max':>10} "
          f"{'Δvitesse max':>13} | {'s/sim':>6} {'gain':>6}")
    print("-" * 78)
    ref = resultats[dts[0]]
    t_ref = sum(l['wall'] for l in ref) / len(ref)
    for dt_us in dts:
        ls = resultats[dt_us]
        errs = [l['err'] for l in ls]
        d_ampl = max(abs(l['ampl'] - r['ampl'])
                     for l, r in zip(ls, ref))
        d_speed = max(abs(l['speed'] - r['speed'])
                      for l, r in zip(ls, ref))
        t_moy = sum(l['wall'] for l in ls) / len(ls)
        gain = t_ref / t_moy
        print(f"{dt_us:5d}µ | {min(errs):8.4f} {max(errs):8.4f} | "
              f"{d_ampl:9.2f}° {d_speed:12.2f}°/s | {t_moy:6.1f} {gain:5.1f}x")

    # verdict
    print("\nVERDICT par dt (err<1 conservé ET comportement ~identique):")
    for dt_us in dts[1:]:
        ls = resultats[dt_us]
        errs_ok = all(l['err'] < 1.0 for l in ls)
        d_ampl = max(abs(l['ampl'] - r['amplit']) if False else
                     abs(l['ampl'] - r['ampl'])
                     for l, r in zip(ls, ref))
        d_speed = max(abs(l['speed'] - r['speed']) for l, r in zip(ls, ref))
        ok = errs_ok and d_ampl < 2.0 and d_speed < 5.0
        print(f"  dt={dt_us:3d}µs: {'OK' if ok else 'DÉGRADÉ'} "
              f"(err<1: {'oui' if errs_ok else 'NON'}, Δampl={d_ampl:.2f}°, "
              f"Δv={d_speed:.2f}°/s)")


if __name__ == "__main__":
    main()
