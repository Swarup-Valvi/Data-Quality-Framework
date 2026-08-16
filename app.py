"""Streamlit UI for the data quality framework.

Upload a CSV -> rules are auto-inferred -> validation runs -> results shown ->
download the original CSV, or a zip with the CSV + a changelog report.

This is a thin UI layer over the existing pipeline (infer_rules.py,
validator.py) - no new business logic lives here on purpose.
"""
import io
import zipfile
from datetime import datetime

import pandas as pd
import streamlit as st
import yaml

from infer_rules import infer_rules
from validator import run_validation

st.set_page_config(page_title="Data Quality Validator", layout="wide")
st.title("Data quality validator")
st.caption("Upload a CSV. Rules are inferred automatically from the columns, then validated.")

uploaded = st.file_uploader("Upload CSV", type=["csv"])

if uploaded is not None:
    df = pd.read_csv(uploaded)

    st.subheader("Preview")
    st.dataframe(df.head(20), width="stretch")

    rules = infer_rules(df)
    outcome = run_validation(df, rules)

    st.subheader("Validation results")
    gate_passed = outcome["gate_passed"]
    if gate_passed:
        st.success("Gate PASSED - no blocking issues found")
    else:
        st.error("Gate FAILED - one or more critical checks failed")

    results_df = pd.DataFrame(outcome["results"])
    results_df["status"] = results_df.apply(
        lambda r: "PASS" if r["passed"] else r["severity"].upper(), axis=1
    )
    display_df = results_df[["status", "name", "column", "message"]].rename(
        columns={"name": "check", "message": "detail"}
    )

    status_colors = {"PASS": "#1d9e75", "WARN": "#ba7517", "FAIL": "#e24b4a"}

    def render_results_table(df):
        rows_html = []
        for _, row in df.iterrows():
            color = status_colors.get(row["status"], "inherit")
            rows_html.append(
                f"<tr>"
                f"<td style='color:{color};font-weight:600'>{row['status']}</td>"
                f"<td>{row['check']}</td>"
                f"<td>{row['column']}</td>"
                f"<td>{row['detail']}</td>"
                f"</tr>"
            )
        return (
            "<table style='width:100%;border-collapse:collapse'>"
            "<thead><tr>"
            "<th style='text-align:left'>status</th>"
            "<th style='text-align:left'>check</th>"
            "<th style='text-align:left'>column</th>"
            "<th style='text-align:left'>detail</th>"
            "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table>"
        )

    st.markdown(render_results_table(display_df), unsafe_allow_html=True)

    n_fail = (results_df["status"] == "FAIL").sum()
    n_warn = (results_df["status"] == "WARN").sum()
    n_pass = (results_df["status"] == "PASS").sum()
    c1, c2, c3 = st.columns(3)
    c1.metric("Passed", n_pass)
    c2.metric("Warnings", n_warn)
    c3.metric("Failures", n_fail)

    # --- build changelog report text ---
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "DATA QUALITY CHANGELOG",
        f"generated: {timestamp}",
        f"source file: {uploaded.name}",
        f"rows: {len(df)}  columns: {len(df.columns)}",
        f"gate: {'PASSED' if gate_passed else 'FAILED'}",
        "",
        "checks:",
    ]
    for r in outcome["results"]:
        status = "PASS" if r["passed"] else r["severity"].upper()
        lines.append(f"  [{status}] {r['name']} (col={r['column']}): {r['message']}")
    lines.append("")
    lines.append("inferred rules used:")
    lines.append(yaml.dump(rules, sort_keys=False))
    changelog_text = "\n".join(lines)

    st.subheader("Download")
    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            "Download dataset only",
            data=uploaded.getvalue(),
            file_name=uploaded.name,
            mime="text/csv",
        )

    with col2:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w") as zf:
            zf.writestr(uploaded.name, uploaded.getvalue())
            zf.writestr("changelog.txt", changelog_text)
        st.download_button(
            "Download dataset + changelog (zip)",
            data=zip_buffer.getvalue(),
            file_name=f"{uploaded.name.rsplit('.', 1)[0]}_with_changelog.zip",
            mime="application/zip",
        )

else:
    st.info("Upload a CSV to get started.")
