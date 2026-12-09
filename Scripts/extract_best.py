import json, sys
"""Extrait la meilleure graine (err min) d'un résultat rGEP/CMA vers un json
{param: valeur réelle} utilisable comme --x0 du rGEP suivant."""
src, dst = sys.argv[1], sys.argv[2]
d = json.load(open(src))
if "family" in d and d["family"]:
    best = min(d["family"], key=lambda f: f["err"])
elif "best" in d and "params" in d.get("best", {}):
    best = d["best"]
else:
    raise SystemExit("extract_best: ni family ni best dans %s" % src)
params = best["params"]
json.dump(params, open(dst, "w"), indent=1)
info = " ".join("%s=%.4f" % (k, best[k]) for k in ("err", "varmse") if k in best)
b = best.get("bhv", {})
print("extract_best: %s -> %s | %s | ampl=%.0f speed=%.0f" %
      (src, dst, info, b.get("amplitude", 0), b.get("max_speed", 0)))
