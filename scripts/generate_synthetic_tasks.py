"""
Generate synthetic tasks offline (no API calls). Tools remain identical to the
benchmark; DB contents are read from a provided JSON path (you can point to a
reconstructed DB). The output is a tasks.json list compatible with tau-bench.

Usage example:
  python scripts/generate_synthetic_tasks.py \
    --domain retail \
    --db-path tau-bench-user/tau_bench/envs/retail/data/orders.json \
    --out tasks_synth_retail.json \
    --num-tasks 10 \
    --seed 42

For airline:
  python scripts/generate_synthetic_tasks.py \
    --domain airline \
    --db-path tau-bench-user/tau_bench/envs/airline/data/reservations.json \
    --flights-path tau-bench-user/tau_bench/envs/airline/data/flights.json \
    --users-path tau-bench-user/tau_bench/envs/airline/data/users.json \
    --out tasks_synth_airline.json \
    --num-tasks 10 \
    --seed 42

Notes:
- This script does not call any LLM or API.
- It emits TaskSpec-like dictionaries (id, description, user_scenario, evaluation_criteria, ...).
- Retail templates: cancel pending order; modify pending order items; return delivered items.
- Airline template: baggage allowance info (read-only); cancel reservation (if allowed).
"""

from __future__ import annotations
import argparse
import json
import os
import random
from dataclasses import asdict
from typing import Any, Dict, List, Optional

# -------- Core dataclasses (simplified copy) --------


