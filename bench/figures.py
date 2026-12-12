"""Slide figures from results/*.csv only (SVG + PNG; large fonts, at most 6 colors)."""

from __future__ import annotations

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from bench.config import RESULTS  # noqa: E402
from bench.tasks.t2_generator import FIELDS  # noqa: E402

FIG = RESULTS / "figures"
BLUE, ORANGE, GREY, GREEN, RED = "#1f5fa8", "#e07b24", "#9a9a9a", "#2f8f4e", "#c23b3b"
plt.rcParams.update({"font.size": 18, "axes.titlesize": 22, "axes.labelsize": 18,
                     "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})


def _save(fig: plt.Figure, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    for ext in ("svg", "png"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200)
    plt.close(fig)
    print(f"wrote {FIG / name}.svg/.png")


def t1_accuracy() -> None:
    path = RESULTS / "t1_accuracy.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    order = df[df.variant == "canonical"].sort_values("accuracy")["model"].tolist()
    fig, ax = plt.subplots(figsize=(12, 7))
    y = np.arange(len(order))
    for offset, (variant, color) in zip((-0.17, 0.17), (("canonical", BLUE), ("shuffled", ORANGE))):
        sub = df[df.variant == variant].set_index("model").reindex(order)
        ax.errorbar(100 * sub.accuracy, y + offset, xerr=[100 * (sub.accuracy - sub.wilson_lo),
                    100 * (sub.wilson_hi - sub.accuracy)], fmt="o", color=color, ms=10, capsize=5,
                    lw=2.5, label=variant)
    ax.set_yticks(y, order)
    ax.set_xlabel("TurkishMMLU doğruluk (%), Wilson %95")
    ax.legend(frameon=False, loc="lower right")
    _save(fig, "1_t1_accuracy")


def t2_score_vs_cost() -> None:
    path = RESULTS / "t2_models.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    fig, ax = plt.subplots(figsize=(12, 7))
    x = df.cost_per_exact * 1000
    ax.errorbar(x, 100 * df.field_score, yerr=[100 * (df.field_score - df.field_ci_lo),
                100 * (df.field_ci_hi - df.field_score)], fmt="o", color=BLUE, ms=11, capsize=5, lw=2.5)
    for xi, yi, name in zip(x, 100 * df.field_score, df.model):
        ax.annotate(name, (xi, yi), xytext=(10, 6), textcoords="offset points")
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("tam doğru item başına maliyet (USD / 1000 item, log)")
    ax.set_ylabel("alan skoru (%), %95 bootstrap")
    _save(fig, "2_t2_score_vs_cost")


def t2_field_errors() -> None:
    path = RESULTS / "t2_field_errors.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    mat = df[df.tier == "all"].pivot(index="model", columns="field", values="error_rate")[list(FIELDS)]
    fig, ax = plt.subplots(figsize=(13, 7))
    im = ax.imshow(100 * mat.values, cmap="Oranges", vmin=0, vmax=max(5, 100 * mat.values.max()))
    ax.set_xticks(range(len(FIELDS)), FIELDS, rotation=20)
    ax.set_yticks(range(len(mat.index)), mat.index)
    for (i, j), v in np.ndenumerate(100 * mat.values):
        ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=16)
    fig.colorbar(im, ax=ax, label="hata oranı (%)")
    _save(fig, "3_t2_field_errors")


def t2_holm_matrix() -> None:
    path = RESULTS / "t2_family2.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    models = sorted(set(df.model_a) | set(df.model_b))
    idx = {m: i for i, m in enumerate(models)}
    fig, ax = plt.subplots(figsize=(10, 9))
    ax.set_xlim(-0.5, len(models) - 0.5)
    ax.set_ylim(len(models) - 0.5, -0.5)
    for _, r in df.iterrows():
        for a, b, sign in ((r.model_a, r.model_b, 1), (r.model_b, r.model_a, -1)):
            diff = sign * r["diff"]
            color = (GREEN if diff > 0 else RED) if r.significant else GREY
            ax.add_patch(plt.Rectangle((idx[b] - 0.5, idx[a] - 0.5), 1, 1, color=color, alpha=0.85))
            ax.text(idx[b], idx[a], f"{100 * diff:+.1f}", ha="center", va="center", color="white", fontsize=15)
    ax.set_xticks(range(len(models)), models, rotation=30)
    ax.set_yticks(range(len(models)), models)
    n_sig = int(df.significant.sum())
    ax.set_title(f"satır − sütun, alan skoru (puan)\n{n_sig}/{len(df)} çift Holm sonrası anlamlı", fontsize=18)
    _save(fig, "4_t2_holm_matrix")


def main() -> None:
    t1_accuracy()
    t2_score_vs_cost()
    t2_field_errors()
    t2_holm_matrix()
