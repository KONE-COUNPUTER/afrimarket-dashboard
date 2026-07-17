"""Génère les visuels clés (PNG) utilisés dans le résumé exécutif."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import pandas as pd

from data_pipeline import build_dataset
from analysis import run_all

sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams["figure.dpi"] = 150


def style_axes(ax, title, xlabel="", ylabel="", rotation=0):
    ax.set_title(title, pad=10, fontsize=11, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.25)
    ax.grid(axis="x", visible=False)
    ax.set_facecolor("#f8fafc")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#cbd5e1")
    ax.tick_params(axis="both", labelsize=8)
    if rotation:
        plt.setp(ax.get_xticklabels(), rotation=rotation, ha="right")
    return ax


def build_figures(df: pd.DataFrame, output_dir: str = "figures") -> None:
    """Construit les fichiers PNG de visualisation à partir du dataset préparé."""
    os.makedirs(output_dir, exist_ok=True)
    res = run_all(df)

    # 1. CA & profit par catégorie
    data = res["categorie"]["par_categorie"].reset_index()
    fig, ax = plt.subplots(figsize=(7, 3.8))
    fig.patch.set_facecolor("white")
    x = range(len(data))
    width = 0.35
    ax.bar([i - width / 2 for i in x], data["ca_total"], width, label="CA net", color="#2563eb")
    ax.bar([i + width / 2 for i in x], data["profit_total"], width, label="Profit net estimé", color="#10b981")
    ax.set_xticks(list(x))
    ax.set_xticklabels(data["categorie"])
    ax.set_ylabel("Montant")
    style_axes(ax, "CA net et profit net estimé par catégorie", ylabel="Montant")
    ax.legend(frameon=False, fontsize=8)
    plt.tight_layout()
    fig.savefig(os.path.join(output_dir, "fig_categorie.png"))
    plt.close(fig)

    # 2. Taux d'annulation par ville
    data = res["geographique"]["par_ville"].reset_index()
    fig, ax = plt.subplots(figsize=(7, 3.8))
    fig.patch.set_facecolor("white")
    colors = ["#ef4444" if v == "Douala" else "#3b82f6" for v in data["ville"]]
    sns.barplot(data=data, x="ville", y="taux_annulation", palette=colors, ax=ax)
    style_axes(ax, "Taux d'annulation par ville", ylabel="Taux d'annulation")
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1))
    plt.tight_layout()
    fig.savefig(os.path.join(output_dir, "fig_geo_annulation.png"))
    plt.close(fig)

    # 3. ROI par canal marketing
    data = res["marketing"]["par_canal"].reset_index().sort_values("roi", ascending=False)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    fig.patch.set_facecolor("white")
    sns.barplot(data=data, x="canal_marketing", y="roi", palette="viridis", ax=ax)
    style_axes(ax, "ROI par canal marketing", ylabel="ROI (Revenus - Coût) / Coût")
    for i, v in enumerate(data["roi"]):
        ax.text(i, v + 0.02 * max(abs(data["roi"].max()), 1), f"{v:.1f}", ha="center", fontweight="bold", fontsize=8)
    plt.tight_layout()
    fig.savefig(os.path.join(output_dir, "fig_marketing_roi.png"))
    plt.close(fig)

    # 4. Pareto clients
    par_client_sorted = res["clients"]["par_client"].sort_values("valeur_vie_client", ascending=False).reset_index()
    par_client_sorted["ca_cumule_pct"] = (
        par_client_sorted["valeur_vie_client"].cumsum() / par_client_sorted["valeur_vie_client"].sum() * 100
    )
    par_client_sorted["client_rank_pct"] = (par_client_sorted.index + 1) / len(par_client_sorted) * 100

    fig, ax = plt.subplots(figsize=(7, 3.8))
    fig.patch.set_facecolor("white")
    ax.plot(par_client_sorted["client_rank_pct"], par_client_sorted["ca_cumule_pct"], color="#2563eb", linewidth=2)
    ax.axhline(80, color="#ef4444", linestyle="--", linewidth=1)
    part_80 = res["clients"]["part_clients_pour_80pct_ca"] * 100
    ax.axvline(part_80, color="#ef4444", linestyle="--", linewidth=1)
    style_axes(ax, "Analyse Pareto (80/20) de la valeur client", xlabel="% des clients (triés par valeur décroissante)", ylabel="% du CA net cumulé")
    plt.tight_layout()
    fig.savefig(os.path.join(output_dir, "fig_pareto_clients.png"))
    plt.close(fig)

    print(f"Figures générées dans {output_dir}")


if __name__ == "__main__":
    df = build_dataset()
    build_figures(df)
