"""Profiles a CSV and generates a rules.yaml automatically, based on column
dtypes and simple naming/content heuristics.

Usage:
    python infer_rules.py sample_data.csv
    python infer_rules.py sample_data.csv --out rules.yaml

The output is a normal rules.yaml - inspect and hand-edit it afterward,
this just gives you a sane starting point instead of writing it from scratch
for every new dataset.
"""
import argparse
import re
import pandas as pd
import yaml

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

# column-name hints used to decide which checks make sense
ID_HINTS = ("id", "_id", "key", "pk")
EMAIL_HINTS = ("email",)


def looks_like_id(col_name, series):
    name_hint = any(h in col_name.lower() for h in ID_HINTS)
    mostly_unique = series.nunique(dropna=True) >= len(series.dropna()) * 0.95
    return name_hint and mostly_unique


def looks_like_email(col_name, series):
    if any(h in col_name.lower() for h in EMAIL_HINTS):
        return True
    sample = series.dropna().astype(str).head(20)
    if len(sample) == 0:
        return False
    match_rate = sample.str.match(EMAIL_RE).mean()
    return match_rate > 0.5


def infer_rules(df):
    checks = []

    # duplicate check on the first column that looks like an id
    id_cols = [c for c in df.columns if looks_like_id(c, df[c])]
    if id_cols:
        checks.append({
            "check": "duplicates",
            "column": id_cols[0],
            "severity": "fail",
        })

    for col in df.columns:
        series = df[col]
        null_pct = series.isna().mean()

        # nulls: always check, severity scales with how "critical" the column looks
        severity = "fail" if col in id_cols else "warn"
        checks.append({
            "check": "nulls",
            "column": col,
            "max_null_pct": float(round(max(null_pct, 0.05), 2)),
            "severity": severity,
        })

        # id columns are keys, not measurements - outlier detection on them is meaningless
        if pd.api.types.is_numeric_dtype(series) and col not in id_cols:
            checks.append({
                "check": "outliers",
                "column": col,
                "method": "iqr",
                "iqr_multiplier": 1.5,
                "max_outlier_pct": 0.05,
                "severity": "warn",
            })

        if not pd.api.types.is_numeric_dtype(series) and looks_like_email(col, series):
            checks.append({
                "check": "format",
                "column": col,
                "regex": EMAIL_RE,
                "severity": "warn",
            })

    # schema check goes first in the file for readability but doesn't need
    # ordering logic here - just prepend expected_columns separately
    return {
        "expected_columns": list(df.columns),
        "checks": [{"check": "schema", "severity": "fail"}] + checks,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data_path")
    parser.add_argument("--out", default="rules.yaml")
    args = parser.parse_args()

    df = pd.read_csv(args.data_path)
    rules = infer_rules(df)

    with open(args.out, "w") as f:
        yaml.dump(rules, f, sort_keys=False, default_flow_style=False)

    n_checks = len(rules["checks"])
    print(f"inferred {n_checks} checks from {len(df.columns)} columns -> {args.out}")
    print("review and edit thresholds/severities before running run.py")


if __name__ == "__main__":
    main()
