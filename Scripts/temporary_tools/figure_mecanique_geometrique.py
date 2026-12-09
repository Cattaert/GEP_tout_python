"""Figure comparative: mecanique geometrique vs cible AnimatLab."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_HERE = os.path.dirname(os.path.abspath(__file__))
res = np.load(os.path.join(_HERE, "geom_mecanique_resultats.npy"),
              allow_pickle=True).item()

fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
for ax, gname in zip(axes, ["20h09", "14h49"]):
    for vname in ["GEOM_Ibase", "GEOM_Ix2", "GEOM_Ix2.5", "GEOM_Ix4"]:
        r = res.get((gname, vname))
        if r is None:
            continue
        t, a = r["time"], r["angle"]
        m = (t >= 4.5) & (t <= 7.5)
        ax.plot(t[m], a[m], lw=1.5,
                label="%s (t10-90=%.2fs, vmax=%.0f deg/s)"
                % (vname, r["t90"] - r["t10"], r["vmax"]))
    tt = np.linspace(5.2, 5.5, 100)
    tau = (tt - 5.2) / 0.3
    mj = 50 * (10 * tau ** 3 - 15 * tau ** 4 + 6 * tau ** 5)
    ax.plot(tt, mj, "k--", lw=1.2, label="AnimatLab (0->50deg en 0.3s)")
    ax.axvline(5.0, color="gray", ls=":", lw=0.8)
    ax.set_title("graine %s (mecanique geometrique)" % gname)
    ax.set_xlabel("t (s)")
    ax.set_ylabel("angle (deg)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
fig.suptitle("Tendon geometrique: bras de levier r(theta) - backend REFERENCE")
fig.tight_layout()
out = os.path.join(_HERE, "mecanique_geometrique.png")
fig.savefig(out, dpi=120)
print(out)
