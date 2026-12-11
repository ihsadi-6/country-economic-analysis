"""Step 4 - Machine learning experiments.

Research question: how well does a country's SIZE predict its WEALTH,
compared with geography and development indicators?

Experiment A (regression): predict log10(GDP per capita).
Experiment B (classification): predict World Bank income group (4 classes).

Each experiment is an ABLATION over feature sets (size only, geography only,
size + geography, development only, all) x several models, evaluated with
repeated k-fold cross-validation against a dummy baseline. Then:
  * paired significance test: does "all" beat "size only" on the same folds?
  * permutation importance on a held-out test set.
"""
import json
import sqlite3

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (HistGradientBoostingRegressor, RandomForestClassifier,
                              RandomForestRegressor)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import (KFold, RepeatedKFold, RepeatedStratifiedKFold,
                                     StratifiedKFold, cross_val_predict, cross_validate,
                                     train_test_split)
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import plot_style as ps
from config import DB_PATH, FIG_DIR, RESULTS_DIR

plt = ps.plt
SEED = 42

SIZE = ["log_population", "log_land_area", "log_density"]
GEO_NUM = ["abs_latitude"]
GEO_CAT = ["region_name"]
DEV = ["life_expectancy", "urban_pct", "fertility_rate", "electricity_pct", "internet_pct",
       "agriculture_pct"]
FEATURE_SETS = {
    "size only":        (SIZE, []),
    "geography only":   (GEO_NUM, GEO_CAT),
    "size + geography": (SIZE + GEO_NUM, GEO_CAT),
    "development only": (DEV, []),
    "all features":     (SIZE + GEO_NUM + DEV, GEO_CAT),
}


def load():
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM v_features", con)
    # sizes span 5+ orders of magnitude -> use logs
    df["log_population"] = np.log10(df["population"])
    df["log_land_area"] = np.log10(df["land_area_km2"])
    df["log_density"] = np.log10(df["pop_density"])
    df["log_gdp_pc"] = np.log10(df["gdp_per_capita"])
    return df


def preprocessor(num, cat):
    parts = [("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), num)]
    if cat:
        parts.append(("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat))
    return ColumnTransformer(parts)


def regressors():
    return {
        "Ridge regression": Ridge(alpha=1.0),
        "Random forest": RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                                               random_state=SEED, n_jobs=-1),
        "Gradient boosting": HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05,
                                                           max_iter=300, random_state=SEED),
    }


def classifiers():
    return {
        "Logistic regression": LogisticRegression(max_iter=2000),
        "Random forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=2,
                                                random_state=SEED, n_jobs=-1),
    }


def regression_experiment(df):
    d = df.dropna(subset=["log_gdp_pc", "log_population", "log_land_area"]).reset_index(drop=True)
    y = d["log_gdp_pc"]
    cv = RepeatedKFold(n_splits=5, n_repeats=3, random_state=SEED)
    rows, fold_scores = [], {}
    base = cross_validate(DummyRegressor(), d[SIZE], y, cv=cv,
                          scoring=["r2", "neg_mean_absolute_error"])
    rows.append({"feature_set": "(baseline: predict mean)", "model": "Dummy",
                 "r2_mean": base["test_r2"].mean(), "r2_std": base["test_r2"].std(),
                 "mae_log10": -base["test_neg_mean_absolute_error"].mean()})
    for fs, (num, cat) in FEATURE_SETS.items():
        for mname, model in regressors().items():
            pipe = Pipeline([("prep", preprocessor(num, cat)), ("model", model)])
            res = cross_validate(pipe, d[num + cat], y, cv=cv,
                                 scoring=["r2", "neg_mean_absolute_error"])
            fold_scores[(fs, mname)] = res["test_r2"]
            mae = -res["test_neg_mean_absolute_error"].mean()
            rows.append({"feature_set": fs, "model": mname, "r2_mean": res["test_r2"].mean(),
                         "r2_std": res["test_r2"].std(), "mae_log10": mae})
            print(f"  {fs:18s} {mname:18s} R2={res['test_r2'].mean():.3f}")
    out = pd.DataFrame(rows)
    # MAE in log10 units -> "typical prediction is off by a factor of X"
    out["typical_error_factor"] = 10 ** out["mae_log10"]
    out = out.round(3)
    out.to_csv(RESULTS_DIR / "regression_cv.csv", index=False)
    return d, out, fold_scores


def classification_experiment(df):
    d = df.dropna(subset=["income_rank", "log_population", "log_land_area"]).reset_index(drop=True)
    y = d["income_rank"].astype(int)
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=SEED)
    scoring = ["accuracy", "balanced_accuracy", "f1_macro"]
    rows = []
    base = cross_validate(DummyClassifier(strategy="most_frequent"), d[SIZE], y, cv=cv,
                          scoring=scoring)
    rows.append({"feature_set": "(baseline: most frequent class)", "model": "Dummy",
                 **{s: base[f"test_{s}"].mean() for s in scoring}})
    for fs, (num, cat) in FEATURE_SETS.items():
        for mname, model in classifiers().items():
            pipe = Pipeline([("prep", preprocessor(num, cat)), ("model", model)])
            res = cross_validate(pipe, d[num + cat], y, cv=cv, scoring=scoring)
            rows.append({"feature_set": fs, "model": mname,
                         **{s: res[f"test_{s}"].mean() for s in scoring}})
            print(f"  {fs:18s} {mname:20s} bal.acc={res['test_balanced_accuracy'].mean():.3f}")
    out = pd.DataFrame(rows).round(3)
    out.to_csv(RESULTS_DIR / "classification_cv.csv", index=False)
    return out


