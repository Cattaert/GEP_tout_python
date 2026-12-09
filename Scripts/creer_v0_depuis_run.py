#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
creer_v0_depuis_run.py — Crée un V0.json instancié avec les paramètres d'un
run choisi dans un fichier résultat (cmaes_..._result.json, rgep_..._result.json,
carte_reference_err1.json — tout fichier avec une liste "all_runs").

Le résultat:
  - copie fidèle du modèle V0.json d'origine
  - avec les 52 ajustables du run écrits à leur place (via le mapping
    PARAM_MAP du backend: "<Neuron>.I_set" -> descending_commands/neuron/...,
    "<Syn>.g_max" -> synapse/<Syn>/params/g_max)
  - directement chargeable par PyBackend, run_behaviour.py ou les scripts
    d'optimisation (--model)

Usage (console ou Spyder, depuis Scripts/):
  python creer_v0_depuis_run.py --result <resultat.json> --num 0
  python creer_v0_depuis_run.py --result <resultat.json> --num best
  options: --model <V0.json> (défaut mod52par_with_Ia_Ib), --out <chemin>
           (défaut: <dossier du result>/V0_run<num>.json)
"""
import sys, os, json, argparse, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import gep_backend as gpb

SIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Simulations")
DEFAULT_MODEL = os.path.join(SIM, "mod52par_with_Ia_Ib", "json", "V0.json")


def get_runs(result_path):
    """Extrait la liste des runs d'un fichier résultat."""
    d = json.load(open(result_path))
    if "all_runs" in d:                       # rGEP / CMA station / carte
        return d["all_runs"], d
    if isinstance(d, list):                   # liste brute de runs
        return d, {"all_runs": d}
    raise SystemExit(f"pas de 'all_runs' dans {result_path} "
                     f"(clés: {list(d.keys())})")


def apply_params_to_json(model_dic, backend, params):
    """Écrit chaque paramètre dans le json à son chemin de mapping.
    Retourne le json modifié (copie profonde)."""
    out = copy.deepcopy(model_dic)
    for name, value in params.items():
        if name not in backend.mapping:
            print(f"  AVERTISSEMENT: {name} hors mapping, ignoré")
            continue
        path = backend.mapping[name]
        sub = out
        for k in path[:-1]:
            sub = sub[k]
        sub[path[-1]] = float(value)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True,
                    help="fichier résultat (all_runs)")
    ap.add_argument("--num", required=True,
                    help="index du run dans all_runs, ou 'best' (err minimal)")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="json modèle à instancier (défaut mod52par_with_Ia_Ib)")
    ap.add_argument("--out", default=None,
                    help="json de sortie (défaut: V0_run<num>.json à côté du result)")
    args = ap.parse_args()

    runs, _ = get_runs(args.result)
    # choix du run
    if args.num == "best":
        idx = min(range(len(runs)), key=lambda i: runs[i].get("err", 1e9))
    else:
        idx = int(args.num)
    if not 0 <= idx < len(runs):
        print(f"num={args.num} hors gamme: 0..{len(runs)-1}")
        for i, r in enumerate(runs):
            b = r.get("bhv", {})
            print(f"  {i:3d}: err={r.get('err')} ampl={b.get('amplitude')}")
        return
    run = runs[idx]
    params = run["params"]
    print(f"run {idx} de {os.path.basename(args.result)}: "
          f"err={run.get('err')} varmse={run.get('varmse')} "
          f"ampl={run.get('bhv', {}).get('amplitude')}° "
          f"vitesse={run.get('bhv', {}).get('max_speed')}°/s "
          f"({len(params)} paramètres)")

    # mapping des noms -> chemins json
    backend = gpb.PyBackend(args.model)
    adj = set(backend.get_adjustable_params())
    manquants = [n for n in params if n not in adj]
    if manquants:
        print(f"  AVERTISSEMENT: {len(manquants)} paramètres hors ajustables: "
              f"{manquants[:5]}")

    model_dic = json.load(open(args.model))
    out_dic = apply_params_to_json(model_dic, backend, params)

    # sortie
    if args.out:
        out_path = args.out
    else:
        out_path = os.path.join(os.path.dirname(os.path.abspath(args.result)),
                                f"V0_run{idx}.json")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    json.dump(out_dic, open(out_path, "w"), indent=1)
    print("écrit:", out_path)

    # VÉRIFICATION: recharger le json créé et relire les 52 ajustables
    b2 = gpb.PyBackend(out_path)
    names = sorted(b2.get_adjustable_params())
    ecart_max = 0.0
    for n in names:
        path = b2.mapping[n]
        sub = out_dic
        for k in path:
            sub = sub[k]
        attendu = float(params.get(n, sub))   # si absent du run: valeur du modèle
        ecart_max = max(ecart_max, abs(float(sub) - attendu))
    print(f"vérification: {len(names)} ajustables relus, "
          f"écart max={ecart_max:.3g} "
          f"{'OK ✓' if ecart_max == 0 else '** ÉCART **'}")


if __name__ == "__main__":
    main()
