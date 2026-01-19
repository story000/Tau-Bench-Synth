"""
Generate synthetic DB files (offline, no API) with the same schema as the
benchmark. Tools remain identical; DB content is freshly generated.

Usage examples:
  # Retail DB (users.json, products.json, orders.json)
  python scripts/generate_synthetic_db.py --domain retail --out-dir synthetic/retail \
    --num-users 50 --num-products 30 --num-orders 100 --seed 42

  # Airline DB (users.json, flights.json, reservations.json)
  python scripts/generate_synthetic_db.py --domain airline --out-dir synthetic/airline \
    --num-users 50 --num-flights 20 --num-reservations 100 --seed 42

Outputs:
  retail: users.json, products.json, orders.json
  airline: users.json, flights.json, reservations.json
"""

from __future__ import annotations
import argparse
import json
import os
import random
import string
from datetime import date, timedelta
from typing import Any, Dict, List, Tuple


def _rand_choice(rng: random.Random, seq):
    return rng.choice(seq)


def _rand_str(rng: random.Random, prefix: str, length: int = 6) -> str:
    tail = "".join(rng.choices(string.digits, k=length))
    return f"{prefix}{tail}"


# ---------------- Retail ----------------
COLORS = ["red", "blue", "green", "black", "white", "purple"]
SIZES = ["XS", "S", "M", "L", "XL"]
MATERIALS = ["cotton", "polyester", "leather", "wool"]
STYLES = ["crew neck", "v-neck", "polo", "hoodie"]


def gen_retail_users(rng: random.Random, num_users: int) -> Dict[str, Any]:
    users = {}
    for i in range(num_users):
        first = _rand_choice(rng, ["Noah", "Emma", "Liam", "Olivia", "Mia", "Ethan", "Ava", "Sophia", "Isabella", "Lucas"])
        last = _rand_choice(rng, ["Brown", "Garcia", "Johnson", "Kim", "Li", "Davis", "Martin", "Anderson", "Muller", "Ito"])
        user_id = f"{first.lower()}_{last.lower()}_{rng.randint(1000,9999)}"
        email = f"{first.lower()}.{last.lower()}{rng.randint(1000,9999)}@example.com"
        pm1 = f"credit_card_{rng.randint(1000000,9999999)}"
        pm2 = f"paypal_{rng.randint(1000000,9999999)}"
        users[user_id] = {
            "name": {"first_name": first, "last_name": last},
            "address": {
                "address1": f"{rng.randint(100,999)} Main Street",
                "address2": f"Suite {rng.randint(100,999)}",
                "city": _rand_choice(rng, ["Denver", "Seattle", "Austin", "New York", "Chicago"]),
                "country": "USA",
                "state": _rand_choice(rng, ["CO", "WA", "TX", "NY", "IL"]),
                "zip": str(rng.randint(10000, 99999)),
            },
            "email": email,
            "payment_methods": {
                pm1: {"source": "credit_card", "brand": _rand_choice(rng, ["visa", "mastercard"]), "last_four": str(rng.randint(1000, 9999)), "id": pm1},
                pm2: {"source": "paypal", "id": pm2},
            },
            "orders": [],
        }
    return users


def gen_retail_products(rng: random.Random, num_products: int) -> Dict[str, Any]:
    products = {}
    for i in range(num_products):
        pid = str(rng.randint(1000000000, 9999999999))
        name = _rand_choice(rng, ["T-Shirt", "Jeans", "Shoes", "Jacket", "Watch", "Bag", "Headphone", "Keyboard", "Lamp", "Bottle"])
        variants = {}
        for _ in range(rng.randint(3, 8)):
            item_id = str(rng.randint(1000000000, 9999999999))
            variants[item_id] = {
                "item_id": item_id,
                "options": {
                    "color": _rand_choice(rng, COLORS),
                    "size": _rand_choice(rng, SIZES),
                    "material": _rand_choice(rng, MATERIALS),
                    "style": _rand_choice(rng, STYLES),
                },
                "available": True,
                "price": round(rng.uniform(20, 300), 2),
            }
        products[pid] = {"name": name, "product_id": pid, "variants": variants}
    return products