def _task_dict(task: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure no dataclass instances remain."""
    return json.loads(json.dumps(task))


# -------- Retail generation --------

def load_retail_db(db_path: str) -> Dict[str, Any]:
    with open(db_path, "r") as f:
        data = json.load(f)
    # unify keys
    assert "orders" in data and "users" in data and "products" in data
    return data


def retail_sample_user(db: Dict[str, Any], rng: random.Random) -> Dict[str, Any]:
    user_id = rng.choice(list(db["users"].keys()))
    user = dict(db["users"][user_id])
    user["_user_id"] = user_id
    return user


def retail_sample_order(db: Dict[str, Any], user_id: str, status: str, rng: random.Random) -> Optional[Dict[str, Any]]:
    candidates = []
    for oid, order in db["orders"].items():
        if order.get("user_id") == user_id and order.get("status") == status:
            o = dict(order)
            o["_order_id"] = oid
            candidates.append(o)
    if not candidates:
        return None
    return rng.choice(candidates)


def retail_task_cancel_pending(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    user = retail_sample_user(db, rng)
    order = retail_sample_order(db, user["_user_id"], "pending", rng)
    if order is None:
        return None
    first = user["name"]["first_name"]
    last = user["name"]["last_name"]
    zip_code = user["address"]["zip"]
    order_id = order["_order_id"]
    actions = [
        {
            "action_id": f"{task_id}_0",
            "name": "find_user_id_by_name_zip",
            "arguments": {"first_name": first, "last_name": last, "zip": zip_code},
        },
        {"action_id": f"{task_id}_1", "name": "get_order_details", "arguments": {"order_id": order_id}},
        {
            "action_id": f"{task_id}_2",
            "name": "cancel_pending_order",
            "arguments": {"order_id": order_id, "reason": "no longer needed"},
        },
    ]
    return {
        "id": task_id,
        "description": {"purpose": "synthetic: cancel pending order"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "You want to cancel a pending order after confirmation.",
                "domain": "retail",
                "reason_for_call": f"You want to cancel order {order_id}.",
                "known_info": f"Your name is {first} {last}, zip {zip_code}.",
                "unknown_info": "You don't recall the email.",
            },
        },
        "initial_state": None,
        "evaluation_criteria": {
            "actions": actions,
            "communicate_info": [],
            "nl_assertions": None,
        },
        "annotations": None,
    }


def retail_task_modify_pending_items(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    user = retail_sample_user(db, rng)
    order = retail_sample_order(db, user["_user_id"], "pending", rng)
    if order is None or not order.get("items"):
        return None
    first = user["name"]["first_name"]
    last = user["name"]["last_name"]
    zip_code = user["address"]["zip"]
    order_id = order["_order_id"]
    item_ids = [order["items"][0]["item_id"]]
    # find alternative item from same product if available
    product_id = order["items"][0]["product_id"]
    product = db["products"].get(product_id)
    if not product:
        return None
    variants = list(product["variants"].values())
    new_item = rng.choice(variants)["item_id"]
    actions = [
        {
            "action_id": f"{task_id}_0",
            "name": "find_user_id_by_name_zip",
            "arguments": {"first_name": first, "last_name": last, "zip": zip_code},
        },
        {"action_id": f"{task_id}_1", "name": "get_order_details", "arguments": {"order_id": order_id}},
        {"action_id": f"{task_id}_2", "name": "get_product_details", "arguments": {"product_id": product_id}},
        {
            "action_id": f"{task_id}_3",
            "name": "modify_pending_order_items",
            "arguments": {
                "order_id": order_id,
                "item_ids": item_ids,
                "new_item_ids": [new_item],
                "payment_method_id": user["payment_methods"][0]["payment_method_id"],
            },
        },
    ]
    return {
        "id": task_id,
        "description": {"purpose": "synthetic: modify pending order items"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "You want to modify items in a pending order after confirmation.",
                "domain": "retail",
                "reason_for_call": f"You want to change items in order {order_id}.",
                "known_info": f"Your name is {first} {last}, zip {zip_code}.",
                "unknown_info": "You don't recall the email.",
            },
        },
        "initial_state": None,
        "evaluation_criteria": {"actions": actions, "communicate_info": [], "nl_assertions": None},
        "annotations": None,
    }


def retail_task_return_delivered(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    user = retail_sample_user(db, rng)
    order = retail_sample_order(db, user["_user_id"], "delivered", rng)
    if order is None or not order.get("items"):
        return None
    first = user["name"]["first_name"]
    last = user["name"]["last_name"]
    zip_code = user["address"]["zip"]
    order_id = order["_order_id"]
    items = order["items"]
    k = rng.randint(1, min(2, len(items)))
    chosen = rng.sample(items, k)
    item_ids = [it["item_id"] for it in chosen]
    pm = user["payment_methods"][0]["payment_method_id"]
    actions = [
        {
            "action_id": f"{task_id}_0",
            "name": "find_user_id_by_name_zip",
            "arguments": {"first_name": first, "last_name": last, "zip": zip_code},
        },
        {"action_id": f"{task_id}_1", "name": "get_order_details", "arguments": {"order_id": order_id}},
        {
            "action_id": f"{task_id}_2",
            "name": "return_delivered_order_items",
            "arguments": {"order_id": order_id, "item_ids": item_ids, "payment_method_id": pm},
        },
    ]
    return {
        "id": task_id,
        "description": {"purpose": "synthetic: return delivered items"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "You want to return delivered items and get a refund.",
                "domain": "retail",
                "reason_for_call": f"You want to return some items in order {order_id}.",
                "known_info": f"Your name is {first} {last}, zip {zip_code}.",
                "unknown_info": "You don't recall the email.",
            },
        },
        "initial_state": None,
        "evaluation_criteria": {"actions": actions, "communicate_info": [], "nl_assertions": None},
        "annotations": None,
    }


RETAIL_TEMPLATES = [
    retail_task_cancel_pending,
    retail_task_modify_pending_items,
    retail_task_return_delivered,
]


# -------- Airline generation --------

def load_airline_db(users_path: str, reservations_path: str, flights_path: str) -> Dict[str, Any]:
    with open(users_path, "r") as f:
        users = json.load(f)
    with open(reservations_path, "r") as f:
        reservations = json.load(f)
    with open(flights_path, "r") as f:
        flights = json.load(f)
    return {"users": users, "reservations": reservations, "flights": flights}


def airline_sample_user(db: Dict[str, Any], rng: random.Random) -> Dict[str, Any]:
    user_id = rng.choice(list(db["users"].keys()))
    u = dict(db["users"][user_id])
    u["_user_id"] = user_id
    return u


def airline_sample_reservation(db: Dict[str, Any], user_id: str, rng: random.Random) -> Optional[Dict[str, Any]]:
    candidates = []
    for rid, res in db["reservations"].items():
        if res.get("user_id") == user_id:
            r = dict(res)
            r["_reservation_id"] = rid
            candidates.append(r)
    if not candidates:
        return None
    return rng.choice(candidates)


def airline_baggage_allowance(membership: str, cabin: str) -> int:
    # Simple rules per policy
    rules = {
        "regular": {"basic economy": 0, "economy": 1, "business": 2},
        "silver": {"basic economy": 1, "economy": 2, "business": 3},
        "gold": {"basic economy": 2, "economy": 3, "business": 4},
    }
    return rules.get(membership.lower(), {}).get(cabin.lower(), 0)


def airline_task_baggage_info(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    user = airline_sample_user(db, rng)
    res = airline_sample_reservation(db, user["_user_id"], rng)
    if res is None:
        return None
    reservation_id = res["_reservation_id"]
    cabin = res["flights"][0]["cabin"]
    membership = user["membership_level"]
    allowance = airline_baggage_allowance(membership, cabin)

    actions = [
        {"action_id": f"{task_id}_0", "name": "get_reservation_details", "arguments": {"reservation_id": reservation_id}},
        {"action_id": f"{task_id}_1", "name": "get_user_details", "arguments": {"user_id": user["_user_id"]}},
    ]
    return {
        "id": task_id,
        "description": {"purpose": "synthetic: baggage allowance info"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "Ask about baggage allowance for the upcoming flight.",
                "domain": "airline",
                "reason_for_call": f"You want to know how many checked bags are allowed for reservation {reservation_id}.",
                "known_info": f"Your user id is {user['_user_id']}.",
                "unknown_info": None,
            },
        },
        "initial_state": None,
        "evaluation_criteria": {
            "actions": actions,
            "communicate_info": [str(allowance)],
            "nl_assertions": None,
        },
        "annotations": None,
    }


def airline_task_cancel_reservation(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    user = airline_sample_user(db, rng)
    res = airline_sample_reservation(db, user["_user_id"], rng)
    if res is None:
        return None
    reservation_id = res["_reservation_id"]
    actions = [
        {"action_id": f"{task_id}_0", "name": "get_reservation_details", "arguments": {"reservation_id": reservation_id}},
        {"action_id": f"{task_id}_1", "name": "get_user_details", "arguments": {"user_id": user["_user_id"]}},
        {
            "action_id": f"{task_id}_2",
            "name": "cancel_reservation",
            "arguments": {"reservation_id": reservation_id, "reason": "change of plan"},
        },
    ]
    return {
        "id": task_id,
        "description": {"purpose": "synthetic: cancel reservation with confirmation"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "task_instructions": "You want to cancel your flight if allowed and get a refund.",
                "domain": "airline",
                "reason_for_call": f"You want to cancel reservation {reservation_id}.",
                "known_info": f"Your user id is {user['_user_id']}.",
                "unknown_info": None,
            },
        },
        "initial_state": None,
        "evaluation_criteria": {"actions": actions, "communicate_info": [], "nl_assertions": None},
        "annotations": None,
    }


AIRLINE_TEMPLATES = [
    airline_task_baggage_info,
    airline_task_cancel_reservation,
]


# -------- Driver --------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline"], required=True)
    parser.add_argument("--db-path", help="Retail: path to db.json (with orders/users/products)")
    parser.add_argument("--users-path", help="Airline: users.json")
    parser.add_argument("--flights-path", help="Airline: flights.json")
    parser.add_argument("--reservations-path", help="Airline: reservations.json")
    parser.add_argument("--out", required=True, help="Output tasks.json path")
    parser.add_argument("--num-tasks", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    tasks: List[Dict[str, Any]] = []

    if args.domain == "retail":
        if not args.db_path:
            parser.error("--db-path is required for retail")
        db = load_retail_db(args.db_path)
        templates = RETAIL_TEMPLATES
        attempts = 0
        while len(tasks) < args.num_tasks and attempts < args.num_tasks * 5:
            tpl = rng.choice(templates)
            task_id = f"retail_synth_{len(tasks)}"
            t = tpl(task_id, db, rng)
            attempts += 1
            if t:
                tasks.append(_task_dict(t))

    elif args.domain == "airline":
        if not (args.users_path and args.reservations_path and args.flights_path):
            parser.error("--users-path, --reservations-path, --flights-path are required for airline")
        db = load_airline_db(args.users_path, args.reservations_path, args.flights_path)
        templates = AIRLINE_TEMPLATES
        attempts = 0
        while len(tasks) < args.num_tasks and attempts < args.num_tasks * 5:
            tpl = rng.choice(templates)
            task_id = f"airline_synth_{len(tasks)}"
            t = tpl(task_id, db, rng)
            attempts += 1
            if t:
                tasks.append(_task_dict(t))

    else:
        parser.error("Unknown domain")

    with open(args.out, "w") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(tasks)} tasks to {args.out}")


if __name__ == "__main__":
    main()
