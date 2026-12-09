"""Balayage tau_aff_ia sur le x0 de Daniel (9 nov, Ib/Renshaw/IaInt coupes).

Teste plusieurs constantes de temps de charge du neurone sensoriel Ia
(filtre 1er ordre comme les Ib) et rapporte err / CMA_err / bhv.
Backend JIT. Script d'investigation -> temporary_tools (convention Scripts).
"""
import os
import sys
import json
import copy

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, ".."))

import cmaes_python as cp  # noqa: E402

RACINE = os.path.join(_HERE, "..", "..", "..")
MODELE = os.path.join(
    RACINE, "Architecture_GEP_python", "Simulations",
    "mod52IaIbNew_IaG5_pm5")
V0 = os.path.join(MODELE, "json", "V0.json")
X0 = os.path.join(MODELE, "GEP", "x0_v7_ok_261109_14h49.json")

TAUS = [0.0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.1]


def main():
    x0 = json.load(open(X0))
    v0_base = json.load(open(V0))
    print("n params x0:", len(x0))
    results = []
    for tau in TAUS:
        v0 = copy.deepcopy(v0_base)
        v0["globals_parameters"]["tau_aff_ia"] = tau
        tmp = os.path.join(MODELE, "json", "_V0_tau_test.json")
        json.dump(v0, open(tmp, "w"))
        res = cp.evaluate_worker(
            (x0, 5.0, 10.0, 100.0, 60.0, True, tmp))
        b = res.get("bhv", {})
        print("tau=%5.0f ms | ok=%s err=%9.2f CMA=%10.2f | ampl=%7.2f "
              "speed=%6.1f dur=%5.2f oscil2=%7.2f coactP=%9.1f"
              % (tau * 1000, res.get("ok"), res.get("err", -1),
                 res.get("CMA_err", -1), b.get("amplitude", -1),
                 b.get("max_speed", -1), b.get("duration", -1),
                 b.get("oscil2", -1), res.get("coactP", -1)))
        results.append((tau, res))
    json.dump([(t, r) for t, r in results], open(
        os.path.join(MODELE, "GEP", "x0_runs",
                     "balayage_tau_aff_ia.json"), "w"))


if __name__ == "__main__":
    main()