def gen_retail_orders(rng: random.Random, users: Dict[str, Any], products: Dict[str, Any], num_orders: int) -> Dict[str, Any]:
    orders = {}
    statuses = ["pending", "processed", "delivered"]
    for i in range(num_orders):
        user_id = _rand_choice(rng, list(users.keys()))
        status = _rand_choice(rng, statuses)
        order_id = f"#W{rng.randint(1000000,9999999)}"
        product_id = _rand_choice(rng, list(products.keys()))
        variants = list(products[product_id]["variants"].values())
        item = _rand_choice(rng, variants)
        items = [{
            "name": products[product_id]["name"],
            "product_id": product_id,
            "item_id": item["item_id"],
            "price": item["price"],
            "options": item["options"],
        }]
        pm = _rand_choice(rng, list(users[user_id]["payment_methods"].keys()))
        orders[order_id] = {
            "order_id": order_id,
            "user_id": user_id,
            "address": users[user_id]["address"],
            "items": items,
            "fulfillments": [] if status != "delivered" else [{"tracking_id": [str(rng.randint(100000000000, 999999999999))], "item_ids": [items[0]["item_id"]]}],
            "status": status,
            "payment_history": [{"transaction_type": "payment", "amount": item["price"], "payment_method_id": pm}],
        }
        users[user_id]["orders"].append(order_id)
    return orders


def generate_retail(out_dir: str, num_users: int, num_products: int, num_orders: int, seed: int) -> None:
    rng = random.Random(seed)
    users = gen_retail_users(rng, num_users)
    products = gen_retail_products(rng, num_products)
    orders = gen_retail_orders(rng, users, products, num_orders)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "users.json"), "w") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "products.json"), "w") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "orders.json"), "w") as f:
        json.dump(orders, f, indent=2, ensure_ascii=False)
    print(f"Retail DB written to {out_dir}")


# ---------------- Airline ----------------

def gen_airline_users(rng: random.Random, num_users: int) -> Dict[str, Any]:
    levels = ["regular", "silver", "gold"]
    users = {}
    for _ in range(num_users):
        first = _rand_choice(rng, ["Mia", "Noah", "Ethan", "Ava", "Sophia", "Yara", "Lucas", "Emma"])
        last = _rand_choice(rng, ["Li", "Kim", "Garcia", "Anderson", "Silva", "Muller", "Ito"])
        user_id = f"{first.lower()}_{last.lower()}_{rng.randint(1000,9999)}"
        email = f"{first.lower()}.{last.lower()}{rng.randint(1000,9999)}@example.com"
        pm = f"credit_card_{rng.randint(1000000,9999999)}"
        users[user_id] = {
            "name": {"first_name": first, "last_name": last},
            "address": {
                "address1": f"{rng.randint(100,999)} Lakeview Drive",
                "address2": f"Suite {rng.randint(100,999)}",
                "city": _rand_choice(rng, ["Denver", "Seattle", "Austin", "New York", "Chicago"]),
                "country": "USA",
                "state": _rand_choice(rng, ["CO", "WA", "TX", "NY", "IL"]),
                "zip": str(rng.randint(10000, 99999)),
            },
            "email": email,
            "dob": "1990-01-01",
            "payment_methods": {
                pm: {"source": "credit_card", "brand": _rand_choice(rng, ["visa", "mastercard"]), "last_four": str(rng.randint(1000, 9999)), "id": pm}
            },
            "saved_passengers": [],
            "membership": _rand_choice(rng, levels),
            "reservations": [],
        }
    return users


def gen_airline_flights(rng: random.Random, num_flights: int) -> Dict[str, Any]:
    origins = ["PHL", "LGA", "JFK", "SFO", "LAX", "ORD", "SEA"]
    destinations = ["PHL", "LGA", "JFK", "SFO", "LAX", "ORD", "SEA"]
    flights = {}
    for i in range(num_flights):
        flight_number = f"FLT{rng.randint(100,999)}"
        origin = _rand_choice(rng, origins)
        dest = _rand_choice(rng, [d for d in destinations if d != origin])
        dates = {}
        for day in range(1, 6):
            date_str = f"2024-06-0{day}"
            status = _rand_choice(rng, ["available", "cancelled", "landed", "available"])
            dates[date_str] = (
                {"status": "available",
                 "available_seats": {"basic_economy": rng.randint(1, 20), "economy": rng.randint(1, 20), "business": rng.randint(1, 20)},
                 "prices": {"basic_economy": rng.randint(50, 150), "economy": rng.randint(150, 400), "business": rng.randint(400, 900)}}
                if status == "available" else {"status": status}
            )
        flights[flight_number] = {
            "flight_number": flight_number,
            "origin": origin,
            "destination": dest,
            "scheduled_departure_time_est": "06:00:00",
            "scheduled_arrival_time_est": "09:00:00",
            "dates": dates,
        }
    return flights


