#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cluster_familles.py — Analyse par CLUSTERS des familles de comportements
d'un rGEP (la demande Daniel 8 déc).

Principe :
  1. charge les comportements valides d'un result.json (ou du csv autonome) ;
  2. construit la matrice des FEATURES au choix :
       - "comportement" : les métriques bhv (amplitude, vmax, durée, ...)
       - "parametres"   : les 52 paramètres du réseau (normalisés)
       - "les2"         : les deux concaténés
  3. standardise (z-score), réduit en 2D (PCA) pour la visualisation ;
  4. clusterise par MiniBatchKMeans (rapide sur 100 000+ points) avec :
       - soit un nombre de familles imposé (--k 8)
       - soit la détection automatique du coude (scores silhouette sur
         une sous-échantillon, k balayé de 2 à --kmax)
  5. sorties :
       - le PNG : les clusters en 2D (PCA), colorés, le centroïde de chaque
         famille marqué, le fond gris foncé (les figures Daniel) ;
       - le CSV : chaque run avec son numéro de cluster ;
       - le TXT : le résumé de chaque famille (taille, amplitude/vmax
         moyens, les paramètres caractéristiques = les plus éloignés de
         la moyenne globale).

Usage Spyder :
  import cluster_familles as cf
  cf.main()                          # dialog fichier + kmeans k automatique
  cf.main(json_result=r"...\rGEP_...\_result.json", mode="comportement", k=8)
  cf.main(json_result=..., methode="hdbscan")            # par densité
  cf.main(json_result=..., methode="dbscan", eps=0.5)    # eps imposé

CLI :
  python cluster_familles.py --json <result.json> [--mode comportement|parametres|les2]
                             [--methode kmeans|dbscan|hdbscan] [--k N] [--eps E]
                             [--min-samples N] [--err-thr 1]
