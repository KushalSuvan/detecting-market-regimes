"""Redraws the notebook figures in the deck's style (needs nbrun/*.pkl)."""
import pickle
import numpy as np, pandas as pd, matplotlib, matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.pyplot as plt
D = "/home/kronos/ssir/presentation/build"
BG, INK, DIM, LINE, TEAL, AMBER, RED = "#0A0C12", "#E9ECF2", "#8A90A2", "#232836", "#4FC3C7", "#F0A04B", "#E5534B"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "axes.edgecolor": LINE,
    "axes.labelcolor": DIM, "xtick.color": DIM, "ytick.color": DIM, "text.color": INK, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": LINE, "grid.linewidth": 0.6,
    "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False})

# 01: SPY and filtered P(turbulent)
d = pickle.load(open(f"{D}/nbrun/01.pkl", "rb"))
fig, ax = plt.subplots(2, 1, figsize=(9.2, 3.9), sharex=True, gridspec_kw={"height_ratios": [1, 1.1], "hspace": 0.12})
ax[0].plot(d["spy"].index, d["spy"], color=INK, lw=0.9); ax[0].set_yscale("log"); ax[0].set_yticks([]); ax[0].yaxis.set_minor_locator(matplotlib.ticker.NullLocator()); ax[0].grid(False)
ax[0].text(0.0, 1.0, "SPY", transform=ax[0].transAxes, color=DIM, va="top", fontsize=10)
ax[1].fill_between(d["p"].index, d["p"], color=AMBER, alpha=0.85, lw=0); ax[1].set_ylim(0, 1.05); ax[1].set_yticks([0, 0.5, 1])
ax[1].text(0.0, 1.02, "filtered P(turbulent)", transform=ax[1].transAxes, color=AMBER, va="bottom", fontsize=10)
for a in ax:
    a.axvline(pd.Timestamp(d["train_end"]), color=DIM, ls=(0, (2, 3)), lw=0.9)
ax[0].text(pd.Timestamp(d["train_end"]), ax[0].get_ylim()[1], "  test period →", color=DIM, va="top", fontsize=9)
ax[0].spines["bottom"].set_visible(False); ax[0].spines["left"].set_visible(False)
fig.savefig(f"{D}/img/hmm_dark.png", dpi=300, bbox_inches="tight", pad_inches=0.05)

# barcode: P(turbulent) per month, for the deck's signature strip
import json
m = d["p"].resample("MS").mean().dropna()
json.dump({"v": [round(float(x), 3) for x in m.values], "start": str(m.index[0].date()), "end": str(m.index[-1].date())}, open(f"{D}/barcode.json", "w"))

# 02: barycenters
d = pickle.load(open(f"{D}/nbrun/02.pkl", "rb"))
W = d["W"]; Wz = (W - W.mean(1, keepdims=True)) / W.std(1, keepdims=True)
fig, ax = plt.subplots(1, 2, figsize=(9.2, 3.2), gridspec_kw={"wspace": 0.18})
for a, X, lab, title, scale in [(ax[0], W, d["raw"], "sorted returns, %", 100), (ax[1], Wz, d["shape"], "shape only (scale removed)", 1)]:
    cents = [X[np.asarray(lab) == j].mean(0) * scale for j in range(d["K"])]
    if scale != 1:   # raw: order by spread
        order, names = np.argsort([c[-1] - c[0] for c in cents]), ["calm", "normal", "wild"]
    else:            # shape: order by asymmetry (worst day + best day)
        order, names = np.argsort([c[0] + c[-1] for c in cents]), ["left-skewed", "symmetric", "right-skewed"]
    cols = [TEAL, DIM, AMBER] if scale != 1 else [AMBER, DIM, TEAL]
    for c, col, name in zip(order, cols, names):
        a.plot(cents[c], color=col, lw=2, label=name)
    a.set_xlabel("quantile rank (worst day → best day)"); a.text(0, 1.02, title, transform=a.transAxes, color=DIM, va="bottom")
    a.legend(loc="upper left", labelcolor="linecolor")
fig.savefig(f"{D}/img/wk_dark.png", dpi=300, bbox_inches="tight", pad_inches=0.05)

# 03: analog forecast vs HAR+VIX
p = pickle.load(open(f"{D}/nbrun/03.pkl", "rb"))["p"]
fig, ax = plt.subplots(figsize=(9.2, 3.4))
ax.plot(p.index, p["y"], color=INK, lw=0.9, label="realized next-21-day log vol")
ax.plot(p.index, p["har_vix"], color=TEAL, lw=1.1, label="HAR + VIX")
ax.plot(p.index, p["+knn_all_keys"], color=AMBER, lw=1.1, label="+ analogs")
ax.legend(loc="upper right", labelcolor="linecolor", ncol=3)
fig.savefig(f"{D}/img/mem_dark.png", dpi=300, bbox_inches="tight", pad_inches=0.05)
for n in ("hmm", "wk", "mem"):
    from PIL import Image; print(n, Image.open(f"{D}/img/{n}_dark.png").size)