def gen_airline_reservations(rng: random.Random, users: Dict[str, Any], flights: Dict[str, Any], num_reservations: int) -> Dict[str, Any]:
    cabins = ["basic economy", "economy", "business"]
    resv = {}
    for _ in range(num_reservations):
        user_id = _rand_choice(rng, list(users.keys()))
        cabin = _rand_choice(rng, cabins)
        flight_number = _rand_choice(rng, list(flights.keys()))
        date = _rand_choice(rng, list(flights[flight_number]["dates"].keys()))
        rid = _rand_str(rng, "RSV", 6)
        passenger = {
            "first_name": users[user_id]["name"]["first_name"],
            "last_name": users[user_id]["name"]["last_name"],
            "dob": "1990-01-01",
        }
        pm = list(users[user_id]["payment_methods"].keys())[0]
        resv[rid] = {
            "reservation_id": rid,
            "user_id": user_id,
            "origin": flights[flight_number]["origin"],
            "destination": flights[flight_number]["destination"],
            "flight_type": "one way",
            "cabin": cabin,
            "flights": [{"flight_number": flight_number, "date": date, "cabin": cabin}],
            "passengers": [passenger],
            "payment_history": [{"transaction_type": "payment", "amount": rng.randint(100, 500), "payment_method_id": pm}],
            "created_at": "2024-06-01T10:00:00",
            "total_baggages": 0,
            "nonfree_baggages": 0,
            "insurance": False,
        }
        users[user_id]["reservations"].append(rid)
    return resv


def generate_airline(out_dir: str, num_users: int, num_flights: int, num_reservations: int, seed: int) -> None:
    rng = random.Random(seed)
    users = gen_airline_users(rng, num_users)
    flights = gen_airline_flights(rng, num_flights)
    reservations = gen_airline_reservations(rng, users, flights, num_reservations)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "users.json"), "w") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "flights.json"), "w") as f:
        json.dump(flights, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "reservations.json"), "w") as f:
        json.dump(reservations, f, indent=2, ensure_ascii=False)
    print(f"Airline DB written to {out_dir}")


# ---------------- Telecom ----------------

TELECOM_DEVICE_TYPES = ["phone", "tablet", "router", "watch"]
TELECOM_STATUSES = ["Active", "Suspended", "Pending Activation", "Closed"]
TELECOM_BILL_STATUSES = ["Draft", "Issued", "Paid", "Overdue", "Awaiting Payment", "Disputed"]


def _rand_phone(rng: random.Random, existing: set[str]) -> str:
    phone = f"555-123-{rng.randint(1000, 9999)}"
    while phone in existing:
        phone = f"555-123-{rng.randint(1000, 9999)}"
    existing.add(phone)
    return phone


def gen_telecom_plans(rng: random.Random, num_plans: int) -> Dict[str, Any]:
    plans: Dict[str, Any] = {}
    base_names = ["Basic", "Premium", "Unlimited", "Family", "Pro", "Lite"]
    for _ in range(num_plans):
        pid = f"P{rng.randint(1000, 9999)}"
        name = f"{_rand_choice(rng, base_names)} {rng.randint(1, 99)}"
        data_limit = rng.choice([5, 10, 15, 25, 50, 999])
        price = round(rng.uniform(25, 120), 1)
        refuel_price = round(rng.uniform(1.0, 10.0), 1)
        plans[pid] = {
            "plan_id": pid,
            "name": name,
            "data_limit_gb": float(data_limit),
            "price_per_month": price,
            "data_refueling_price_per_gb": refuel_price,
        }
    return plans


def gen_telecom_devices(rng: random.Random, num_devices: int) -> Dict[str, Any]:
    devices: Dict[str, Any] = {}
    for _ in range(num_devices):
        did = f"D{rng.randint(1000, 9999)}"
        dtype = _rand_choice(rng, TELECOM_DEVICE_TYPES)
        devices[did] = {
            "device_id": did,
            "device_type": dtype,
            "model": f"{dtype.capitalize()} Model {rng.randint(1, 30)}",
            "imei": str(rng.randint(10**14, 10**15 - 1)),
            "is_esim_capable": rng.random() < 0.7,
            "activated": True,
            "activation_date": "2025-01-15T10:00:00",
        }
        if devices[did]["is_esim_capable"] and rng.random() < 0.3:
            devices[did]["last_esim_transfer_date"] = "2025-01-05T09:30:00"
    return devices