"""
import sys, os, json, argparse

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import numpy as np
import matplotlib
matplotlib.use("Agg")                  # PNG seuls (pas de backend interactif)
import matplotlib.pyplot as plt

# les métriques bhv utilisées comme features "comportement"
BHV_KEYS = ["amplitude", "max_speed", "duration", "startangle", "endangle",
            "oscil1", "oscil2", "endMvt2T"]


# ---------------------------------------------------------------------------
# Chargement
# ---------------------------------------------------------------------------

def charge_valides(json_result, err_thr=1.0):
    """Les runs valides + la matrice des features brutes."""
    d = json.load(open(json_result))
    runs = d.get("all_runs", [])
    valides = [r for r in runs
               if r.get("err", 1e9) < err_thr
               and r.get("bhv", {}).get("ok")
               and r.get("params")]
    print(f"{os.path.basename(json_result)}: {len(runs)} runs, "
          f"{len(valides)} valides (err<{err_thr}, ok)")
    return valides


def matrice_features(valides, mode="comportement"):
    """La matrice (n_runs, n_features) selon le mode."""
    bhv = np.array([[r["bhv"].get(k, 0.0) or 0.0 for k in BHV_KEYS]
                    for r in valides], dtype=float)
    if mode == "comportement":
        feats, noms = bhv, list(BHV_KEYS)
    elif mode == "parametres":
        noms = sorted(valides[0]["params"].keys())
        feats = np.array([[r["params"][n] for n in noms] for r in valides],
                         dtype=float)
    else:                                  # "les2"
        noms_p = sorted(valides[0]["params"].keys())
        par = np.array([[r["params"][n] for n in noms_p] for r in valides],
                       dtype=float)
        # standardiser chaque bloc AVANT concaténer (les échelles diffèrent)
        bhv_s = (bhv - bhv.mean(0)) / (bhv.std(0) + 1e-12)
        par_s = (par - par.mean(0)) / (par.std(0) + 1e-12)
        feats = np.hstack([bhv_s, par_s])
        noms = list(BHV_KEYS) + noms_p
    return feats, noms


# ---------------------------------------------------------------------------
# Clustering
# ---------------------------------------------------------------------------

def choisir_k(X, kmax=12, echant=8000, seed=0):
    """Le coude par silhouette sur un sous-échantillon (k de 2 à kmax)."""
    from sklearn.cluster import MiniBatchKMeans
    from sklearn.metrics import silhouette_score
    rng = np.random.RandomState(seed)
    idx = rng.choice(len(X), size=min(echant, len(X)), replace=False)
    Xs = X[idx]
    scores = {}
    for k in range(2, kmax + 1):
        km = MiniBatchKMeans(n_clusters=k, random_state=seed,
                             batch_size=2048, n_init=10)
        lab = km.fit_predict(Xs)
        s = silhouette_score(Xs, lab)
        scores[k] = s
        print(f"  k={k:2d}: silhouette={s:.4f}")
    k_best = max(scores, key=scores.get)
    print(f"  -> k retenu: {k_best} (silhouette max)")
    return k_best, scores


def clusterise(X, k=None, seed=0, methode="kmeans", eps=None, min_samples=10):
    """Le clustering selon la méthode choisie.

    - "kmeans" : MiniBatchKMeans (k obligatoire — sphères, rapide) ;
    - "dbscan" : DBSCAN par densité (eps = le rayon de voisinage ;
      min_samples = le nb minimal de voisins pour un point cœur).
      Les points hors cluster = label -1 (les "outliers" — ils restent
      dans les sorties mais sont tracés en gris) ;
      si eps=None : estimé par le coude de la distance au min_samples-ième
      voisin (la méthode de la "genouillère" de Ester et al. 1996).
    - "hdbscan" : HDBSCAN (DBSCAN hiérarchique — pas d'eps à deviner,
      gère les densités variables; min_cluster_size remplace min_samples).
    Retourne (labels, modele)."""
    if methode == "kmeans":
        from sklearn.cluster import MiniBatchKMeans
        km = MiniBatchKMeans(n_clusters=k, random_state=seed, batch_size=4096,
                             n_init=10)
        labels = km.fit_predict(X)
        return labels, km
    if methode == "dbscan":
        from sklearn.cluster import DBSCAN
        from sklearn.neighbors import NearestNeighbors
        if eps is None:
            # la genouillère : la distance au min_samples-ième voisin,
            # médiane des distances triées sur un sous-échantillon
            rng = np.random.RandomState(seed)
            idx = rng.choice(len(X), size=min(10000, len(X)), replace=False)
            nn = NearestNeighbors(n_neighbors=min_samples)
            nn.fit(X[idx])
            dist, _ = nn.kneighbors(X[idx])
            d_k = np.sort(dist[:, -1])
            eps = float(np.median(d_k))
            print(f"  eps estimé (genouillère, médiane): {eps:.4f}")
        db = DBSCAN(eps=eps, min_samples=min_samples, n_jobs=-1)
        labels = db.fit_predict(X)
        n_out = int((labels == -1).sum())
        n_cl = len(set(labels)) - (1 if -1 in labels else 0)
        print(f"  DBSCAN: {n_cl} familles, {n_out} outliers "
              f"({100*n_out/len(labels):.1f} %)")
        return labels, db
    if methode == "hdbscan":
        from sklearn.cluster import HDBSCAN
        hdb = HDBSCAN(min_cluster_size=min_samples * 10, n_jobs=-1)
        labels = hdb.fit_predict(X)
        n_out = int((labels == -1).sum())
        n_cl = len(set(labels)) - (1 if -1 in labels else 0)
        print(f"  HDBSCAN: {n_cl} familles, {n_out} outliers "
              f"({100*n_out/len(labels):.1f} %)")
        return labels, hdb
    raise ValueError(f"méthode inconnue: {methode}")


# ---------------------------------------------------------------------------
# Sorties
# ---------------------------------------------------------------------------

def resume_familles(valides, labels, noms_features, X, out_txt):
    """Le résumé texte : pour chaque famille, la taille, les bhv moyens et
    les 8 paramètres les plus caractéristiques (|z| max vs la moyenne globale).
    DBSCAN/HDBSCAN : le label -1 = les outliers (rapportés séparément)."""
    labels = np.asarray(labels)
    glo_mean = X.mean(axis=0)
    glo_std = X.std(axis=0) + 1e-12
    cl_labels = sorted(set(labels) - {-1})
    lignes = ["RÉSUMÉ DES FAMILLES (clusters)",
              "=" * 70,
              f"{len(valides)} comportements, {len(cl_labels)} familles"]
    if -1 in labels:
        n_out = int((labels == -1).sum())
        lignes.append(f"(+ {n_out} outliers hors famille, label -1, "
                      f"{100*n_out/len(labels):.1f} %)")
    lignes.append("")
    for c in cl_labels:
        m = labels == c
        n = int(m.sum())
        amps = [valides[i]["bhv"]["amplitude"] for i in np.where(m)[0]]
        vmax = [valides[i]["bhv"]["max_speed"] for i in np.where(m)[0]]
        # les features les plus caractéristiques de la famille (|z| max)
        z = (X[m].mean(axis=0) - glo_mean) / glo_std
        ordre = np.argsort(-np.abs(z))[:8]
        lignes.append(f"FAMILLE {c} — {n} comportements "
                      f"({100*n/len(valides):.1f} %)")
        lignes.append(f"  amplitude moy {np.mean(amps):.1f}° "
                      f"[{min(amps):.1f}-{max(amps):.1f}], "
                      f"vmax moy {np.mean(vmax):.0f}°/s")
        lignes.append("  caractéristique: " +
                      ", ".join(f"{noms_features[i]} ({z[i]:+.2f}σ)"
                                for i in ordre))
        lignes.append("")
    open(out_txt, "w", encoding="utf-8").write("\n".join(lignes))
    print("résumé:", out_txt)
    return "\n".join(lignes)


def trace_pca(X2, labels, out_png, titre):
    """La carte des clusters en 2D (PCA), fond gris foncé (figures Daniel).
    DBSCAN/HDBSCAN : les outliers (label -1) en gris clair, petits."""
    fig, ax = plt.subplots(figsize=(11, 8))
    fig.patch.set_facecolor("0.25")
    ax.set_facecolor("0.25")
    if -1 in labels:
        m = labels == -1
        ax.scatter(X2[m, 0], X2[m, 1], s=3, color="0.6", alpha=.35,
                   label=f"outliers ({int(m.sum())})")
    cl_labels = sorted(set(labels) - {-1})
    cmap = plt.get_cmap("tab20", max(len(cl_labels), 1))
    for i, c in enumerate(cl_labels):
        m = labels == c
        ax.scatter(X2[m, 0], X2[m, 1], s=4, color=cmap(i % 20), alpha=.6,
                   label=f"famille {c} ({int(m.sum())})")
    ax.set_xlabel("PCA 1", color="w", fontsize=11)
    ax.set_ylabel("PCA 2", color="w", fontsize=11)
    ax.tick_params(colors="w")
    for s in ax.spines.values():
        s.set_color("0.7")
    ax.grid(alpha=.25, color="0.6")
    ax.set_title(titre, color="w", fontsize=10)
    ax.legend(markerscale=3, facecolor="0.25", labelcolor="w", fontsize=8,
              loc="best")
    fig.tight_layout()
    fig.savefig(out_png, dpi=110)
    plt.close(fig)
    print("PNG:", out_png)
    if os.name == "nt":
        try:
            os.startfile(out_png)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def analyse(json_result, mode="comportement", k=None, kmax=12, err_thr=1.0,
            outdir=None, seed=0, methode="kmeans", eps=None, min_samples=10):
    """L'analyse complète : charge, clusterise, écrit PNG + CSV + TXT.
    Retourne (labels, valides, k)."""
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    valides = charge_valides(json_result, err_thr)
    if len(valides) < 10:
        print("trop peu de valides pour un clustering")
        return None, valides, None

    X, noms = matrice_features(valides, mode)
    X = StandardScaler().fit_transform(X)

    if methode == "kmeans":
        if k is None:
            print("détection du nombre de familles (coude/silhouette) :")
            k, scores = choisir_k(X, kmax=kmax, seed=seed)
        print(f"clustering MiniBatchKMeans k={k} sur {len(X)} points "
              f"({len(noms)} features, mode={mode})")
    else:
        print(f"clustering {methode.upper()} sur {len(X)} points "
              f"({len(noms)} features, mode={mode})")
    labels, modele = clusterise(X, k=k, seed=seed, methode=methode,
                                eps=eps, min_samples=min_samples)
    k_eff = len(set(labels) - {-1})         # le nb de familles réel

    # la projection 2D pour la figure
    X2 = PCA(n_components=2, random_state=seed).fit_transform(X)

    if outdir is None:
        outdir = os.path.join(os.path.dirname(os.path.abspath(json_result)),
                              f"clusters_{mode}_{methode}")
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(json_result))[0]

    titre = (f"{base}\n{len(valides)} valides — {k_eff} familles "
             f"({methode}, mode {mode}, PCA 2D)")
    trace_pca(X2, labels, os.path.join(outdir, "clusters_pca.png"), titre)
    resume_familles(valides, labels, noms, X,
                    os.path.join(outdir, "RESUME_FAMILLES.txt"))

    # le csv : chaque run avec son cluster
    import csv as _csv
    out_csv = os.path.join(outdir, "clusters_runs.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f)
        w.writerow(["sim_nb", "cluster", "err", "amplitude", "max_speed"])
        for r, c in zip(valides, labels):
            b = r["bhv"]
            w.writerow([r.get("sim_nb"), int(c), round(r["err"], 4),
                        round(b["amplitude"], 2), round(b["max_speed"], 1)])
    print("csv:", out_csv)
    print(f"\n{k_eff} familles -> {outdir}")
    return labels, valides, k_eff


def main(json_result=None, mode="comportement", k=None, kmax=12,
         err_thr=1.0, outdir=None, methode="kmeans", eps=None,
         min_samples=10):
    if json_result is None:
        import carte_comportements_param as ccp
        json_result = ccp._dialog_fichier()
        if not json_result:
            print("aucun fichier choisi — fin")
            return None
    return analyse(json_result, mode=mode, k=k, kmax=kmax, err_thr=err_thr,
                   outdir=outdir, methode=methode, eps=eps,
                   min_samples=min_samples)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--json", help="le result.json (sinon dialog fichier)")
    ap.add_argument("--mode", choices=["comportement", "parametres", "les2"],
                    default="comportement")
    ap.add_argument("--methode", choices=["kmeans", "dbscan", "hdbscan"],
                    default="kmeans",
                    help="l'algorithme de clustering (défaut kmeans)")
    ap.add_argument("--k", type=int, default=None,
                    help="kmeans: le nombre de familles (sinon détection auto)")
    ap.add_argument("--kmax", type=int, default=12)
    ap.add_argument("--eps", type=float, default=None,
                    help="dbscan: le rayon de voisinage (sinon genouillère)")
    ap.add_argument("--min-samples", type=int, default=10,
                    help="dbscan/hdbscan: le nb minimal de voisins/points")
    ap.add_argument("--err-thr", type=float, default=1.0)
    a = ap.parse_args()
    main(json_result=a.json, mode=a.mode, k=a.k, kmax=a.kmax,
         err_thr=a.err_thr, methode=a.methode, eps=a.eps,
         min_samples=a.min_samples)
