"""
Generate synthetic tasks with:
- DB rebuilt (you point to the new DB files).
- Tools/policy kept identical to the benchmark (retail/airline).
- Task schema compatible with tau-bench tasks.json.
- LLM-driven text diversification for instructions/reason/persona, with slot-locking.

This script does NOT call any API itself; it emits a payload you can feed to an
LLM in a separate step (or inline if you enable it). To avoid network issues,
LLM calls are optional and can be skipped; you can later run them on a machine
with API access.

Workflow:
1) Generate or point to synthetic DB:
   - retail: users.json, products.json, orders.json (same schema as benchmark)
   - airline: users.json, flights.json, reservations.json
2) Run this script to create "skeleton tasks" (structure + slot markers).
3) (Optional) Run LLM post-processing to rewrite text fields while preserving slots.

Usage example (skeleton only, no LLM):
  python scripts/generate_synthetic_tasks_llm.py \
    --domain retail \
    --db-path synthetic/retail \
    --out tasks_synth_retail_llm_skel.json \
    --num-tasks 20 \
    --seed 42

Then optionally run LLM diversification using `--apply-llm` (requires OPENAI_* env):
  python scripts/generate_synthetic_tasks_llm.py \
    --domain retail \
    --db-path synthetic/retail \
    --out tasks_synth_retail_llm.json \
    --num-tasks 20 \
    --seed 42 \
    --apply-llm \
    --model gpt-5.2 \
    --max-prompts 50
"""

from __future__ import annotations
import argparse
import json
import os
import random
from typing import Any, Dict, List, Optional

try:
    from openai import OpenAI  # only used if --apply-llm
except ImportError:
    OpenAI = None


# -------- Helpers --------

def load_retail_db(db_dir: str) -> Dict[str, Any]:
    users = json.load(open(os.path.join(db_dir, "users.json")))
    products = json.load(open(os.path.join(db_dir, "products.json")))
    orders = json.load(open(os.path.join(db_dir, "orders.json")))
    return {"users": users, "products": products, "orders": orders}


def load_airline_db(db_dir: str) -> Dict[str, Any]:
    users = json.load(open(os.path.join(db_dir, "users.json")))
    flights = json.load(open(os.path.join(db_dir, "flights.json")))
    reservations = json.load(open(os.path.join(db_dir, "reservations.json")))
    return {"users": users, "flights": flights, "reservations": reservations}


def random_choice(rng: random.Random, seq):
    return rng.choice(seq)


# -------- Retail skeleton generators (policy-aware action chains) --------

def retail_task_return_delivered(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    users = list(db["users"].items())
    if not users:
        return None
    uid, user = random_choice(rng, users)
    delivered = [
        (oid, o) for oid, o in db["orders"].items() if o.get("user_id") == uid and o.get("status") == "delivered"
    ]
    if not delivered:
        return None
    oid, order = random_choice(rng, delivered)
    if not order.get("items"):
        return None
    items = order["items"]
    k = rng.randint(1, min(2, len(items)))
    chosen = rng.sample(items, k)
    item_ids = [it["item_id"] for it in chosen]
    pm_ids = list(user["payment_methods"].keys())
    if not pm_ids:
        return None
    pm = random_choice(rng, pm_ids)
    first = user["name"]["first_name"]
    last = user["name"]["last_name"]
    zip_code = user["address"]["zip"]
    tpl = {
        "id": task_id,
        "description": {"purpose": "retail synthetic: return delivered items"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "RET_PLACEHOLDER",
                "domain": "retail",
                "reason_for_call": f"RET_REASON_RETURN_{oid}",
                "known_info": f"RET_KNOWN_NAMEZIP_{first}_{last}_{zip_code}",
                "unknown_info": "RET_UNKNOWN_EMAIL",
            },
        },
        "initial_state": None,
        "evaluation_criteria": {
            "actions": [
                {"action_id": f"{task_id}_0", "name": "find_user_id_by_name_zip", "arguments": {"first_name": first, "last_name": last, "zip": zip_code}},
                {"action_id": f"{task_id}_1", "name": "get_order_details", "arguments": {"order_id": oid}},
                {"action_id": f"{task_id}_2", "name": "return_delivered_order_items", "arguments": {"order_id": oid, "item_ids": item_ids, "payment_method_id": pm}},
            ],
            "communicate_info": [],
            "nl_assertions": None,
        },
        "annotations": None,
    }
    return tpl