def gen_telecom_lines(
    rng: random.Random,
    num_lines: int,
    plans: Dict[str, Any],
    devices: Dict[str, Any],
) -> Dict[str, Any]:
    lines: Dict[str, Any] = {}
    phones: set[str] = set()
    plan_ids = list(plans.keys())
    device_ids = list(devices.keys())
    for _ in range(num_lines):
        lid = f"L{rng.randint(1000, 9999)}"
        phone_number = _rand_phone(rng, phones)
        plan_id = _rand_choice(rng, plan_ids)
        device_id = _rand_choice(rng, device_ids)
        limit = plans[plan_id]["data_limit_gb"]
        data_used = round(rng.uniform(0, limit * 1.3), 2)
        status = _rand_choice(rng, ["Active", "Active", "Active", "Suspended"])
        line = {
            "line_id": lid,
            "phone_number": phone_number,
            "status": status,
            "plan_id": plan_id,
            "device_id": device_id,
            "data_used_gb": data_used,
            "data_refueling_gb": 0.0,
            "roaming_enabled": rng.random() < 0.4,
            "contract_end_date": "2027-12-31",
            "last_plan_change_date": "2025-01-10",
        }
        if status == "Suspended" and rng.random() < 0.5:
            line["suspension_start_date"] = "2025-02-01"
        if rng.random() < 0.3:
            line["last_sim_replacement_date"] = "2025-01-20"
        lines[lid] = line
    return lines


