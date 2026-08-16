"""Runs the checks defined in rules.yaml against a DataFrame and aggregates results."""
from checks import CHECK_REGISTRY


def run_validation(df, rules):
    results = []

    for rule in rules["checks"]:
        rule = dict(rule)  # copy so we don't mutate the loaded config
        check_name = rule.pop("check")
        check_fn = CHECK_REGISTRY[check_name]

        # schema check needs the full expected_columns list, not a single column
        if check_name == "schema":
            rule["expected_columns"] = rules["expected_columns"]
            column = "*"
        else:
            column = rule.pop("column")

        result = check_fn(df, column, rule)
        results.append(result)

    any_fail = any(not r["passed"] and r["severity"] == "fail" for r in results)

    return {
        "results": results,
        "gate_passed": not any_fail,
    }
