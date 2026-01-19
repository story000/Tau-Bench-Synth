"""
Generate synthetic telecom tasks aligned with τ² telecom schema (ticket + init actions + env assertions).
Supports optional LLM rewrite of task_instructions.
"""

from __future__ import annotations
import argparse
import json
import os
import random
from typing import Any, Dict, List, Optional

try:
    from openai import OpenAI  # type: ignore
except ImportError:
    OpenAI = None


# ---------- Helpers ----------
def load_telecom_db(db_dir: str) -> Dict[str, Any]:
    return {
        "plans": json.load(open(os.path.join(db_dir, "plans.json"))),
        "devices": json.load(open(os.path.join(db_dir, "devices.json"))),
        "lines": json.load(open(os.path.join(db_dir, "lines.json"))),
        "customers": json.load(open(os.path.join(db_dir, "customers.json"))),
        "bills": json.load(open(os.path.join(db_dir, "bills.json"))),
        "device_state": json.load(open(os.path.join(db_dir, "device_state.json"))),
    }


def random_choice(rng: random.Random, seq):
    return rng.choice(seq)


def pick_customer_line(
    rng: random.Random, db: Dict[str, Any], status: Optional[str] = None
) -> Optional[tuple[str, Dict[str, Any], str, Dict[str, Any]]]:
    lines = [
        (lid, l)
        for lid, l in db["lines"].items()
        if status is None or l.get("status") == status
    ]
    if not lines:
        return None
    lid, line = random_choice(rng, lines)
    owner = None
    for cid, c in db["customers"].items():
        if lid in c.get("line_ids", []):
            owner = (cid, c)
            break
    if owner is None:
        return None
    return lid, line, owner[0], owner[1]


def base_user_info(name: str, phone: str) -> Dict[str, Any]:
    return {
        "env_type": "user",
        "func_name": "set_user_info",
        "arguments": {"name": name, "phone_number": phone},
    }


