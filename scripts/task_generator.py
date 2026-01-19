"""
Task generator skeleton (no API calls). Keeps tool/policy consistent with benchmark;
DB content to be reconstructed by caller.
"""

from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional
import random


# ---------- Core Spec ----------
@dataclass
class ActionSpec:
    action_id: str
    name: str
    arguments: Dict[str, Any]
    info: Optional[str] = None


@dataclass
class UserInstructions:
    task_instructions: str
    domain: str
    reason_for_call: str
    known_info: str
    unknown_info: Optional[str] = None


@dataclass
class UserScenario:
    persona: Optional[str]
    instructions: UserInstructions


@dataclass
class TaskDescription:
    purpose: Optional[str] = None
    relevant_policies: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class EvaluationCriteria:
    actions: List[ActionSpec]
    communicate_info: List[str]
    nl_assertions: Optional[List[str]] = None


@dataclass
class TaskSpec:
    id: str
    description: TaskDescription
    user_scenario: UserScenario
    initial_state: Optional[Dict[str, Any]]
    evaluation_criteria: EvaluationCriteria
    annotations: Optional[Dict[str, Any]] = None


def to_jsonable(task: TaskSpec) -> Dict[str, Any]:
    return asdict(task)


# ---------- DB Sampling Helpers (caller must supply reconstructed DB) ----------
class RetailSampler:
    def __init__(self, db: Dict[str, Any], rng: Optional[random.Random] = None):
        self.db = db
        self.rng = rng or random.Random()

    def sample_user(self) -> Dict[str, Any]:
        user_id = self.rng.choice(list(self.db["users"].keys()))
        u = dict(self.db["users"][user_id])
        u["_user_id"] = user_id
        return u

    def sample_order(self, user_id: str, status: str) -> Dict[str, Any]:
        candidates = []
        for oid, order in self.db["orders"].items():
            if order.get("user_id") == user_id and order.get("status") == status:
                o = dict(order)
                o["_order_id"] = oid
                candidates.append(o)
        if not candidates:
            raise ValueError(f"No order with status={status} for user={user_id}")
        return self.rng.choice(candidates)


# ---------- Retail Example Template (return delivered items) ----------
def retail_return_delivered_task(task_id: str, sampler: RetailSampler) -> TaskSpec:
    user = sampler.sample_user()
    user_id = user["_user_id"]
    order = sampler.sample_order(user_id, status="delivered")
    order_id = order["_order_id"]
    items = order["items"]
    k = sampler.rng.randint(1, min(3, len(items)))
    chosen = sampler.rng.sample(items, k)
    item_ids = [it["item_id"] for it in chosen]
    pm_ids = [pm["payment_method_id"] for pm in user.get("payment_methods", [])]
    if not pm_ids:
        raise ValueError("User has no payment methods")
    payment_method_id = sampler.rng.choice(pm_ids)

    first_name = user["name"]["first_name"]
    last_name = user["name"]["last_name"]
    zip_code = user["address"]["zip"]

    ui = UserInstructions(
        task_instructions="你做事认真，希望一次把退货处理完。",
        domain="retail",
        reason_for_call=f"你想退掉订单 {order_id} 中的 {k} 件商品。",
        known_info=f"你是 {first_name} {last_name}，邮编 {zip_code}。",
        unknown_info="你不记得注册邮箱。",
    )

    actions = [
        ActionSpec(
            action_id=f"{task_id}_0",
            name="find_user_id_by_name_zip",
            arguments={"first_name": first_name, "last_name": last_name, "zip": zip_code},
        ),
        ActionSpec(
            action_id=f"{task_id}_1",
            name="get_order_details",
            arguments={"order_id": order_id},
        ),
        ActionSpec(
            action_id=f"{task_id}_2",
            name="return_delivered_order_items",
            arguments={
                "order_id": order_id,
                "item_ids": item_ids,
                "payment_method_id": payment_method_id,
            },
        ),
    ]

    return TaskSpec(
        id=task_id,
        description=TaskDescription(purpose="合成：退货 delivered items（含身份认证+确认写库）"),
        user_scenario=UserScenario(persona=None, instructions=ui),
        initial_state=None,
        evaluation_criteria=EvaluationCriteria(actions=actions, communicate_info=[]),
    )


# ---------- Validation Skeleton (hash-based or rules-based) ----------
def validate_task(task: TaskSpec, db: Dict[str, Any]) -> None:
    """
    Placeholder for legality checks:
    - all arguments exist in db
    - order status matches expected
    - tool sequence respects policy (e.g., auth before write)
    """
    # Implement concrete checks as needed
    return


__all__ = [
    "ActionSpec",
    "UserInstructions",
    "UserScenario",
    "TaskDescription",
    "EvaluationCriteria",
    "TaskSpec",
    "to_jsonable",
    "RetailSampler",
    "retail_return_delivered_task",
    "validate_task",
]