def significance(fold_scores):
    """Paired comparison on identical folds. Caveat: CV folds overlap, so
    p-values are optimistic; treat them as supporting evidence only."""
    rows = []
    for model in regressors():
        a, b = fold_scores[("all features", model)], fold_scores[("size only", model)]
        t, p_t = stats.ttest_rel(a, b)
        w, p_w = stats.wilcoxon(a, b)
        rows.append({"model": model, "mean_r2_all": a.mean(), "mean_r2_size_only": b.mean(),
                     "mean_difference": (a - b).mean(), "folds_all_better": int((a > b).sum()),
                     "n_folds": len(a), "paired_t_p": p_t, "wilcoxon_p": p_w})
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS_DIR / "significance_all_vs_size.csv", index=False)
    return out


def importance(d):
    num, cat = FEATURE_SETS["all features"]
    X, y = d[num + cat], d["log_gdp_pc"]
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=SEED)
    pipe = Pipeline([("prep", preprocessor(num, cat)),
                     ("model", regressors()["Random forest"])]).fit(Xtr, ytr)
    test_r2 = pipe.score(Xte, yte)
    pi = permutation_importance(pipe, Xte, yte, n_repeats=30, random_state=SEED)
    out = (pd.DataFrame({"feature": X.columns, "importance_mean": pi.importances_mean,
                         "importance_std": pi.importances_std})
           .sort_values("importance_mean", ascending=False).round(4))
    out.to_csv(RESULTS_DIR / "permutation_importance.csv", index=False)
    return out, test_r2


def error_analysis(df, d):
    """Which countries does the model get most wrong? Uses out-of-fold
    predictions so every country is predicted by a model that never saw it."""
    num, cat = FEATURE_SETS["all features"]
    cv = KFold(n_splits=5, shuffle=True, random_state=SEED)
    pipe = Pipeline([("prep", preprocessor(num, cat)), ("model", Ridge(alpha=1.0))])
    pred = cross_val_predict(pipe, d[num + cat], d["log_gdp_pc"], cv=cv)
    e = d[["name", "region_name", "income_id", "gdp_per_capita", "log_gdp_pc"]].copy()
    e["predicted_gdp_per_capita"] = 10 ** pred
    e["residual_log10"] = e["log_gdp_pc"] - pred          # > 0: richer than predicted
    e["actual_over_predicted"] = 10 ** e["residual_log10"]
    e = e.drop(columns="log_gdp_pc").sort_values("residual_log10").round(3)
    e.to_csv(RESULTS_DIR / "error_analysis_countries.csv", index=False)
    by_region = (e.groupby("region_name")["residual_log10"]
                 .agg(n="count", mean_residual="mean", mean_abs_residual=lambda s: s.abs().mean())
                 .round(3).sort_values("mean_abs_residual", ascending=False))
    by_region.to_csv(RESULTS_DIR / "error_by_region.csv")

    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    ax.scatter(e["predicted_gdp_per_capita"], e["gdp_per_capita"], s=22, color=ps.BLUE,
               alpha=0.75, edgecolor="white", linewidth=0.6)
    lo, hi = e[["predicted_gdp_per_capita", "gdp_per_capita"]].min().min(), \
        e[["predicted_gdp_per_capita", "gdp_per_capita"]].max().max()
    ax.plot([lo, hi], [lo, hi], color=ps.TEXT_2, linewidth=1, linestyle="--")
    ax.set_xscale("log"); ax.set_yscale("log")
    for _, r in pd.concat([e.head(3), e.tail(3)]).iterrows():
        ax.annotate(r["name"], (r["predicted_gdp_per_capita"], r["gdp_per_capita"]),
                    xytext=(4, 3), textcoords="offset points", fontsize=7.5, color=ps.TEXT_2)
    ax.set_xlabel("Predicted GDP per capita (US$)"); ax.set_ylabel("Actual GDP per capita (US$)")
    ax.set_title("Actual vs. predicted GDP per capita")
    ps.note(ax, "Ridge regression, all features, out-of-fold predictions. "
                "Above the dashed line = richer than predicted.")
    fig.savefig(FIG_DIR / "fig9_actual_vs_predicted.png"); plt.close(fig)

    # confusion matrix for income-group classification (logistic, all features)
    c = df.dropna(subset=["income_rank", "log_population", "log_land_area"]).reset_index(drop=True)
    pipe = Pipeline([("prep", preprocessor(num, cat)), ("model", LogisticRegression(max_iter=2000))])
    yhat = cross_val_predict(pipe, c[num + cat], c["income_rank"].astype(int),
                             cv=StratifiedKFold(5, shuffle=True, random_state=SEED))
    labels = ["LIC", "LMC", "UMC", "HIC"]
    cm = pd.DataFrame(confusion_matrix(c["income_rank"].astype(int), yhat, labels=[1, 2, 3, 4]),
                      index=[f"actual {l}" for l in labels], columns=[f"pred {l}" for l in labels])
    cm.to_csv(RESULTS_DIR / "confusion_matrix_income_group.csv")
    off_by_more_than_one = int(np.sum(np.abs(c["income_rank"].astype(int) - yhat) > 1))
    return e, by_region, cm, off_by_more_than_one


