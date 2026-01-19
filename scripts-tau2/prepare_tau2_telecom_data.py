"""
Prepare a tau2-compatible telecom data directory from synthetic outputs.

Usage:
  python scripts-tau2/prepare_tau2_telecom_data.py \
    --synthetic-root synthetic_telecom_full \
    --out-dir synthetic_telecom_full/tau2_data

Then set TAU2_DATA_DIR to the out-dir when running `tau2 run --domain telecom`.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict


def load_json(path: Path) -> Dict[str, Any]:
    with open(path, "r") as f:
        return json.load(f)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--synthetic-root",
        required=True,
        help="Path containing db/ (plans.json, devices.json, lines.json, customers.json, bills.json) and tasks.json",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Target directory to write tau2 data (will create tau2/domains/telecom/... under it)",
    )
    args = parser.parse_args()

    root = Path(args.synthetic_root)
    db_dir = root / "db"
    tasks_path = root / "tasks.json"
    out_root = Path(args.out_dir)
    telecom_dir = out_root / "tau2" / "domains" / "telecom"
    telecom_dir.mkdir(parents=True, exist_ok=True)

    # Merge DB parts to a single structure (tau2 expects a single db.toml/json)
    plans = load_json(db_dir / "plans.json")
    devices = load_json(db_dir / "devices.json")
    lines = load_json(db_dir / "lines.json")
    customers = load_json(db_dir / "customers.json")
    bills = load_json(db_dir / "bills.json")

    db_payload = {
        "plans": list(plans.values()),
        "devices": list(devices.values()),
        "lines": list(lines.values()),
        "customers": list(customers.values()),
        "bills": list(bills.values()),
    }

    # Write db.json (always) and db.toml (best-effort) to satisfy TELECOM_DB_PATH expectation.
    db_out_json = telecom_dir / "db.json"
    with open(db_out_json, "w") as f:
        json.dump(db_payload, f, indent=2, ensure_ascii=False)

    db_out_toml = telecom_dir / "db.toml"
    try:
        import toml  # type: ignore

        toml_data = json.loads(json.dumps(db_payload))  # ensure enums/keys are plain
        with open(db_out_toml, "w") as f:
            toml.dump(toml_data, f)
    except Exception as e:
        print(f"WARNING: could not write db.toml ({e}); db.json is still available. If tau2 insists on TOML, install 'toml' and rerun.")

    # Tasks: copy as-is
    tasks_out = telecom_dir / "tasks.json"
    with open(tasks_path, "r") as src, open(tasks_out, "w") as dst:
        dst.write(src.read())

    # Policies/user_db: copy from domains/telecom to keep defaults consistent
    project_root = Path(__file__).resolve().parents[1]
    policy_dir = project_root / "domains" / "telecom"
    for name in [
        "user_db.toml",
        "main_policy.md",
        "main_policy_solo.md",
        "tech_support_manual.md",
        "tech_support_manual_solo.md",
        "tech_support_workflow.md",
        "tech_support_workflow_solo.md",
    ]:
        src = policy_dir / name
        if src.exists():
            dst = telecom_dir / name
            dst.write_text(src.read_text())

    # User simulator guidelines: provide stop-after-goodbye hint
    user_sim_dir = telecom_dir / "user_simulator"
    user_sim_dir.mkdir(exist_ok=True)
    guidelines = """# Global User Simulator Guidelines
- Ground replies strictly on tool outputs; do not invent device or billing states.
- Follow agent instructions concisely; report observable changes; do not introduce new intents.
- If uncertain about an action, ask for clarification.
- Once the issue is resolved and the agent says goodbye, reply once with thanks/goodbye and end the conversation (no repeated back-and-forth).
"""
    (user_sim_dir / "simulation_guidelines.md").write_text(guidelines)
    (user_sim_dir / "simulation_guidelines_tools.md").write_text(
        guidelines.replace("Global User Simulator", "Tool-using User Simulator")
    )

    print(f"Wrote tau2 telecom data to {telecom_dir}")
    print("Set TAU2_DATA_DIR to", out_root)
    print("Then run tau2 CLI, e.g.:")
    print(
        "TAU2_DATA_DIR="
        + str(out_root)
        + " tau2 run --domain telecom --agent-llm gpt-4 --user-llm gpt-4 --num-trials 1 --num-tasks 2"
    )


if __name__ == "__main__":
    main()
