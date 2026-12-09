#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_damping.py — Test de damping musculaire plus élevé (Daniel, 28 oct)
pour amortir l'oscillation à 5 Hz.

B actuel = 1.0 (viscosité du muscle Hill, Ns/m) dans les 2 muscles.
La tension suit: dT/dt = Kse/B * (B*dL - (1+Kpe/Kse)*T + A)
-> B plus grand = réponse de tension plus lente = filtrage passe-bas.

Protocole: B = 1, 2, 4, 8, 16 -> pour chaque valeur:
 - sim de la graine err<1 (run 904)
 - FFT passe-haut du T_Ext et de FlxAlpha en POST [7,10]s: amplitude du
   pic de tremblement à ~5 Hz
 - comportement: err, ampl, startangle (le mouvement doit rester valide)
"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import gep_backend as gpb
from cmaes_python import evaluate_worker
import numpy as np

MODEL = '../Simulations/mod52par_with_Ia_Ib/json/V0.json'
SEEDS = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/seeds_err1.json'
OUT = '../Simulations/mod52par_with_Ia_Ib/GEP/CMAes_graine305/essai_damping.json'

d = json.load(open(SEEDS))
p0 = d['seeds'][0]          # run 904, err 0.2171


def fft_tremblement(x, t, t0=7.0, t1=10.0, fmin=2.0):
    dt = t[1] - t[0]
    m = (t >= t0) & (t < t1)
    x = np.asarray(x)[m].astype(float)
    w = int(0.3 / dt)
    kernel = np.ones(w) / w
    slow = np.convolve(x, kernel, mode='same')
    x_hp = x - slow
    x_hp = x_hp - np.mean(x_hp)
    win = np.hanning(len(x_hp))
    xf = np.fft.rfft(x_hp * win)
    freqs = np.fft.rfftfreq(len(x_hp), dt)
    amp = np.abs(xf)
    mask = freqs >= fmin
    i = int(np.argmax(amp * mask))
    return float(freqs[i]), float(amp[i] * mask[i])


def startangle(traj):
    t = traj["time"]
    return float(traj["angle_deg"][(t >= 4.95) & (t < 5.0)][0])


def main():
    results = []
    for B in (1.0, 2.0, 4.0, 8.0, 16.0):
        p = copy.deepcopy(p0)
        p['FlxMuscle.B'] = B
        p['ExtMuscle.B'] = B
        # 1) FFT du tremblement (besoin de collecte): sim directe
        b = gpb.PyBackend(MODEL)
        b.set_params(p)
        traj = b.run()
        t = traj['time']
        f_flx, a_flx = fft_tremblement(traj['muscles']['FlxMuscle'], t)
        f_ext, a_ext = fft_tremblement(traj['muscles']['ExtMuscle'], t)
        # 2) comportement via le worker (err/validité)
        r = evaluate_worker((p, 5.0, 10.0, 100.0, 60.0))
        bhv = r['bhv']
        sa = float(traj['angle_deg'][(t >= 4.95) & (t < 5.0)][0])
        results.append({"B": B, "f_tremblement_Flx": f_flx,
                        "amp_tremblement_Flx": a_flx,
                        "amp_tremblement_Ext": a_ext,
                        "err": r['err'], "varmse": r.get('varmse'),
                        "coactP": r['coactP'],
                        "amplitude": bhv.get('amplitude'),
                        "startangle": sa})
        print(f"B={B:5.1f}: tremblement {f_flx:5.1f} Hz "
              f"amp Flx={a_flx:9.0f} Ext={a_ext:9.0f} | "
              f"err={r['err']:8.3f} varmse={r.get('varmse'):8.3f} "
              f"ampl={bhv.get('amplitude', 0):5.1f}° start={sa:5.1f}°",
              flush=True)

    print("\n--- Synthèse ---")
    a1 = results[0]['amp_tremblement_Flx']
    for r in results:
        gain = r['amp_tremblement_Flx'] / a1 if a1 else 0
        print(f"  B={r['B']:5.1f}: amp tremblement relative={gain:5.2f}x | "
              f"err={r['err']:.3f} ampl={r['amplitude']:.1f}°")
    json.dump(results, open(OUT, 'w'), indent=1)
    print("sauvegardé:", OUT)


if __name__ == "__main__":
    main()
