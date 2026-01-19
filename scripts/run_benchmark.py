"""
Helper script to run tau-bench-user/run.py without hand-typing long commands.
It does not call any API itself; it just shells out to run.py with your env vars
OPENAI_BASE_URL / OPENAI_API_KEY already set (e.g., from .env).

Example:
  python scripts/run_benchmark.py --domain retail --start-index 0 --end-index 5 \
    --model gpt-5.2 --user-model gpt-5.2 --max-concurrency 1

Params can be passed via CLI; sensible defaults mirror the user's request.
"""

import argparse
import os
import subprocess
import sys
from typing import List


def build_cmd(args: argparse.Namespace) -> List[str]:
    py = args.python
    run_py = os.path.join(os.path.dirname(__file__), "..", "tau-bench-user", "run.py")
    cmd = [
        py,
        run_py,
        "--agent-strategy",
        args.agent_strategy,
        "--env",
        args.domain,
        "--model",
        args.model,
        "--model-provider",
        args.model_provider,
        "--user-model",
        args.user_model,
        "--user-model-provider",
        args.user_model_provider,
        "--user-strategy",
        args.user_strategy,
        "--max-concurrency",
        str(args.max_concurrency),
        "--start-index",
        str(args.start_index),
        "--end-index",
        str(args.end_index),
    ]
    if args.task_ids:
        cmd.extend(["--task-ids", *[str(t) for t in args.task_ids]])
    return cmd


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline"], default="retail")
    parser.add_argument("--agent-strategy", default="tool-calling")
    parser.add_argument("--user-strategy", default="llm")
    parser.add_argument("--model", default="gpt-5.2")
    parser.add_argument("--model-provider", default="openai")
    parser.add_argument("--user-model", default="gpt-5.2")
    parser.add_argument("--user-model-provider", default="openai")
    parser.add_argument("--max-concurrency", type=int, default=1)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument(
        "--end-index",
        type=int,
        default=-1,
        help="exclusive; -1 means all tasks",
    )
    parser.add_argument(
        "--task-ids",
        type=int,
        nargs="+",
        help="optional explicit task ids (overrides start/end)",
    )
    parser.add_argument(
        "--python",
        default="/Library/Frameworks/Python.framework/Versions/3.13/bin/python3",
        help="python executable to use",
    )
    parser.add_argument("--retries", type=int, default=3, help="retry on nonzero exit")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY is not set in environment.", file=sys.stderr)
        sys.exit(1)
    if not os.getenv("OPENAI_BASE_URL"):
        print("WARNING: OPENAI_BASE_URL not set; default OpenAI endpoint will be used.")

    cmd = build_cmd(args)
    print("Running:", " ".join(cmd))

    attempts = 0
    while attempts < args.retries:
        attempts += 1
        try:
            result = subprocess.run(cmd, check=False)
            if result.returncode == 0:
                sys.exit(0)
            print(f"Attempt {attempts} failed with code {result.returncode}. Retrying...")
        except KeyboardInterrupt:
            sys.exit(1)
    sys.exit(result.returncode if 'result' in locals() else 1)


if __name__ == "__main__":
    main()