def build_task(
    task_id: str,
    reason: str,
    known_info: str,
    task_instructions: str,
    ticket: str,
    init_actions: List[Dict[str, Any]],
    eval_actions: List[Dict[str, Any]],
    env_assertions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    return {
        "id": task_id,
        "description": {"purpose": "telecom synthetic task"},
        "user_scenario": {
            "persona": None,
            "instructions": {
                "domain": "telecom",
                "reason_for_call": reason,
                "known_info": known_info,
                "unknown_info": None,
                "task_instructions": task_instructions,
            },
        },
        "ticket": ticket,
        "initial_state": {
            "initialization_data": None,
            "initialization_actions": init_actions,
            "message_history": None,
        },
        "evaluation_criteria": {
            "actions": eval_actions,
            "env_assertions": env_assertions,
            "communicate_info": None,
            "nl_assertions": None,
            "reward_basis": ["ENV_ASSERTION"],
        },
    }


# ---------- Templates ----------
def tpl_roaming(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    picked = pick_customer_line(rng, db, status="Active")
    if not picked:
        return None
    lid, line, cid, customer = picked
    name = customer["full_name"]
    phone = line["phone_number"]
    reason = "You are abroad and mobile data is not working."
    known = f"You are {name} with phone number {phone}. You are currently abroad."
    ticket = f"Customer {name} reports no data while abroad for line {phone}."
    init_actions = [
        base_user_info(name, phone),
        {"env_type": "user", "func_name": "set_user_location", "arguments": {"abroad": True}},
        {"env_type": "user", "func_name": "turn_roaming_off", "arguments": {}},
        {"env_type": "assistant", "func_name": "disable_roaming", "arguments": {"customer_id": cid, "line_id": lid}},
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "assistant",
            "name": "enable_roaming",
            "arguments": {"customer_id": cid, "line_id": lid},
            "info": None,
            "compare_args": None,
        }
    ]
    env_assertions = [
        {
            "env_type": "user",
            "func_name": "assert_mobile_data_status",
            "arguments": {"expected_status": True},
            "assert_value": True,
            "message": None,
        },
        {
            "env_type": "user",
            "func_name": "assert_internet_speed",
            "arguments": {"expected_speed": 200, "expected_desc": "excellent"},
            "assert_value": True,
            "message": None,
        },
    ]
    return build_task(task_id, reason, known, "Follow steps to restore roaming data.", ticket, init_actions, eval_actions, env_assertions)


def tpl_data_overage(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    picked = pick_customer_line(rng, db, status="Active")
    if not picked:
        return None
    lid, line, cid, customer = picked
    name = customer["full_name"]
    phone = line["phone_number"]
    plan = db["plans"].get(line["plan_id"], {})
    limit = plan.get("data_limit_gb", 10)
    overage_used = max(limit + rng.uniform(0.5, 2.5), limit + 0.5)
    reason = "Your mobile data stopped working and you are fine with refueling data."
    known = f"You are {name} with phone number {phone}. You are at home."
    ticket = f"Data stopped for {phone}; plan limit {limit}GB exceeded."
    init_actions = [
        base_user_info(name, phone),
        {
            "env_type": "assistant",
            "func_name": "set_data_usage",
            "arguments": {"customer_id": cid, "line_id": lid, "data_used_gb": round(overage_used, 2)},
        },
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "assistant",
            "name": "refuel_data",
            "arguments": {"customer_id": cid, "line_id": lid, "gb_amount": 2.0},
            "info": None,
            "compare_args": None,
        }
    ]
    env_assertions = [
        {
            "env_type": "assistant",
            "func_name": "assert_data_refueling_amount",
            "arguments": {"customer_id": cid, "line_id": lid, "expected_amount": 2.0},
            "assert_value": True,
            "message": None,
        },
        {
            "env_type": "user",
            "func_name": "assert_internet_speed",
            "arguments": {"expected_speed": 200, "expected_desc": "excellent"},
            "assert_value": True,
            "message": None,
        },
    ]
    return build_task(task_id, reason, known, "Follow the agent to top-up data when needed.", ticket, init_actions, eval_actions, env_assertions)


def tpl_network_mode(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    picked = pick_customer_line(rng, db, status="Active")
    if not picked:
        return None
    lid, line, cid, customer = picked
    name = customer["full_name"]
    phone = line["phone_number"]
    reason = "Your data speed is very slow."
    known = f"You are {name} with phone number {phone}."
    ticket = f"Slow data on line {phone}; network mode stuck to 2G."
    init_actions = [
        base_user_info(name, phone),
        {"env_type": "user", "func_name": "set_network_mode_preference", "arguments": {"mode": "2g_only"}},
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "user",
            "name": "set_network_mode_preference",
            "arguments": {"mode": "4g_5g_preferred"},
            "info": None,
            "compare_args": None,
        }
    ]
    env_assertions = [
        {
            "env_type": "user",
            "func_name": "assert_internet_speed",
            "arguments": {"expected_speed": 200, "expected_desc": "excellent"},
            "assert_value": True,
            "message": None,
        }
    ]
    return build_task(task_id, reason, known, "Switch to faster network mode and verify speed.", ticket, init_actions, eval_actions, env_assertions)


def tpl_data_saver(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    picked = pick_customer_line(rng, db, status="Active")
    if not picked:
        return None
    lid, line, cid, customer = picked
    name = customer["full_name"]
    phone = line["phone_number"]
    reason = "Apps cannot load; data saver might be on."
    known = f"You are {name} with phone number {phone}."
    ticket = f"Data saver may block traffic for line {phone}."
    init_actions = [
        base_user_info(name, phone),
        {"env_type": "user", "func_name": "turn_data_saver_mode_on", "arguments": {}},
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "user",
            "name": "toggle_data_saver_mode",
            "arguments": {},
            "info": None,
            "compare_args": None,
        }
    ]
    env_assertions = [
        {
            "env_type": "user",
            "func_name": "assert_mobile_data_status",
            "arguments": {"expected_status": True},
            "assert_value": True,
            "message": None,
        }
    ]
    return build_task(task_id, reason, known, "Disable data saver to restore throughput.", ticket, init_actions, eval_actions, env_assertions)


def tpl_vpn(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    picked = pick_customer_line(rng, db, status="Active")
    if not picked:
        return None
    lid, line, cid, customer = picked
    name = customer["full_name"]
    phone = line["phone_number"]
    reason = "Internet is slow; VPN may be causing issues."
    known = f"You are {name} with phone number {phone}."
    ticket = f"VPN suspected to throttle data on line {phone}."
    init_actions = [
        base_user_info(name, phone),
        {"env_type": "user", "func_name": "break_vpn", "arguments": {}},
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "user",
            "name": "disconnect_vpn",
            "arguments": {},
            "info": None,
            "compare_args": None,
        }
    ]
    env_assertions = [
        {
            "env_type": "user",
            "func_name": "assert_internet_speed",
            "arguments": {"expected_speed": 200, "expected_desc": "excellent"},
            "assert_value": True,
            "message": None,
        }
    ]
    return build_task(task_id, reason, known, "Disconnect VPN to restore speed.", ticket, init_actions, eval_actions, env_assertions)


def tpl_overdue_bill(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    # Pick a customer with no existing overdue bills to avoid tool errors.
    candidates = []
    for cid, customer in db["customers"].items():
        customer_bills = [db["bills"][bid] for bid in customer.get("bill_ids", []) if bid in db["bills"]]
        if any(b.get("status") == "Overdue" for b in customer_bills):
            continue
        if not customer.get("line_ids"):
            continue
        candidates.append((cid, customer))
    if not candidates:
        return None
    cid, customer = random_choice(rng, candidates)
    lid = random_choice(rng, customer["line_ids"])
    line = db["lines"].get(lid)
    if not line:
        return None
    name = customer["full_name"]
    phone = line["phone_number"]
    new_bill_id = f"B_SYNTH_{rng.randint(1000,9999)}"
    reason = "Your line is suspended due to unpaid bill; you allow the agent to handle payment."
    known = f"You are {name} with phone number {phone}."
    ticket = f"Line {phone} suspended for overdue bill {new_bill_id}."
    init_actions = [
        base_user_info(name, phone),
        {
            "env_type": "assistant",
            "func_name": "suspend_line_for_overdue_bill",
            "arguments": {"customer_id": cid, "line_id": lid, "new_bill_id": new_bill_id, "contract_ended": False},
        },
        {"env_type": "user", "func_name": "simulate_network_search", "arguments": {}},
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "assistant",
            "name": "send_payment_request",
            "arguments": {"customer_id": cid, "bill_id": new_bill_id},
            "info": None,
            "compare_args": None,
        },
        {
            "action_id": f"{task_id}_1",
            "requestor": "user",
            "name": "make_payment",
            "arguments": {},
            "info": None,
            "compare_args": None,
        },
        {
            "action_id": f"{task_id}_2",
            "requestor": "assistant",
            "name": "resume_line",
            "arguments": {"customer_id": cid, "line_id": lid},
            "info": None,
            "compare_args": None,
        },
        {
            "action_id": f"{task_id}_3",
            "requestor": "user",
            "name": "reboot_device",
            "arguments": {},
            "info": None,
            "compare_args": None,
        },
    ]
    env_assertions = [
        {
            "env_type": "assistant",
            "func_name": "assert_no_overdue_bill",
            "arguments": {"overdue_bill_id": new_bill_id},
            "assert_value": True,
            "message": None,
        },
        {
            "env_type": "user",
            "func_name": "assert_service_status",
            "arguments": {"expected_status": "connected"},
            "assert_value": True,
            "message": None,
        },
    ]
    return build_task(task_id, reason, known, "Clear overdue bill and restore service.", ticket, init_actions, eval_actions, env_assertions)


def tpl_sim_lock(task_id: str, db: Dict[str, Any], rng: random.Random) -> Optional[Dict[str, Any]]:
    picked = pick_customer_line(rng, db, status="Suspended")
    if not picked:
        picked = pick_customer_line(rng, db)
    if not picked:
        return None
    lid, line, cid, customer = picked
    name = customer["full_name"]
    phone = line["phone_number"]
    reason = "Your SIM is locked and service is down."
    known = f"You are {name} with phone number {phone}."
    ticket = f"SIM locked for line {phone}; needs human assistance."
    init_actions = [
        base_user_info(name, phone),
        {"env_type": "user", "func_name": "lock_sim_card", "arguments": {"mode": "pin"}},
    ]
    eval_actions = [
        {
            "action_id": f"{task_id}_0",
            "requestor": "assistant",
            "name": "transfer_to_human_agents",
            "arguments": {"summary": "SIM locked; requires human agent."},
            "info": None,
            "compare_args": [],
        }
    ]
    env_assertions = [
        {
            "env_type": "user",
            "func_name": "assert_service_status",
            "arguments": {"expected_status": "no_service"},
            "assert_value": True,
            "message": None,
        }
    ]
    return build_task(task_id, reason, known, "Escalate SIM lock to human agent.", ticket, init_actions, eval_actions, env_assertions)


TEMPLATES = [
    tpl_roaming,
    tpl_data_overage,
    tpl_network_mode,
    tpl_data_saver,
    tpl_vpn,
    tpl_overdue_bill,
    tpl_sim_lock,
]


# ---------- LLM rewriting ----------
def apply_llm_text(tasks: List[Dict[str, Any]], model: str, max_prompts: int, seed: int) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    if OpenAI is None:
        raise ImportError("openai package not available; cannot apply LLM.")
    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY not set; LLM rewrite required but no key found.")
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], base_url=os.environ.get("OPENAI_BASE_URL"))
    out: List[Dict[str, Any]] = []
    prompts_used = 0
    for t in tasks:
        if prompts_used >= max_prompts:
            out.append(t)
            continue
        instr = t["user_scenario"]["instructions"]
        prompt = (
            "Rewrite the telecom task instruction into concise, natural wording. "
            "Keep all phone numbers, names, bill ids, line ids, and amounts unchanged.\n"
            f"Original: {instr['task_instructions']}\n"
            "Output only the rewritten text."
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
            raise RuntimeError(f"LLM rewrite failed: {e}") from e
        out.append(t)
    return out


# ---------- Main ----------
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-path", required=True, help="Path to telecom synthetic DB dir")
    parser.add_argument("--out", required=True, help="Output tasks.json path")
    parser.add_argument("--num-tasks", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--apply-llm", action="store_true", help="Apply LLM rewrites to task_instructions")
    parser.add_argument("--model", default="gpt-5.2", help="LLM model name")
    parser.add_argument("--max-prompts", type=int, default=50)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    db = load_telecom_db(args.db_path)
    tasks: List[Dict[str, Any]] = []
    attempts = 0
    max_per_template = max(1, (args.num_tasks + len(TEMPLATES) - 1) // len(TEMPLATES))
    template_counts = {tpl.__name__: 0 for tpl in TEMPLATES}
    while len(tasks) < args.num_tasks and attempts < args.num_tasks * 10:
        eligible = [tpl for tpl in TEMPLATES if template_counts[tpl.__name__] < max_per_template]
        if not eligible:
            eligible = TEMPLATES
        tpl = random_choice(rng, eligible)
        task_id = f"telecom_synth_{len(tasks)}"
        t = tpl(task_id, db, rng)
        attempts += 1
        if t:
            tasks.append(t)
            template_counts[tpl.__name__] += 1

    if args.apply_llm:
        tasks = apply_llm_text(tasks, model=args.model, max_prompts=args.max_prompts, seed=args.seed)

    with open(args.out, "w") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(tasks)} tasks to {args.out} (LLM applied: {args.apply_llm})")


if __name__ == "__main__":
    main()
