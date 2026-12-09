"""Figure comparative des variantes mecaniques: angle(t) post-GO + cible AnimatLab."""
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_HERE = os.path.dirname(os.path.abspath(__file__))
res = np.load(os.path.join(_HERE, "variantes_mecanique_resultats.npy"),
              allow_pickle=True).item()

fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
for ax, gname in zip(axes, ["20h09", "14h49"]):
    for vname in ["BASE", "I_x2", "I_x5", "I_x5_R2.5cm"]:
        r = res.get((gname, vname))
        if r is None:
            continue
        t, a = r["time"], r["angle"]
        m = (t >= 4.5) & (t <= 7.5)
        ax.plot(t[m], a[m], lw=1.5,
                label="%s (t10-90=%.2fs, T=%.0fN)"
                % (vname, r["t90"] - r["t10"], r["T_flx_max"]))
    tt = np.linspace(5.2, 5.5, 100)
    tau = (tt - 5.2) / 0.3
    mj = 50 * (10 * tau ** 3 - 15 * tau ** 4 + 6 * tau ** 5)
    ax.plot(tt, mj, "k--", lw=1.2, label="AnimatLab (0->50deg en 0.3s)")
    ax.axvline(5.0, color="gray", ls=":", lw=0.8)
    ax.set_title("graine %s" % gname)
    ax.set_xlabel("t (s)")
    ax.set_ylabel("angle (deg)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
fig.suptitle("Variantes mecaniques - angle(t) post-GO (backend JIT)")
fig.tight_layout()
out = os.path.join(_HERE, "variantes_mecanique.png")
fig.savefig(out, dpi=120)
print(out)
