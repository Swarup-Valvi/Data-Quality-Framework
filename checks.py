"""Individual data quality checks.

Every check function has the same shape:
    check(df, column, params) -> dict(name, column, severity, passed, message)

Keeping them as plain functions (not classes) on purpose - there's no
polymorphism or shared state that would justify a class hierarchy here.
"""
import re


def check_nulls(df, column, params):
    threshold = params.get("max_null_pct", 0.05)
    null_pct = df[column].isna().mean()
    passed = null_pct <= threshold
    return {
        "name": "nulls",
        "column": column,
        "severity": params.get("severity", "warn"),
        "passed": passed,
        "message": f"{null_pct:.1%} null (threshold {threshold:.1%})",
    }


def check_duplicates(df, column, params):
    # column here is the key (or comma-separated composite key) to check dupes on
    key_cols = [c.strip() for c in column.split(",")]
    dupe_count = df.duplicated(subset=key_cols).sum()
    passed = dupe_count == 0
    return {
        "name": "duplicates",
        "column": column,
        "severity": params.get("severity", "fail"),
        "passed": passed,
        "message": f"{dupe_count} duplicate rows on key [{column}]",
    }


def check_schema(df, column, params):
    # column here is unused; params carries the expected column list
    expected = set(params.get("expected_columns", []))
    actual = set(df.columns)
    missing = expected - actual
    extra = actual - expected
    passed = not missing
    msg_parts = []
    if missing:
        msg_parts.append(f"missing: {sorted(missing)}")
    if extra:
        msg_parts.append(f"extra: {sorted(extra)}")
    return {
        "name": "schema",
        "column": "*",
        "severity": params.get("severity", "fail"),
        "passed": passed,
        "message": "; ".join(msg_parts) if msg_parts else "schema matches",
    }


def check_outliers(df, column, params):
    method = params.get("method", "iqr")
    series = df[column].dropna()
    if method == "iqr":
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        mult = params.get("iqr_multiplier", 1.5)
        lower, upper = q1 - mult * iqr, q3 + mult * iqr
        outliers = series[(series < lower) | (series > upper)]
    else:
        raise ValueError(f"unsupported outlier method: {method}")
    outlier_pct = len(outliers) / len(series) if len(series) else 0
    threshold = params.get("max_outlier_pct", 0.05)
    passed = outlier_pct <= threshold
    return {
        "name": "outliers",
        "column": column,
        "severity": params.get("severity", "warn"),
        "passed": passed,
        "message": f"{len(outliers)} outliers ({outlier_pct:.1%}) via {method}",
    }


def check_format(df, column, params):
    pattern = params["regex"]
    series = df[column].dropna()
    matches = series.astype(str).str.match(pattern)
    bad_count = (~matches).sum()
    passed = bad_count == 0
    return {
        "name": "format",
        "column": column,
        "severity": params.get("severity", "warn"),
        "passed": passed,
        "message": f"{bad_count} values fail pattern {pattern}",
    }


# registry: rules.yaml references checks by this name
CHECK_REGISTRY = {
    "nulls": check_nulls,
    "duplicates": check_duplicates,
    "schema": check_schema,
    "outliers": check_outliers,
    "format": check_format,
}
