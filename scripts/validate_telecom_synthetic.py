"""
Offline validator for telecom synthetic data.
Checks ID references and required fields without running an env.
"""

from __future__ import annotations
import argparse
import json
import os
from typing import Any, Dict, List, Set


def load_db(db_dir: str) -> Dict[str, Any]:
    loaders = ["plans", "devices", "lines", "customers", "bills", "device_state"]
    data = {}
    for name in loaders:
        path = os.path.join(db_dir, f"{name}.json")
        with open(path, "r") as f:
            data[name] = json.load(f)
    return data


def collect_ids(db: Dict[str, Any]) -> Dict[str, Set[str]]:
    return {
        "plans": set(db["plans"].keys()),
        "devices": set(db["devices"].keys()),
        "lines": set(db["lines"].keys()),
        "customers": set(db["customers"].keys()),
        "bills": set(db["bills"].keys()),
    }


def _check_arguments(args: Dict[str, Any], ids: Dict[str, Set[str]], errors: List[str], ctx: str) -> None:
    if "customer_id" in args and args["customer_id"] not in ids["customers"]:
        errors.append(f"{ctx}: unknown customer_id {args['customer_id']}")
    if "line_id" in args and args["line_id"] not in ids["lines"]:
        errors.append(f"{ctx}: unknown line_id {args['line_id']}")
    if "bill_id" in args and args["bill_id"] not in ids["bills"]:
        errors.append(f"{ctx}: unknown bill_id {args['bill_id']}")
    if "overdue_bill_id" in args and args["overdue_bill_id"] not in ids["bills"]:
        errors.append(f"{ctx}: unknown overdue_bill_id {args['overdue_bill_id']}")
    if "new_bill_id" in args and args["new_bill_id"] not in ids["bills"]:
        errors.append(f"{ctx}: unknown new_bill_id {args['new_bill_id']}")


def validate_task(task: Dict[str, Any], ids: Dict[str, Set[str]]) -> List[str]:
    errors: List[str] = []
    task_id = task.get("id", "<unknown>")
    if "user_scenario" not in task or "evaluation_criteria" not in task:
        errors.append(f"{task_id}: missing user_scenario/evaluation_criteria")
        return errors

    init_actions = task.get("initial_state", {}).get("initialization_actions", []) or []
    for idx, act in enumerate(init_actions):
        args = act.get("arguments", {})
        _check_arguments(args, ids, errors, f"{task_id}: init_action[{idx}]")

    eval_actions = task["evaluation_criteria"].get("actions", []) or []
    for idx, act in enumerate(eval_actions):
        args = act.get("arguments", {})
        _check_arguments(args, ids, errors, f"{task_id}: eval_action[{idx}]")

    env_assertions = task["evaluation_criteria"].get("env_assertions", []) or []
    for idx, assert_obj in enumerate(env_assertions):
        args = assert_obj.get("arguments", {})
        _check_arguments(args, ids, errors, f"{task_id}: env_assertion[{idx}]")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-dir", required=True, help="Path to telecom synthetic DB dir")
    parser.add_argument("--tasks", required=True, help="tasks.json path")
    args = parser.parse_args()

    db = load_db(args.db_dir)
    ids = collect_ids(db)
    tasks = json.load(open(args.tasks))

    all_errors: List[str] = []
    for t in tasks:
        all_errors.extend(validate_task(t, ids))

    if all_errors:
        print("Validation failed:")
        for err in all_errors:
            print(" -", err)
        print(f"Total issues: {len(all_errors)}")
        raise SystemExit(1)
    print(f"Validation passed for {len(tasks)} tasks.")


if __name__ == "__main__":
    main()
