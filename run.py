"""Entry point: load data, validate against rules.yaml, print a report, set exit code.

Usage:
    python run.py sample_data.csv
    python run.py sample_data.csv --rules rules.yaml

Exit code 0 = all FAIL-severity checks passed (WARNs may still exist).
Exit code 1 = at least one FAIL-severity check failed - blocks downstream steps.
"""
import argparse
import sys
import pandas as pd
import yaml

from validator import run_validation


def print_report(outcome):
    print("\n=== data quality report ===\n")
    for r in outcome["results"]:
        status = "PASS" if r["passed"] else r["severity"].upper()
        print(f"[{status:5}] {r['name']:12} col={r['column']:20} {r['message']}")

    print()
    if outcome["gate_passed"]:
        print("gate: PASSED - pipeline may proceed\n")
    else:
        print("gate: FAILED - blocking downstream pipeline\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data_path")
    parser.add_argument("--rules", default="rules.yaml")
    args = parser.parse_args()

    df = pd.read_csv(args.data_path)
    with open(args.rules) as f:
        rules = yaml.safe_load(f)

    outcome = run_validation(df, rules)
    print_report(outcome)

    sys.exit(0 if outcome["gate_passed"] else 1)


if __name__ == "__main__":
    main()
