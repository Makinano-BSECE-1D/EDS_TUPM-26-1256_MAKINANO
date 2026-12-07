"""Eight-stage data pipeline: load, standardize, filter, clean, analyze, visualize, export.

Nothing here imports Flask. Routes call run_pipeline() and show the returned summary.
"""
import json
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # no display needed on a server
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as cfg


class PipelineError(Exception):
    """A readable problem with the file, columns, filter or data."""


# --------------------------------------------------------------------------- 1 Load
def find_data_file():
    if cfg.DATA_FILE:
        path = Path(cfg.DATA_FILE)
        if not path.is_absolute():
            path = cfg.BASE_DIR / path
        if not path.exists():
            raise PipelineError(f"Data file not found: {path}")
        return path
    csvs = sorted(cfg.DATA_DIR.glob("*.csv"))
    if not csvs:
        raise PipelineError("No CSV file found in the data/ folder. Download the dataset from "
                            "Kaggle and place the .csv file in data/ (see README).")
    return csvs[0]


def load_data(path):
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise PipelineError(f"{path.name} is empty.")
    except pd.errors.ParserError as exc:
        raise PipelineError(f"{path.name} could not be parsed as CSV: {exc}")
    missing = [c for c in cfg.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise PipelineError("Required columns missing from the dataset: " + ", ".join(missing)
                            + ". Check the column names in config.py.")
    if df.empty:
        raise PipelineError("The dataset has a header but no rows.")
    return df


# --------------------------------------------------------------------- 2 Standardize
def standardize(df):
    """Convert numbers and dates. Units are already °C, A and % (per the data card), so
    no unit conversion is applied; conversion failures are counted, not hidden."""
    df = df.copy()
    log = {"unit_conversions": "none needed (temperature °C, current A, load %)"}
    for col in cfg.NUMERIC_COLS:
        before = int(df[col].notna().sum())
        df[col] = pd.to_numeric(df[col], errors="coerce")
        log[f"conversion_failures_{col}"] = before - int(df[col].notna().sum())
    before = int(df[cfg.TIME_COL].notna().sum())
    df[cfg.TIME_COL] = pd.to_datetime(df[cfg.TIME_COL], errors="coerce")
    log[f"conversion_failures_{cfg.TIME_COL}"] = before - int(df[cfg.TIME_COL].notna().sum())
    for col in cfg.TEXT_COLS:
        df[col] = df[col].astype("string").str.strip()
    return df, log


# ------------------------------------------------------------------------- 3 Filter
def apply_filter(df):
    steps = [{"condition": "All rows loaded", "rows": int(len(df))}]
    for col, value in cfg.FILTER.items():
        if col not in df.columns:
            raise PipelineError(f"Filter column '{col}' is not in the dataset.")
        values = list(value) if isinstance(value, (list, tuple)) else [value]
        df = df[df[col].isin(values)]
        steps.append({"condition": f"{col} in {values}", "rows": int(len(df))})
    if cfg.DATE_START:
        df = df[df[cfg.TIME_COL] >= pd.Timestamp(cfg.DATE_START)]
        steps.append({"condition": f"timestamp >= {cfg.DATE_START}", "rows": int(len(df))})
    if cfg.DATE_END:
        df = df[df[cfg.TIME_COL] <= pd.Timestamp(cfg.DATE_END)]
        steps.append({"condition": f"timestamp <= {cfg.DATE_END}", "rows": int(len(df))})
    if df.empty:
        raise PipelineError("The filter kept 0 rows. Relax the conditions in config.py "
                            "(check the spelling of machine_type and shift_type values).")
    return df.copy(), steps


# -------------------------------------------------------------------------- 4 Clean
def clean(df):
    """Rules (all logged): rows missing a key variable are dropped (no imputation, so no
    observations are invented); exact duplicate records are removed; physically impossible
    values are removed. Statistical outliers are only FLAGGED later, never dropped."""
    key = [cfg.TIME_COL, cfg.TEMP_COL, cfg.CURRENT_COL, cfg.LOAD_COL, cfg.GROUP_COL]
    log = {"rows_before_cleaning": int(len(df)),
           "missing_values_per_key_column": {c: int(df[c].isna().sum()) for c in key}}
    df = df.dropna(subset=key)
    log["rows_after_dropping_missing"] = int(len(df))

    dup_cols = [c for c in df.columns if c.lower() not in ("record_id", "id")]
    dup = df.duplicated(subset=dup_cols, keep="first")
    log["duplicates_removed"] = int(dup.sum())
    df = df[~dup]

    invalid = pd.Series(False, index=df.index)
    for col, (lo, hi) in cfg.VALID_RANGES.items():
        if lo is not None:
            invalid |= df[col] < lo
        if hi is not None:
            invalid |= df[col] > hi
    log["invalid_values_removed"] = int(invalid.sum())
    df = df[~invalid].sort_values(cfg.TIME_COL).reset_index(drop=True)
    log["final_rows"] = int(len(df))
    if df.empty:
        raise PipelineError("No rows are left after cleaning.")
    return df, log


# ------------------------------------------------------------------------- 5 Analyze
def _arr(x):
    return np.asarray(x, dtype=float)


def describe(x):
    x = _arr(x)
    if x.size <= cfg.DDOF:
        raise PipelineError("Not enough observations to compute standard deviation.")
    return {"count": int(x.size), "mean": float(np.mean(x)), "median": float(np.median(x)),
            "std": float(np.std(x, ddof=cfg.DDOF)), "variance": float(np.var(x, ddof=cfg.DDOF)),
            "min": float(np.min(x)), "max": float(np.max(x))}


def skewness(x):
    """Fisher-Pearson moment coefficient g1 = m3 / m2^1.5 (population moments)."""
    x = _arr(x)
    m2 = np.mean((x - x.mean()) ** 2)
    if m2 == 0:
        raise PipelineError("Skewness is undefined for a constant variable.")
    return float(np.mean((x - x.mean()) ** 3) / m2 ** 1.5)


def spread(x):
    x = _arr(x)
    q1, q3 = np.percentile(x, [25, 75])
    return {"range": float(x.max() - x.min()), "q1": float(q1), "q3": float(q3),
            "iqr": float(q3 - q1)}


def iqr_outliers(x):
    """IQR rule: flag values below Q1 - 1.5*IQR or above Q3 + 1.5*IQR (flag only)."""
    x = _arr(x)
    s = spread(x)
    lo, hi = s["q1"] - 1.5 * s["iqr"], s["q3"] + 1.5 * s["iqr"]
    n = int(np.sum((x < lo) | (x > hi)))
    return {"lower_fence": float(lo), "upper_fence": float(hi), "flagged": n,
            "percent": float(100 * n / x.size)}


def pearson(x, y):
    x, y = _arr(x), _arr(y)
    if np.std(x) == 0 or np.std(y) == 0:
        raise PipelineError("Pearson r is undefined when one variable is constant.")
    return float(np.corrcoef(x, y)[0, 1])


def strength(r):
    a = abs(r)
    word = "very weak" if a < 0.2 else "weak" if a < 0.4 else "moderate" if a < 0.6 \
        else "strong" if a < 0.8 else "very strong"
    return f"{word} {'positive' if r > 0 else 'negative' if r < 0 else ''}".strip()


def analyze(df):
    res = {"descriptive": {}, "distribution": {}, "outliers": {}, "groups": []}
    for col in cfg.NUMERIC_COLS:
        x = df[col].to_numpy()
        res["descriptive"][col] = describe(x)
        res["distribution"][col] = {"skewness": skewness(x), **spread(x)}
        res["outliers"][col] = iqr_outliers(x)
    r = pearson(df[cfg.CURRENT_COL], df[cfg.TEMP_COL])
    r_load = pearson(df[cfg.LOAD_COL], df[cfg.TEMP_COL])
    res["correlation"] = {"x": cfg.CURRENT_COL, "y": cfg.TEMP_COL, "r": r, "n": int(len(df)),
                          "r_load": r_load}
    for g in cfg.GROUPS:
        sub = df[df[cfg.GROUP_COL] == g]
        if len(sub) <= cfg.DDOF:
            raise PipelineError(f"Group '{g}' has only {len(sub)} row(s) after filtering. "
                                "Relax the filter so each comparison group has enough data.")
        for col in (cfg.TEMP_COL, cfg.CURRENT_COL):
            d = describe(sub[col].to_numpy())
            res["groups"].append({"group": g, "variable": col, "unit": cfg.UNITS[col], **d})
    res["interpretation"] = interpret(res)
    return res


def interpret(res):
    t, c = cfg.TEMP_COL, cfg.CURRENT_COL
    d, sk, o = res["descriptive"][t], res["distribution"][t], res["outliers"][t]
    skew_word = "roughly symmetric" if abs(sk["skewness"]) < 0.5 else (
        "skewed to the right (a tail of high temperatures)" if sk["skewness"] > 0
        else "skewed to the left (a tail of low temperatures)")
    out = {
        "descriptive": (f"Typical operating temperature is {d['median']:.1f} °C (median) with a mean of "
                        f"{d['mean']:.1f} °C. Standard deviation is {d['std']:.2f} °C "
                        f"(sample, ddof={cfg.DDOF}). A mean far from the median would signal skew."),
        "distribution": (f"Temperature is {skew_word} (g1 = {sk['skewness']:.2f}). Range is "
                         f"{sk['range']:.1f} °C and IQR is {sk['iqr']:.1f} °C."),
        "outliers": (f"The IQR rule flags {o['flagged']} temperature readings ({o['percent']:.1f}%). "
                     "A flagged value is unusual, not automatically a fault or sensor failure; "
                     "none were removed."),
    }
    r = res["correlation"]["r"]
    out["correlation"] = (f"Pearson r between motor current and temperature is {r:.2f}, a "
                          f"{strength(r)} linear association (n = {res['correlation']['n']}). "
                          "This shows association only, not causation, and it misses non-linear patterns.")
    g = {(x["group"], x["variable"]): x for x in res["groups"]}
    a, b = cfg.GROUPS
    diff = g[(b, t)]["mean"] - g[(a, t)]["mean"]
    out["groups"] = (f"{b} records (n = {g[(b, t)]['count']}) average {g[(b, t)]['mean']:.1f} °C versus "
                     f"{g[(a, t)]['mean']:.1f} °C for {a} (n = {g[(a, t)]['count']}), a difference of "
                     f"{diff:+.1f} °C. Labels are used as given in the dataset; no overload forecast is claimed.")
    return out


# ---------------------------------------------------------------------- 6 Visualize
COLORS = {"Normal": "#3b82f6", "Overload": "#f97316"}


def make_static_graphs(df):
    cfg.STATIC_OUT.mkdir(parents=True, exist_ok=True)
    t, c = cfg.TEMP_COL, cfg.CURRENT_COL
    sub = df[df[cfg.GROUP_COL].isin(cfg.GROUPS)]
    graphs = []

    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.hist(df[t], bins=30, color="#6366f1", edgecolor="white")
    ax.set(title="Distribution of machine operating temperature", xlabel="Temperature (°C)",
           ylabel="Number of records")
    ax.axvline(df[t].mean(), color="#f97316", ls="--", label=f"Mean {df[t].mean():.1f} °C")
    ax.axvline(df[t].median(), color="#22c55e", ls=":", label=f"Median {df[t].median():.1f} °C")
    ax.legend()
    graphs.append(_save(fig, "01_temperature_histogram.png", "Histogram",
                        "How is operating temperature distributed in the retained subset?"))

    fig, ax = plt.subplots(figsize=(7, 4.2))
    data = [sub.loc[sub[cfg.GROUP_COL] == g, t] for g in cfg.GROUPS]
    bp = ax.boxplot(data, tick_labels=[f"{g} (n={len(d)})" for g, d in zip(cfg.GROUPS, data)],
                    patch_artist=True, medianprops={"color": "black", "linewidth": 2})
    for patch, g in zip(bp["boxes"], cfg.GROUPS):
        patch.set_facecolor(COLORS.get(g, "#999"))
    ax.set(title="Operating temperature by operation state", ylabel="Temperature (°C)",
           xlabel="Operation state")
    graphs.append(_save(fig, "02_temperature_boxplot_by_state.png", "Boxplot",
                        f"Does temperature differ between {cfg.GROUPS[0]} and {cfg.GROUPS[1]} records?"))

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for g in cfg.GROUPS:
        s = sub[sub[cfg.GROUP_COL] == g]
        ax.scatter(s[c], s[t], s=14, alpha=0.6, color=COLORS.get(g, "#999"), label=f"{g} (n={len(s)})")
    r = pearson(df[c], df[t])
    ax.set(title=f"Temperature vs motor current (Pearson r = {r:.2f}, all rows)",
           xlabel="Motor current (A)", ylabel="Temperature (°C)")
    ax.legend()
    graphs.append(_save(fig, "03_temperature_vs_current_scatter.png", "Scatter plot",
                        "How does temperature relate to motor current, and do the states separate?"))
    return graphs


def _save(fig, name, kind, question):
    fig.tight_layout()
    fig.savefig(cfg.STATIC_OUT / name, dpi=150)
    plt.close(fig)
    return {"file": name, "kind": kind, "question": question}


def _controls(ms):
    play = {"frame": {"duration": ms, "redraw": True}, "fromcurrent": True,
            "transition": {"duration": 0}}
    pause = {"frame": {"duration": 0, "redraw": False}, "mode": "immediate",
             "transition": {"duration": 0}}
    return [{"type": "buttons", "direction": "left", "x": 0.0, "y": -0.18,
             "buttons": [{"label": "Play", "method": "animate", "args": [None, play]},
                         {"label": "Pause", "method": "animate", "args": [[None], pause]}]}]


def _slider(names):
    return [{"active": 0, "x": 0.18, "len": 0.8, "y": -0.12,
             "currentvalue": {"prefix": "Records up to week of: "},
             "steps": [{"label": n, "method": "animate",
                        "args": [[n], {"mode": "immediate", "frame": {"duration": 0, "redraw": True},
                                       "transition": {"duration": 0}}]} for n in names]}]


def make_animations(df):
    try:
        import plotly.graph_objects as go
    except ImportError:
        raise PipelineError("Plotly is not installed. Run: pip install -r requirements.txt")
    cfg.ANIM_OUT.mkdir(parents=True, exist_ok=True)
    t, c = cfg.TEMP_COL, cfg.CURRENT_COL
    sub = df[df[cfg.GROUP_COL].isin(cfg.GROUPS)].copy()
    sub["week"] = sub[cfg.TIME_COL].dt.to_period("W").dt.start_time
    weeks = sorted(sub["week"].unique())
    if len(weeks) < 2:
        raise PipelineError("The filtered data covers fewer than 2 weeks, so a time-based "
                            "animation is not possible. Widen the date range in config.py.")
    names = [pd.Timestamp(w).strftime("%Y-%m-%d") for w in weeks]
    pad_t = 0.05 * (df[t].max() - df[t].min())
    pad_c = 0.05 * (df[c].max() - df[c].min())
    anims = []

    # Animation 1: cumulative scatter, one frame per week
    def scatter_traces(upto):
        part = sub[sub["week"] <= upto]
        return [go.Scatter(x=part.loc[part[cfg.GROUP_COL] == g, c].tolist(),
                           y=part.loc[part[cfg.GROUP_COL] == g, t].tolist(), mode="markers",
                           name=g, marker={"color": COLORS.get(g), "size": 6, "opacity": 0.65})
                for g in cfg.GROUPS]

    fig = go.Figure(data=scatter_traces(weeks[0]),
                    frames=[go.Frame(data=scatter_traces(w), name=n) for w, n in zip(weeks, names)])
    fig.update_layout(title="Cumulative temperature vs motor current, by week",
                      xaxis={"title": "Motor current (A)", "range": [df[c].min() - pad_c, df[c].max() + pad_c]},
                      yaxis={"title": "Temperature (°C)", "range": [df[t].min() - pad_t, df[t].max() + pad_t]},
                      updatemenus=_controls(500), sliders=_slider(names),
                      margin={"b": 120}, legend={"title": "Operation state"})
    fig.write_html(cfg.ANIM_OUT / "anim1_cumulative_scatter.html", include_plotlyjs=True,
                   full_html=True, auto_play=False)
    anims.append({"file": "anim1_cumulative_scatter.html",
                  "title": "Cumulative temperature-current scatter",
                  "variable": "Frame variable: week (chronological, from the timestamp column). "
                              "Axes: motor current (A) and temperature (°C); scales are fixed across frames.",
                  "reveal": "Each frame adds the records of one more week, so the cloud grows and you "
                            "can see whether Overload points sit at higher current and temperature."})

    # Animation 2: weekly mean temperature lines revealed week by week
    wk = sub.groupby(["week", cfg.GROUP_COL])[t].mean().unstack()

    def line_traces(k):
        out = []
        for g in cfg.GROUPS:
            s = wk[g].iloc[:k + 1] if g in wk.columns else pd.Series(dtype=float)
            out.append(go.Scatter(x=[pd.Timestamp(i).strftime("%Y-%m-%d") for i in s.index],
                                  y=[None if pd.isna(v) else float(v) for v in s.values],
                                  mode="lines+markers", name=g, connectgaps=True,
                                  line={"color": COLORS.get(g)}))
        return out

    ymin, ymax = float(np.nanmin(wk.values)), float(np.nanmax(wk.values))
    padw = max(0.5, 0.1 * (ymax - ymin))
    fig = go.Figure(data=line_traces(0),
                    frames=[go.Frame(data=line_traces(k), name=n) for k, n in enumerate(names)])
    fig.update_layout(title="Weekly mean temperature by operation state",
                      xaxis={"title": "Week starting", "range": [names[0], names[-1]]},
                      yaxis={"title": "Mean temperature (°C)", "range": [ymin - padw, ymax + padw]},
                      updatemenus=_controls(600), sliders=_slider(names),
                      margin={"b": 120}, legend={"title": "Operation state"})
    fig.write_html(cfg.ANIM_OUT / "anim2_weekly_mean_temperature.html", include_plotlyjs=True,
                   full_html=True, auto_play=False)
    anims.append({"file": "anim2_weekly_mean_temperature.html",
                  "title": "Weekly mean temperature reveal",
                  "variable": "Frame variable: week (chronological). Y axis: weekly mean temperature (°C) "
                              "per operation state; scales are fixed across frames.",
                  "reveal": "Each frame extends the lines by one week. A week with no record for a state "
                            "leaves a gap that is bridged by the line, not filled with a value."})
    return anims


# ------------------------------------------------------------------ 7/8 Present, Export
def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    return obj


def export_tables(df, res):
    cfg.TABLE_OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(cfg.TABLE_OUT / "cleaned_data.csv", index=False)
    rows = []
    for col, d in res["descriptive"].items():
        rows.append({"variable": col, "unit": cfg.UNITS[col], **d,
                     "skewness": res["distribution"][col]["skewness"],
                     "range": res["distribution"][col]["range"], "iqr": res["distribution"][col]["iqr"],
                     "outliers_flagged": res["outliers"][col]["flagged"]})
    pd.DataFrame(rows).to_csv(cfg.TABLE_OUT / "descriptive_statistics.csv", index=False)
    pd.DataFrame(res["groups"]).to_csv(cfg.TABLE_OUT / "group_comparison.csv", index=False)


def run_pipeline():
    """Run all stages on the approved dataset and return a summary dict (also saved as JSON)."""
    path = find_data_file()
    raw = load_data(path)
    n_loaded = int(len(raw))
    df, std_log = standardize(raw)
    df, filter_steps = apply_filter(df)
    df, clean_log = clean(df)
    res = analyze(df)
    graphs = make_static_graphs(df)
    anims = make_animations(df)
    export_tables(df, res)
    preview = df.head(10).astype(str)
    summary = _clean({
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "title": cfg.PROJECT_TITLE, "topic_id": cfg.TOPIC_ID, "dataset": cfg.DATASET_NAME,
        "dataset_url": cfg.DATASET_URL, "license": cfg.DATASET_LICENSE, "note": cfg.DATASET_NOTE,
        "file": path.name, "rows_loaded": n_loaded, "rows_analyzed": int(len(df)),
        "subset": {"filter": {k: v for k, v in cfg.FILTER.items()},
                   "date_start": cfg.DATE_START, "date_end": cfg.DATE_END},
        "time_range": [str(df[cfg.TIME_COL].min()), str(df[cfg.TIME_COL].max())],
        "standardize": std_log, "filter_steps": filter_steps, "cleaning": clean_log,
        "analysis": res, "graphs": graphs, "animations": anims,
        "preview": {"columns": list(preview.columns), "rows": preview.to_dict("records")},
        "units": cfg.UNITS, "ddof": cfg.DDOF,
    })
    with open(cfg.TABLE_OUT / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def load_summary():
    path = cfg.TABLE_OUT / "summary.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None