def gen_telecom_customers(
    rng: random.Random,
    num_customers: int,
    lines: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    customers: Dict[str, Any] = {}
    line_ids = list(lines.keys())
    rng.shuffle(line_ids)
    line_assignments: Dict[str, str] = {}
    first_names = ["John", "Sarah", "Michael", "Emma", "Ava", "Noah", "Liam", "Olivia"]
    last_names = ["Smith", "Johnson", "Lee", "Williams", "Brown", "Garcia", "Kim"]
    for i in range(num_customers):
        cid = f"C{1000 + i}"
        first = _rand_choice(rng, first_names)
        last = _rand_choice(rng, last_names)
        full_name = f"{first} {last}"
        phone_number = _rand_phone(rng, set())
        line_count = max(1, len(line_ids) // num_customers)
        assigned = line_ids[i * line_count : (i + 1) * line_count]
        for lid in assigned:
            line_assignments[lid] = cid
        pm = {
            "method_type": _rand_choice(rng, ["Credit Card", "Debit Card", "PayPal"]),
            "account_number_last_4": str(rng.randint(1000, 9999)),
            "expiration_date": f"{rng.randint(1,12):02d}/{rng.randint(2025,2028)}",
        }
        customers[cid] = {
            "customer_id": cid,
            "full_name": full_name,
            "date_of_birth": "1990-01-01",
            "email": f"{first.lower()}.{last.lower()}@example.com",
            "phone_number": phone_number,
            "account_status": _rand_choice(rng, ["Active", "Active", "Suspended", "Pending Verification"]),
            "created_at": "2025-01-15T10:30:00",
            "last_extension_date": "2025-01-05",
            "goodwill_credit_used_this_year": round(rng.uniform(0, 50), 1),
            "payment_methods": [pm],
            "address": {"street": "123 Main St", "city": "Metropolis", "state": "CA", "zip_code": "90001"},
            "line_ids": assigned,
            "bill_ids": [],
        }
    # Assign any leftover lines
    for lid in line_ids:
        if lid not in line_assignments:
            cid = _rand_choice(rng, list(customers.keys()))
            customers[cid]["line_ids"].append(lid)
            line_assignments[lid] = cid
    # Guarantee each customer has at least one line
    for cid, customer in customers.items():
        if not customer["line_ids"] and line_ids:
            lid = _rand_choice(rng, line_ids)
            customer["line_ids"].append(lid)
            line_assignments[lid] = cid
    return customers, line_assignments


def gen_telecom_bills(
    rng: random.Random,
    num_bills: int,
    customers: Dict[str, Any],
    lines: Dict[str, Any],
    plans: Dict[str, Any],
) -> Dict[str, Any]:
    bills: Dict[str, Any] = {}
    customer_ids = list(customers.keys())
    status_choices = ["Paid", "Issued", "Overdue", "Overdue", "Awaiting Payment"]
    base_date = date(2025, 2, 1)
    for i in range(num_bills):
        bill_id = f"B{1000 + i}"
        cid = _rand_choice(rng, customer_ids)
        customer = customers[cid]
        period_start = base_date + timedelta(days=30 * i)
        period_end = period_start + timedelta(days=27)
        status = _rand_choice(rng, status_choices)
        line_items = []
        total = 0.0
        for lid in customer["line_ids"]:
            plan_id = lines[lid]["plan_id"]
            amount = plans[plan_id]["price_per_month"]
            line_items.append(
                {"description": f"{plans[plan_id]['name']} - Line {lines[lid]['phone_number']}", "amount": amount, "date": str(period_start), "item_type": "Plan Charge"}
            )
            total += amount
        if status == "Overdue":
            total += 10.0
            line_items.append({"description": "Overage", "amount": 10.0, "date": str(period_end), "item_type": "Overage"})
        bill = {
            "bill_id": bill_id,
            "customer_id": cid,
            "period_start": str(period_start),
            "period_end": str(period_end),
            "issue_date": str(period_start),
            "total_due": round(total, 2),
            "due_date": str(period_end + timedelta(days=14)),
            "status": status,
            "line_items": line_items,
        }
        bills[bill_id] = bill
        customer["bill_ids"].append(bill_id)
    return bills


def gen_telecom_device_state(rng: random.Random) -> Dict[str, Any]:
    return {
        "device": {
            "sim_card_status": "active",
            "sim_card_missing": False,
            "airplane_mode": False,
            "network_signal_strength": _rand_choice(rng, ["good", "excellent", "fair"]),
            "network_technology_connected": _rand_choice(rng, ["5G", "4G"]),
            "network_connection_status": "connected",
            "battery_level": rng.randint(40, 95),
            "data_enabled": True,
            "roaming_enabled": False,
            "network_mode_preference": "4g_5g_preferred",
            "wifi_enabled": False,
            "wifi_connected": False,
            "wifi_signal_strength": "none",
            "wifi_calling_enabled": False,
            "wifi_calling_mms_over_wifi": False,
            "data_saver_mode": False,
            "vpn_enabled_setting": False,
            "vpn_connected": False,
            "active_apn_settings": {"apn_name": "internet", "mms_apn": "mms", "mmsc_url": "http://mms.carrier.com/mms/wapenc"},
            "app_statuses": {
                "messaging": {"app_name": "messaging", "permissions": {"sms": True, "storage": True, "phone": True, "network": True}},
                "browser": {"app_name": "browser", "permissions": {"sms": False, "storage": True, "phone": False, "network": True}},
            },
        }
    }


def generate_telecom(out_dir: str, num_customers: int, num_lines: int, num_devices: int, num_bills: int, seed: int) -> None:
    rng = random.Random(seed)
    plans = gen_telecom_plans(rng, max(3, num_customers // 2))
    devices = gen_telecom_devices(rng, num_devices)
    lines = gen_telecom_lines(rng, num_lines, plans, devices)
    customers, line_assignments = gen_telecom_customers(rng, num_customers, lines)
    # ensure lines have owners
    for lid, cid in line_assignments.items():
        if cid in customers and lid not in customers[cid]["line_ids"]:
            customers[cid]["line_ids"].append(lid)
    bills = gen_telecom_bills(rng, num_bills, customers, lines, plans)
    device_state = gen_telecom_device_state(rng)

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "plans.json"), "w") as f:
        json.dump(plans, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "devices.json"), "w") as f:
        json.dump(devices, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "lines.json"), "w") as f:
        json.dump(lines, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "customers.json"), "w") as f:
        json.dump(customers, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "bills.json"), "w") as f:
        json.dump(bills, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "device_state.json"), "w") as f:
        json.dump(device_state, f, indent=2, ensure_ascii=False)
    print(f"Telecom DB written to {out_dir}")


# ---------------- Main ----------------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline", "telecom"], required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--num-users", type=int, default=50)
    parser.add_argument("--num-products", type=int, default=30)
    parser.add_argument("--num-orders", type=int, default=100)
    parser.add_argument("--num-flights", type=int, default=20)
    parser.add_argument("--num-reservations", type=int, default=100)
    parser.add_argument("--num-customers", type=int, default=20)
    parser.add_argument("--num-lines", type=int, default=40)
    parser.add_argument("--num-devices", type=int, default=40)
    parser.add_argument("--num-bills", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.domain == "retail":
        generate_retail(args.out_dir, args.num_users, args.num_products, args.num_orders, args.seed)
    elif args.domain == "airline":
        generate_airline(args.out_dir, args.num_users, args.num_flights, args.num_reservations, args.seed)
    else:
        generate_telecom(args.out_dir, args.num_customers, args.num_lines, args.num_devices, args.num_bills, args.seed)


if __name__ == "__main__":
    main()
