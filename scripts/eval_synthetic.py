"""
Evaluate synthetic tasks with the same tool/policy stack as tau-bench, using LLMs
for agent + user simulator. This mirrors tau-bench eval logic but loads your
synthetic DB and tasks.json.

Requirements:
- OPENAI_API_KEY (and optional OPENAI_BASE_URL) for LLM calls.
- openai>=1.0, litellm installed.

Usage example (retail):
  python scripts/eval_synthetic.py \
    --domain retail \
    --db-dir synthetic_retail_full/db \
    --tasks tasks_synth_retail.json \
    --model gpt-5.2 --model-provider openai \
    --user-model gpt-5.2 --user-model-provider openai \
    --user-strategy llm \
    --max-concurrency 1 \
    --start-index 0 --end-index 10

Usage example (airline):
  python scripts/eval_synthetic.py \
    --domain airline \
    --db-dir synthetic_airline_full/db \
    --tasks tasks_synth_airline.json \
    --model gpt-5.2 --model-provider openai \
    --user-model gpt-5.2 --user-model-provider openai \
    --user-strategy llm \
    --max-concurrency 1 \
    --start-index 0 --end-index 10
"""

from __future__ import annotations
import argparse
import json
import os
import random
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

import sys
HERE = os.path.dirname(__file__)
ROOT = os.path.abspath(os.path.join(HERE, ".."))
TAU_PATH = os.path.join(ROOT, "tau-bench-user")
if TAU_PATH not in sys.path:
    sys.path.insert(0, TAU_PATH)

from tau_bench.types import Task, Action, SolveResult, EnvRunResult  # type: ignore
from tau_bench.envs.base import Env  # type: ignore
from tau_bench.envs.user import UserStrategy  # type: ignore
from tau_bench.agents.tool_calling_agent import ToolCallingAgent  # type: ignore


# ---------- Data loading ----------
def load_retail_db(db_dir: str) -> Dict[str, Any]:
    with open(os.path.join(db_dir, "users.json")) as f:
        users = json.load(f)
    with open(os.path.join(db_dir, "products.json")) as f:
        products = json.load(f)
    with open(os.path.join(db_dir, "orders.json")) as f:
        orders = json.load(f)
    return {"users": users, "products": products, "orders": orders}


def load_airline_db(db_dir: str) -> Dict[str, Any]:
    with open(os.path.join(db_dir, "users.json")) as f:
        users = json.load(f)
    with open(os.path.join(db_dir, "flights.json")) as f:
        flights = json.load(f)
    with open(os.path.join(db_dir, "reservations.json")) as f:
        reservations = json.load(f)
    return {"users": users, "flights": flights, "reservations": reservations}


# ---------- Task parsing ----------
def parse_tasks_from_json(path: str) -> List[Task]:
    raw = json.load(open(path))
    tasks: List[Task] = []
    for idx, t in enumerate(raw):
        instr = t["user_scenario"]["instructions"]["task_instructions"]
        # Actions come from evaluation_criteria.actions
        actions = [
            Action(name=a["name"], kwargs=a["arguments"])
            for a in t["evaluation_criteria"]["actions"]
        ]
        # Outputs: use communicate_info if present
        outputs = t["evaluation_criteria"].get("communicate_info", []) or []
        # Use known user id if present in known_info, else empty string
        user_id = t["user_scenario"]["instructions"]["known_info"]
        tasks.append(
            Task(
                user_id=str(user_id),
                actions=actions,
                instruction=instr,
                outputs=outputs,
            )
        )
    return tasks


# ---------- Env builders ----------
def build_env(
    domain: str,
    db_dir: str,
    tasks: List[Task],
    user_strategy: str,
    user_model: str,
    user_provider: str,
    task_index: int = 0,
) -> Env:
    if domain == "retail":
        from tau_bench.envs.retail.tools import ALL_TOOLS as tools
        from tau_bench.envs.retail.wiki import WIKI as wiki
        from tau_bench.envs.retail.rules import RULES as rules

        def load_func():
            return load_retail_db(db_dir)

        env = Env(
            data_load_func=load_func,
            tools=tools,
            tasks=tasks,
            wiki=wiki,
            rules=rules,
            user_strategy=user_strategy,
            user_model=user_model,
            user_provider=user_provider,
            task_index=task_index,
        )
        env.terminate_tools = ["transfer_to_human_agents"]
        return env

    elif domain == "airline":
        from tau_bench.envs.airline.tools import ALL_TOOLS as tools
        from tau_bench.envs.airline.wiki import WIKI as wiki
        from tau_bench.envs.airline.rules import RULES as rules

        def load_func():
            return load_airline_db(db_dir)

        env = Env(
            data_load_func=load_func,
            tools=tools,
            tasks=tasks,
            wiki=wiki,
            rules=rules,
            user_strategy=user_strategy,
            user_model=user_model,
            user_provider=user_provider,
            task_index=task_index,
        )
        env.terminate_tools = ["transfer_to_human_agents"]
        return env
    else:
        raise ValueError(f"Unknown domain {domain}")


