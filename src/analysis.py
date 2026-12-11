"""Step 3 - Exploratory data analysis.

* Runs every query in sql/queries.sql and saves results/query_<name>.csv
* Saves the data-completeness report from the v_completeness view
* Computes Spearman rank correlations (with p-values) between size and wealth
* Draws the figures in figures/
"""
import re
import sqlite3

import numpy as np
import pandas as pd
from scipy import stats

import plot_style as ps
from config import DB_PATH, FIG_DIR, RESULTS_DIR, SQL_DIR

plt = ps.plt
SOURCE = "Source: World Bank World Development Indicators, latest value 2015-2024"


def run_named_queries(con):
    text = (SQL_DIR / "queries.sql").read_text()
    blocks = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)[1:]
    for name, sql in zip(blocks[::2], blocks[1::2]):
        df = pd.read_sql_query(sql, con)
        df.to_csv(RESULTS_DIR / f"query_{name}.csv", index=False)
        print(f"query {name}: {len(df)} rows")


def correlations(df):
    """Spearman = rank correlation; robust to skew and outliers."""
    pairs = [("population", "gdp_per_capita"), ("land_area_km2", "gdp_per_capita"),
             ("pop_density", "gdp_per_capita"), ("population", "gdp_total"),
             ("life_expectancy", "gdp_per_capita"), ("internet_pct", "gdp_per_capita"),
             ("urban_pct", "gdp_per_capita"), ("fertility_rate", "gdp_per_capita")]
    rows = []
    for x, y in pairs:
        d = df[[x, y]].dropna()
        rho, p = stats.spearmanr(d[x], d[y])
        rows.append({"x": x, "y": y, "n": len(d), "spearman_rho": round(rho, 3),
                     "p_value": float(f"{p:.3g}")})
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS_DIR / "correlations.csv", index=False)
    return out


def scatter(df, x, y, xlabel, ylabel, title, fname, rho):
    d = df[[x, y, "name"]].dropna()
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    ax.scatter(d[x], d[y], s=22, color=ps.BLUE, alpha=0.75, edgecolor="white", linewidth=0.6)
    ax.set_xscale("log"); ax.set_yscale("log")
    # label a few extremes: the 3 biggest on the x axis and the 3 highest on the y axis
    for _, r in pd.concat([d.nlargest(3, x), d.nlargest(3, y)]).drop_duplicates().iterrows():
        ax.annotate(r["name"], (r[x], r[y]), xytext=(4, 3), textcoords="offset points",
                    fontsize=7.5, color=ps.TEXT_2)
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.text(0.99, 0.03, f"Spearman ρ = {rho:.2f}   n = {len(d)}", transform=ax.transAxes,
            ha="right", fontsize=9, color=ps.TEXT)
    ps.note(ax, SOURCE + "; both axes log scale")
    fig.savefig(FIG_DIR / fname); plt.close(fig)


def main():
    RESULTS_DIR.mkdir(exist_ok=True); FIG_DIR.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    run_named_queries(con)
    comp = pd.read_sql_query("SELECT * FROM v_completeness", con)
    comp.to_csv(RESULTS_DIR / "data_completeness.csv", index=False)
    pd.read_sql_query("SELECT * FROM load_log", con).to_csv(RESULTS_DIR / "load_log.csv", index=False)
    df = pd.read_sql_query("SELECT * FROM v_features", con)
    df.describe().T.round(2).to_csv(RESULTS_DIR / "summary_statistics.csv")

    corr = correlations(df).set_index(["x", "y"])["spearman_rho"]
    print(corr.to_string())

    # Fig 1-3: size vs wealth, and size vs total economy (the contrast)
    scatter(df, "population", "gdp_per_capita", "Population", "GDP per capita (US$)",
            "Population vs. GDP per capita", "fig1_population_vs_gdp_pc.png",
            corr[("population", "gdp_per_capita")])
    scatter(df, "land_area_km2", "gdp_per_capita", "Land area (sq. km)", "GDP per capita (US$)",
            "Land area vs. GDP per capita", "fig2_land_vs_gdp_pc.png",
            corr[("land_area_km2", "gdp_per_capita")])
    scatter(df, "population", "gdp_total", "Population", "Total GDP (US$)",
            "Population vs. total GDP", "fig3_population_vs_gdp_total.png",
            corr[("population", "gdp_total")])

    # Fig 4: GDP per capita distribution by population quintile
    d = df.dropna(subset=["population", "gdp_per_capita"]).copy()
    d["quintile"] = pd.qcut(d["population"], 5, labels=False) + 1
    groups = [np.log10(d.loc[d.quintile == q, "gdp_per_capita"]) for q in range(1, 6)]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    bp = ax.boxplot(groups, widths=0.5, patch_artist=True, medianprops=dict(color=ps.TEXT, linewidth=1.5))
    for b in bp["boxes"]:
        b.set(facecolor=ps.BLUE, alpha=0.35, edgecolor=ps.BLUE)
    ax.set_xticks(range(1, 6), ["Q1\nsmallest", "Q2", "Q3", "Q4", "Q5\nlargest"])
    ax.set_yticks([2, 3, 4, 5], ["$100", "$1k", "$10k", "$100k"])
    ax.set_xlabel("Population quintile"); ax.set_ylabel("GDP per capita (log scale)")
    ax.set_title("GDP per capita by population quintile")
    ps.note(ax, SOURCE + f"; n = {len(d)} countries, ~{len(d)//5} per quintile")
    fig.savefig(FIG_DIR / "fig4_gdp_pc_by_pop_quintile.png"); plt.close(fig)

    # Fig 5: rank-correlation matrix of all numeric features
    cols = ["population", "land_area_km2", "pop_density", "gdp_per_capita", "life_expectancy",
            "urban_pct", "fertility_rate", "electricity_pct", "internet_pct", "agriculture_pct",
            "abs_latitude"]
    m = df[cols].corr(method="spearman")
    m.round(3).to_csv(RESULTS_DIR / "correlation_matrix.csv")
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    im = ax.imshow(m, cmap=ps.DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)), cols)
    ax.grid(False)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{m.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7,
                    color=ps.TEXT)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Spearman ρ")
    ax.set_title("Rank correlations between indicators")
    fig.savefig(FIG_DIR / "fig5_correlation_matrix.png"); plt.close(fig)

    # Fig 6: data completeness per indicator
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.barh(comp["short_name"], comp["coverage_pct"], color=ps.BLUE, height=0.6)
    for y, v in enumerate(comp["coverage_pct"]):
        ax.text(v + 1, y, f"{v:.0f}%", va="center", fontsize=8, color=ps.TEXT_2)
    ax.set_xlim(0, 110); ax.set_xlabel("% of countries with a value in 2015-2024")
    ax.set_title("Data coverage by indicator"); ax.grid(axis="y", visible=False)
    fig.savefig(FIG_DIR / "fig6_data_coverage.png"); plt.close(fig)
    print("Figures saved to", FIG_DIR)


if __name__ == "__main__":
    main()
