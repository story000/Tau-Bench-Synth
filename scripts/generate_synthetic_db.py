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
from typing import Any, Dict, List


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


# ---------------- Main ----------------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["retail", "airline"], required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--num-users", type=int, default=50)
    parser.add_argument("--num-products", type=int, default=30)
    parser.add_argument("--num-orders", type=int, default=100)
    parser.add_argument("--num-flights", type=int, default=20)
    parser.add_argument("--num-reservations", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.domain == "retail":
        generate_retail(args.out_dir, args.num_users, args.num_products, args.num_orders, args.seed)
    else:
        generate_airline(args.out_dir, args.num_users, args.num_flights, args.num_reservations, args.seed)


if __name__ == "__main__":
    main()