# ---------- Metrics ----------
def display_metrics(results: List[EnvRunResult]) -> None:
    successes = sum(1 for r in results if abs(r.reward - 1.0) < 1e-6)
    avg_reward = sum(r.reward for r in results) / len(results)
    print(f"Total tasks: {len(results)}")
    print(f"Successes: {successes} ({successes/len(results):.3f})")
    print(f"Average reward: {avg_reward:.3f}")


# ---------- Main ----------
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline"], required=True)
    parser.add_argument("--db-dir", required=True, help="Dir containing synthetic DB JSONs")
    parser.add_argument("--tasks", required=True, help="tasks.json path (synthetic)")
    parser.add_argument("--model", required=True)
    parser.add_argument("--model-provider", default="openai")
    parser.add_argument("--user-model", required=True)
    parser.add_argument("--user-model-provider", default="openai")
    parser.add_argument("--user-strategy", default="llm", choices=[item.value for item in UserStrategy])
    parser.add_argument("--max-concurrency", type=int, default=1)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--end-index", type=int, default=-1)
    parser.add_argument("--task-ids", type=int, nargs="+")
    parser.add_argument("--seed", type=int, default=10)
    parser.add_argument("--out", help="Path to save eval results JSON")
    parser.add_argument("--verbose", action="store_true", help="Print per-task outcome (compact)")
    parser.add_argument("--verbose-full", action="store_true", help="Print per-task outcome with full info (may be large)")
    parser.add_argument("--include-task", action="store_true", help="Attach original task spec in output info")
    args = parser.parse_args()

    random.seed(args.seed)

    tasks_all = parse_tasks_from_json(args.tasks)
    if args.task_ids:
        idxs = args.task_ids
    else:
        end_idx = len(tasks_all) if args.end_index == -1 else min(args.end_index, len(tasks_all))
        idxs = list(range(args.start_index, end_idx))
    tasks_subset = [tasks_all[i] for i in idxs]

    # Build a base env to fetch tools/wiki/rules; tasks provided as subset, task_index set safely to 0
    if not tasks_subset:
        print("No tasks selected; exiting.")
        return
    base_env = build_env(
        domain=args.domain,
        db_dir=args.db_dir,
        tasks=tasks_subset,
        user_strategy=args.user_strategy,
        user_model=args.user_model,
        user_provider=args.user_model_provider,
        task_index=0,
    )

    agent = ToolCallingAgent(
        tools_info=base_env.tools_info,
        wiki=base_env.wiki,
        model=args.model,
        provider=args.model_provider,
        temperature=0.0,
    )

    def _run_one(local_idx: int) -> EnvRunResult:
        # local_idx in [0, len(tasks_subset)-1]; task_id maps back to original idxs list
        isolated_env = build_env(
            domain=args.domain,
            db_dir=args.db_dir,
            tasks=tasks_subset,
            user_strategy=args.user_strategy,
            user_model=args.user_model,
            user_provider=args.user_model_provider,
        )
        try:
            res: SolveResult = agent.solve(env=isolated_env, task_index=local_idx)
            info = res.info if res.info else {}
            if args.include_task:
                info = {**info, "task_spec": tasks_subset[local_idx]}
            return EnvRunResult(
                task_id=idxs[local_idx],
                reward=res.reward,
                info=info,
                traj=res.messages,
                trial=0,
            )
        except Exception as e:
            return EnvRunResult(task_id=idxs[local_idx], reward=0.0, info={"error": str(e)}, traj=[], trial=0)

    with ThreadPoolExecutor(max_workers=args.max_concurrency) as ex:
        results = list(ex.map(_run_one, range(len(tasks_subset))))

    if args.verbose_full:
        for r in results:
            status = "✅" if abs(r.reward - 1.0) < 1e-6 else "❌"
            try:
                info_str = json.dumps(r.info, ensure_ascii=False, default=str)
            except Exception:
                info_str = str(r.info)
            print(f"{status} task_id={r.task_id} reward={r.reward} info={info_str}")
    elif args.verbose:
        for r in results:
            status = "✅" if abs(r.reward - 1.0) < 1e-6 else "❌"
            print(f"{status} task_id={r.task_id} reward={r.reward} info_keys={list(r.info.keys())}")

    display_metrics(results)
    if args.out:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w") as f:
            json.dump([r.model_dump() for r in results], f, indent=2, ensure_ascii=False)
        print(f"Saved results to {args.out}")

if __name__ == "__main__":
    main()