def retail_task_modify_pending(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    users = list(db["users"].items())
    if not users:
        return None
    uid, user = random_choice(rng, users)
    pending = [
        (oid, o) for oid, o in db["orders"].items() if o.get("user_id") == uid and o.get("status") == "pending"
    ]
    if not pending:
        return None
    oid, order = random_choice(rng, pending)
    if not order.get("items"):
        return None
    item = order["items"][0]
    product_id = item["product_id"]
    variants = [
        v for v in db["products"][product_id]["variants"].values() if v["item_id"] != item["item_id"]
    ]
    if not variants:
        return None
    new_item = random_choice(rng, variants)["item_id"]
    pm_ids = list(user["payment_methods"].keys())
    if not pm_ids:
        return None
    pm = pm_ids[0]
    first = user["name"]["first_name"]
    last = user["name"]["last_name"]
    zip_code = user["address"]["zip"]
    tpl = {
        "id": task_id,
        "description": {"purpose": "retail synthetic: modify pending items"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "RET_PLACEHOLDER",
                "domain": "retail",
                "reason_for_call": f"RET_REASON_MODIFY_{oid}",
                "known_info": f"RET_KNOWN_NAMEZIP_{first}_{last}_{zip_code}",
                "unknown_info": "RET_UNKNOWN_EMAIL",
            },
        },
        "initial_state": None,
        "evaluation_criteria": {
            "actions": [
                {"action_id": f"{task_id}_0", "name": "find_user_id_by_name_zip", "arguments": {"first_name": first, "last_name": last, "zip": zip_code}},
                {"action_id": f"{task_id}_1", "name": "get_order_details", "arguments": {"order_id": oid}},
                {"action_id": f"{task_id}_2", "name": "get_product_details", "arguments": {"product_id": product_id}},
                {"action_id": f"{task_id}_3", "name": "modify_pending_order_items", "arguments": {"order_id": oid, "item_ids": [item["item_id"]], "new_item_ids": [new_item], "payment_method_id": pm}},
            ],
            "communicate_info": [],
            "nl_assertions": None,
        },
        "annotations": None,
    }
    return tpl


RETAIL_TEMPLATES = [retail_task_return_delivered, retail_task_modify_pending]


# -------- Airline skeleton generators --------

def airline_task_baggage_info(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    users = list(db["users"].items())
    if not users:
        return None
    uid, user = random_choice(rng, users)
    reservations = [(rid, r) for rid, r in db["reservations"].items() if r.get("user_id") == uid]
    if not reservations:
        return None
    rid, res = random_choice(rng, reservations)
    cabin = res["cabin"]
    membership = user["membership"]
    allowance = {
        "regular": {"basic economy": 0, "economy": 1, "business": 2},
        "silver": {"basic economy": 1, "economy": 2, "business": 3},
        "gold": {"basic economy": 2, "economy": 3, "business": 4},
    }.get(membership.lower(), {}).get(cabin.lower(), 0)
    tpl = {
        "id": task_id,
        "description": {"purpose": "airline synthetic: baggage info"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "AIR_PLACEHOLDER",
                "domain": "airline",
                "reason_for_call": f"AIR_REASON_BAGGAGE_{rid}",
                "known_info": f"Your user id is {uid}.",
                "unknown_info": None,
            },
        },
        "initial_state": None,
        "evaluation_criteria": {
            "actions": [
                {"action_id": f"{task_id}_0", "name": "get_reservation_details", "arguments": {"reservation_id": rid}},
                {"action_id": f"{task_id}_1", "name": "get_user_details", "arguments": {"user_id": uid}},
            ],
            "communicate_info": [str(allowance)],
            "nl_assertions": None,
        },
        "annotations": None,
    }
    return tpl