def plot_ablation(reg):
    r = reg[reg.model != "Dummy"]
    sets, models = list(FEATURE_SETS), list(regressors())
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    w = 0.26
    for k, (m, color) in enumerate(zip(models, ps.SERIES)):
        sub = r[r.model == m].set_index("feature_set").loc[sets]
        x = np.arange(len(sets)) + (k - 1) * w
        ax.bar(x, sub["r2_mean"], width=w - 0.03, color=color, label=m)
        ax.errorbar(x, sub["r2_mean"], yerr=sub["r2_std"], fmt="none", ecolor=ps.TEXT_2,
                    elinewidth=0.8, capsize=2)
    ax.axhline(0, color=ps.TEXT_2, linewidth=0.8)
    ax.set_xticks(range(len(sets)), [s.replace(" ", "\n", 1) for s in sets])
    ax.set_ylabel("Cross-validated R²"); ax.set_ylim(min(-0.2, r.r2_mean.min() - 0.1), 1)
    ax.set_title("How much of GDP per capita each feature set explains")
    ax.legend(loc="upper left", ncols=3, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    ps.note(ax, "Target: log10 GDP per capita. 5-fold CV x 3 repeats; error bars = 1 SD across folds. "
                "R² = 0 means no better than predicting the mean.")
    fig.savefig(FIG_DIR / "fig7_feature_set_ablation.png"); plt.close(fig)


def plot_importance(imp):
    imp = imp.iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    colors = [ps.ORANGE if f in SIZE else ps.BLUE for f in imp.feature]
    ax.barh(imp.feature, imp.importance_mean, xerr=imp.importance_std, color=colors, height=0.6,
            error_kw=dict(ecolor=ps.TEXT_2, elinewidth=0.8))
    ax.set_xlabel("Drop in test R² when the feature is shuffled")
    ax.set_title("Permutation importance (random forest, all features)")
    ax.grid(axis="y", visible=False)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=ps.ORANGE, label="size feature"),
                       Patch(color=ps.BLUE, label="other feature")], loc="lower right")
    fig.savefig(FIG_DIR / "fig8_permutation_importance.png"); plt.close(fig)


def main():
    RESULTS_DIR.mkdir(exist_ok=True); FIG_DIR.mkdir(exist_ok=True)
    df = load()
    print("Experiment A: regression on log10 GDP per capita")
    d, reg, folds = regression_experiment(df)
    print("Experiment B: classification of income group")
    clf = classification_experiment(df)
    sig = significance(folds)
    imp, test_r2 = importance(d)
    plot_ablation(reg); plot_importance(imp)
    print("Error analysis")
    errs, by_region, cm, off2 = error_analysis(df, d)
    print(cm.to_string())

    best = reg[reg.model != "Dummy"].sort_values("r2_mean", ascending=False).iloc[0]
    size_best = reg[reg.feature_set == "size only"].sort_values("r2_mean", ascending=False).iloc[0]
    summary = {
        "n_countries_regression": int(len(d)),
        "best_overall": best.to_dict(),
        "best_size_only": size_best.to_dict(),
        "rf_all_features_holdout_r2": round(test_r2, 3),
        "top_features": imp.head(5)["feature"].tolist(),
        "most_overpredicted": errs.head(5)[["name", "actual_over_predicted"]].to_dict("records"),
        "most_underpredicted": errs.tail(5)[["name", "actual_over_predicted"]].to_dict("records"),
        "region_hardest_to_predict": by_region.index[0],
        "income_group_errors_off_by_2plus_classes": off2,
    }
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))
    print(sig.round(4).to_string())


if __name__ == "__main__":
    main()
