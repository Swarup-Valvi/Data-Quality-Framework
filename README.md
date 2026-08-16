# Data quality validator

A tool that profiles a CSV, infers a set of data quality rules automatically, validates
the data against them, and gates a pipeline based on the results — with both a CLI and
a web UI on top of the same core logic.

## Problem

Raw datasets used downstream (analytics, ML, reporting) often contain silent quality
issues — missing values, duplicate records, schema drift, malformed fields, outliers —
that go undetected until they break something further down the line. This tool acts as
a **quality gate**: it checks a dataset against a rule set and blocks the pipeline
(non-zero exit code) if a critical check fails, the same pattern used in production data
engineering systems (e.g. dbt tests, Great Expectations checkpoints).

## Live demo

_(add your Streamlit Community Cloud link here once deployed)_

## Architecture

```
app.py            Streamlit UI — thin layer over the core pipeline
run.py             CLI entry point — same core pipeline, no UI
infer_rules.py     Profiles a dataset's columns and generates rules.yaml automatically
validator.py       Runs the checks defined in a rules config, aggregates results, gates
checks.py          Individual check functions (nulls, duplicates, schema, outliers, format)
rules.yaml          Example hand-written rule config
```

Both `app.py` and `run.py` call the exact same `infer_rules()` and `run_validation()`
functions — the UI is not a separate implementation, it's a front end on the same
pipeline. This keeps the core logic testable and reusable independent of how it's
invoked (browser, terminal, or later, an orchestrator task).

### Workflow

1. **Load** — read the CSV into a DataFrame
2. **Infer rules** — `infer_rules.py` profiles each column (dtype, name, uniqueness) and
   proposes checks: a duplicate check on anything that looks like an ID column, null
   checks on every column, outlier checks on numeric columns, and format checks on
   email-like string columns
3. **Validate** — `validator.py` runs every check, returns a structured result per check
   (`passed`, `severity`, `message`)
4. **Gate** — if any `fail`-severity check did not pass, the gate fails: CLI exits 1,
   UI shows a red "gate failed" banner
5. **Report** — results render as a table (CLI: printed, UI: color-coded dataframe with
   pass/warn/fail counts); a changelog documenting every check result and the exact
   rules used is available as a download

## Design decisions

- **Rules are inferred, not hand-written per dataset.** Manually writing a `rules.yaml`
  for every new dataset doesn't scale. Inference uses simple heuristics (column name
  hints, dtype, uniqueness ratio) — it's a starting point, not a claim of correctness,
  and the generated YAML is always inspectable/editable.
- **Severity levels (`warn` / `fail`) instead of binary pass/fail.** Mirrors real
  pipelines — you don't want to halt on a handful of missing optional fields, but you do
  want to halt on a broken primary key or missing column.
- **Plain functions over class hierarchies for checks.** Every check has the same
  input/output contract and no shared state, so a registry of functions (`checks.py`)
  is simpler than a class hierarchy would be, per YAGNI.
- **Validation and cleaning are kept separate.** This tool reports and gates; it does
  not silently modify the data. Auto-remediation (dropping dupes, imputing nulls) is a
  different responsibility with different risk — it would need to be explicit and
  opt-in, not bundled into "validation."
- **CLI and UI share one core.** Business logic changes happen once, in `validator.py` /
  `infer_rules.py` / `checks.py`; both entry points automatically pick up the change.

## Usage

### CLI

```bash
pip install -r requirements.txt

# generate rules for a new dataset
python infer_rules.py your_dataset.csv --out rules.yaml

# validate and gate
python run.py your_dataset.csv --rules rules.yaml
```

Exit code `0` = gate passed (warnings may still be present). Exit code `1` = gate failed,
blocking downstream steps — suitable for use in a CI job or orchestrator task.

### Web UI

```bash
streamlit run app.py
```

Upload a CSV, review the color-coded results, and download either the original file or
a zip containing the file plus a `changelog.txt` with every check result and the exact
rules that were applied.

## Adding a new check

Add a function to `checks.py` following the existing signature
(`check(df, column, params) -> dict`), register it in `CHECK_REGISTRY`, then reference
it by name in a rules YAML file. No changes needed to `validator.py`, `run.py`, or
`app.py`.

## Limitations

- Outlier detection is IQR-based only; no z-score or model-based detection yet.
- Format checks currently ship with an email pattern; other formats (phone numbers,
  postal codes) need a custom regex passed in the rules config.
- Rule inference is heuristic-based (column names + dtype), not statistical — it won't
  catch every column's intent correctly on unusual datasets and should be reviewed
  before relying on the `fail`-severity checks it generates.
