"""
Pipeline script to generate:
1) Synthetic DB (retail or airline) with benchmark-compatible schema.
2) Synthetic tasks based on that DB (tools/policy-aligned).
3) Optional LLM-based text diversification (task_instructions rewrite).

This script can be run end-to-end. It will:
- create output directories if missing,
- generate DB JSONs,
- generate task skeletons,
- optionally apply LLM rewrites (default ON) using env OPENAI_API_KEY / OPENAI_BASE_URL.

Example (retail):
  python scripts/pipeline_generate_all.py \
    --domain retail \
    --out-root synthetic_retail_full \
    --num-users 50 --num-products 30 --num-orders 100 \
    --num-tasks 50 --seed 42

Example (airline):
  python scripts/pipeline_generate_all.py \
    --domain airline \
    --out-root synthetic_airline_full \
    --num-users 50 --num-flights 20 --num-reservations 100 \
    --num-tasks 50 --seed 42
"""

from __future__ import annotations
import argparse
import os
import subprocess
import sys


def run(cmd: list[str]) -> None:
    print("Running:", " ".join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline", "telecom"], required=True)
    parser.add_argument("--out-root", required=True, help="Root dir for DB and tasks outputs")
    parser.add_argument("--num-users", type=int, default=50)
    parser.add_argument("--num-products", type=int, default=30)
    parser.add_argument("--num-orders", type=int, default=100)
    parser.add_argument("--num-flights", type=int, default=20)
    parser.add_argument("--num-reservations", type=int, default=100)
    parser.add_argument("--num-customers", type=int, default=20)
    parser.add_argument("--num-lines", type=int, default=40)
    parser.add_argument("--num-devices", type=int, default=40)
    parser.add_argument("--num-bills", type=int, default=40)
    parser.add_argument("--num-tasks", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--llm-model", default="gpt-5.2")
    parser.add_argument("--no-llm", action="store_true", help="Skip LLM rewrite; output skeleton only")
    args = parser.parse_args()

    db_dir = os.path.join(args.out_root, "db")
    tasks_path = os.path.join(args.out_root, "tasks.json")
    os.makedirs(db_dir, exist_ok=True)

    # 1) Generate DB
    db_cmd = [
        sys.executable,
        os.path.join(os.path.dirname(__file__), "generate_synthetic_db.py"),
        "--domain",
        args.domain,
        "--out-dir",
        db_dir,
        "--num-users",
        str(args.num_users),
        "--seed",
        str(args.seed),
    ]
    if args.domain == "retail":
        db_cmd.extend(["--num-products", str(args.num_products), "--num-orders", str(args.num_orders)])
    elif args.domain == "airline":
        db_cmd.extend(["--num-flights", str(args.num_flights), "--num-reservations", str(args.num_reservations)])
    else:
        db_cmd.extend(
            [
                "--num-customers",
                str(args.num_customers),
                "--num-lines",
                str(args.num_lines),
                "--num-devices",
                str(args.num_devices),
                "--num-bills",
                str(args.num_bills),
            ]
        )
    run(db_cmd)

    # 2) Generate tasks with optional LLM rewrite
    if args.domain == "telecom":
        tasks_cmd = [
            sys.executable,
            os.path.join(os.path.dirname(__file__), "generate_synthetic_tasks_telecom.py"),
            "--db-path",
            db_dir,
            "--out",
            tasks_path,
            "--num-tasks",
            str(args.num_tasks),
            "--seed",
            str(args.seed),
        ]
    else:
        tasks_cmd = [
            sys.executable,
            os.path.join(os.path.dirname(__file__), "generate_synthetic_tasks_llm.py"),
            "--domain",
            args.domain,
            "--db-path",
            db_dir,
            "--out",
            tasks_path,
            "--num-tasks",
            str(args.num_tasks),
            "--seed",
            str(args.seed),
        ]
    if args.no_llm:
        print("ERROR: LLM rewrite is required. Remove --no-llm to proceed.", file=sys.stderr)
        sys.exit(1)
    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY not set; LLM rewrite cannot proceed.", file=sys.stderr)
        sys.exit(1)
    tasks_cmd.extend(["--apply-llm", "--model", args.llm_model, "--max-prompts", str(args.num_tasks)])
    run(tasks_cmd)

    print(f"All done. DB at {db_dir}, tasks at {tasks_path}")


if __name__ == "__main__":
    main()