def airline_task_cancel_reservation(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    users = list(db["users"].items())
    if not users:
        return None
    uid, user = random_choice(rng, users)
    reservations = [(rid, r) for rid, r in db["reservations"].items() if r.get("user_id") == uid]
    if not reservations:
        return None
    rid, res = random_choice(rng, reservations)
    tpl = {
        "id": task_id,
        "description": {"purpose": "airline synthetic: cancel reservation"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "AIR_PLACEHOLDER",
                "domain": "airline",
                "reason_for_call": f"AIR_REASON_CANCEL_{rid}",
                "known_info": f"Your user id is {uid}.",
                "unknown_info": None,
            },
        },
        "initial_state": None,
        "evaluation_criteria": {
            "actions": [
                {"action_id": f"{task_id}_0", "name": "get_reservation_details", "arguments": {"reservation_id": rid}},
                {"action_id": f"{task_id}_1", "name": "get_user_details", "arguments": {"user_id": uid}},
                {"action_id": f"{task_id}_2", "name": "cancel_reservation", "arguments": {"reservation_id": rid, "reason": "change of plan"}},
            ],
            "communicate_info": [],
            "nl_assertions": None,
        },
        "annotations": None,
    }
    return tpl


AIRLINE_TEMPLATES = [airline_task_baggage_info, airline_task_cancel_reservation]


# -------- LLM rewriting (optional) --------

def apply_llm_text(tasks: List[Dict[str, Any]], model: str, max_prompts: int, seed: int) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    if OpenAI is None:
        raise ImportError("openai package not available; cannot apply LLM.")
    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY not set; LLM rewrite required but no key found.")
    client = OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ.get("OPENAI_BASE_URL"),
    )
    out = []
    prompts_used = 0
    for t in tasks:
        if prompts_used >= max_prompts:
            out.append(t)
            continue
        instr = t["user_scenario"]["instructions"]
        # slot-locking: we keep reason_for_call as is (contains ids), rewrite task_instructions + persona hint
        prompt = (
            "Rewrite the following task_instructions into natural user-facing wording in the same language, "
            "keeping all embedded identifiers intact. Output only the rewritten text.\n"
            f"Original: {instr['task_instructions']}\n"
            "Constraints: Do not alter domain, IDs, names, zip codes, or numbers.\n"
        )
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are a helpful rewriting assistant."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=120,
            )
            new_text = resp.choices[0].message.content.strip()
            if not new_text:
                raise RuntimeError("Empty LLM response")
            instr["task_instructions"] = new_text
            prompts_used += 1
        except Exception as e:
            # fail fast if LLM rewrite is required
            raise RuntimeError(f"LLM rewrite failed: {e}") from e
        out.append(t)
    return out


# -------- Main --------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline"], required=True)
    parser.add_argument("--db-path", required=True, help="Path to synthetic DB dir")
    parser.add_argument("--out", required=True, help="Output tasks.json path")
    parser.add_argument("--num-tasks", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--apply-llm", action="store_true", help="Apply LLM rewrites to task_instructions")
    parser.add_argument("--model", default="gpt-5.2", help="LLM model name")
    parser.add_argument("--max-prompts", type=int, default=50)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    tasks: List[Dict[str, Any]] = []

    if args.domain == "retail":
        db = load_retail_db(args.db_path)
        templates = RETAIL_TEMPLATES
    else:
        db = load_airline_db(args.db_path)
        templates = AIRLINE_TEMPLATES

    attempts = 0
    while len(tasks) < args.num_tasks and attempts < args.num_tasks * 5:
        tpl = rng.choice(templates)
        task_id = f"{args.domain}_synth_{len(tasks)}"
        t = tpl(task_id, db, rng)
        attempts += 1
        if t:
            tasks.append(t)

    if args.apply_llm:
        tasks = apply_llm_text(tasks, model=args.model, max_prompts=args.max_prompts, seed=args.seed)

    with open(args.out, "w") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(tasks)} tasks to {args.out} (LLM applied: {args.apply_llm})")


if __name__ == "__main__":
    main()
