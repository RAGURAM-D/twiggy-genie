import json
import time
import uuid
from database import get_conn

ALLOWED_DIETS = {
    "veg": {"veg", "jain"},
    "jain": {"jain"},
    "nonveg": {"veg", "jain", "nonveg", "egg"},
    "egg": {"veg", "jain", "egg"},
}

ORDER_LIFECYCLE = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]


def get_or_create_user(name="Guest", diet="veg", allergens=None, budget=500, address="Bengaluru"):
    allergens = [a.lower().strip() for a in (allergens or [])]
    token = f"twg_{uuid.uuid4().hex}"
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO users (token, name, address, diet, allergens, budget)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (token, name, address, diet.lower(), json.dumps(allergens), int(budget)),
    )
    user_id = cur.lastrowid
    conn.commit()
    conn.close()
    return {"id": user_id, "token": token, "name": name, "diet": diet, "allergens": allergens, "budget": budget}


def get_user_by_token(token: str):
    if not token:
        return None
    token = token.replace("Bearer ", "").strip()
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    conn.close()
    if not row:
        return None
    u = dict(row)
    u["allergens"] = json.loads(u["allergens"] or "[]")
    return u


def _compute_eta(prep_time_min, distance_km):
    return int(prep_time_min) + int(round(float(distance_km) * 4))


def search_restaurants(cuisine=None, city=None, veg_only=False, max_eta=None, min_rating=None, open_only=True):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM restaurants").fetchall()
    conn.close()

    results = []
    for r in rows:
        item = dict(r)
        if open_only and not item["is_open"]:
            continue
        if cuisine and cuisine.lower() not in (item["cuisine"] or "").lower():
            continue
        if city and city.lower() not in (item["city"] or "").lower():
            continue
        if min_rating is not None and item["rating"] < float(min_rating):
            continue
        eta = _compute_eta(item["prep_time_min"], item["distance_km"])
        if max_eta is not None and eta > int(max_eta):
            continue
        item["eta_min"] = eta
        item["is_open"] = bool(item["is_open"])
        results.append(item)

    results.sort(key=lambda x: (-x["rating"], x["eta_min"]))
    return results[:15]


def get_menu(restaurant_id: str, user: dict = None, veg_only: bool = False, max_price: float = None):
    conn = get_conn()
    rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (str(restaurant_id),)).fetchone()
    if not rest:
        conn.close()
        return {"error": f"Restaurant '{restaurant_id}' not found."}
    dishes = conn.execute("SELECT * FROM dishes WHERE restaurant_id = ?", (str(restaurant_id),)).fetchall()
    conn.close()

    user_allergens = set(user["allergens"]) if user else set()
    user_diet = user["diet"].lower() if user else "nonveg"
    allowed = ALLOWED_DIETS.get(user_diet, {"veg", "jain", "nonveg", "egg"})

    safe_dishes = []
    for d in dishes:
        item = dict(d)
        item["allergens"] = json.loads(item["allergens"] or "[]")
        item["available"] = bool(item["available"])
        if not item["available"]:
            continue
        if veg_only and item["diet"].lower() not in {"veg", "jain"}:
            continue
        if max_price is not None and item["price"] > float(max_price):
            continue
        item["safe_for_user"] = (
            item["diet"].lower() in allowed
            and len(set(item["allergens"]) & user_allergens) == 0
        )
        safe_dishes.append(item)

    return {
        "restaurant": {
            "id": rest["id"],
            "name": rest["name"],
            "cuisine": rest["cuisine"],
            "is_open": bool(rest["is_open"]),
            "rating": rest["rating"],
            "eta_min": _compute_eta(rest["prep_time_min"], rest["distance_km"]),
        },
        "dishes": safe_dishes[:30],
    }


def add_to_cart(user: dict, dish_id: str, quantity: int = 1):
    if quantity <= 0:
        return {"error": "Quantity must be at least 1."}

    conn = get_conn()
    dish = conn.execute("SELECT * FROM dishes WHERE id = ?", (str(dish_id),)).fetchone()
    if not dish:
        conn.close()
        return {"error": f"Dish '{dish_id}' not found."}
    if not dish["available"]:
        conn.close()
        return {"error": f"'{dish['name']}' is currently unavailable."}

    rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (dish["restaurant_id"],)).fetchone()
    if not rest or not rest["is_open"]:
        conn.close()
        return {"error": "Restaurant is currently closed and cannot accept orders."}

    # HARD GUARDRAIL 1: Diet check
    allowed = ALLOWED_DIETS.get(user["diet"].lower(), {"veg", "jain", "nonveg", "egg"})
    if dish["diet"].lower() not in allowed:
        conn.close()
        return {
            "error": f"GUARDRAIL_DIET: '{dish['name']}' is '{dish['diet']}', which violates your '{user['diet']}' diet preference."
        }

    # HARD GUARDRAIL 2: Allergen check
    dish_allergens = set(json.loads(dish["allergens"] or "[]"))
    user_allergens = set(user["allergens"])
    conflict = dish_allergens & user_allergens
    if conflict:
        conn.close()
        return {
            "error": f"GUARDRAIL_ALLERGEN: '{dish['name']}' contains {sorted(list(conflict))}, which is in your allergen list."
        }

    existing = conn.execute(
        "SELECT id, quantity FROM cart_items WHERE user_id = ? AND dish_id = ?",
        (user["id"], str(dish_id)),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (existing["quantity"] + quantity, existing["id"]),
        )
    else:
        conn.execute(
            "INSERT INTO cart_items (user_id, dish_id, restaurant_id, quantity) VALUES (?, ?, ?, ?)",
            (user["id"], str(dish_id), dish["restaurant_id"], quantity),
        )
    conn.commit()
    conn.close()
    return view_cart(user)


def view_cart(user: dict):
    conn = get_conn()
    rows = conn.execute(
        """SELECT c.dish_id, c.restaurant_id, c.quantity, d.name, d.price, d.diet, d.allergens, r.name as restaurant_name
        FROM cart_items c
        JOIN dishes d ON c.dish_id = d.id
        JOIN restaurants r ON c.restaurant_id = r.id
        WHERE c.user_id = ?""",
        (user["id"],),
    ).fetchall()
    conn.close()

    items = []
    total = 0.0
    for r in rows:
        sub = float(r["price"]) * int(r["quantity"])
        total += sub
        items.append({
            "dish_id": r["dish_id"],
            "name": r["name"],
            "restaurant_id": r["restaurant_id"],
            "restaurant_name": r["restaurant_name"],
            "quantity": r["quantity"],
            "unit_price": r["price"],
            "subtotal": round(sub, 2),
        })
    return {"items": items, "total_amount": round(total, 2), "user_budget": user["budget"]}


def preview_order(user: dict):
    cart = view_cart(user)
    if not cart["items"]:
        return {"error": "Your cart is empty. Add items before previewing an order."}

    total = cart["total_amount"]
    conf_id = f"conf_{uuid.uuid4().hex[:12]}"
    expires_at = time.time() + 300  # valid for 5 minutes

    conn = get_conn()
    conn.execute(
        "INSERT INTO confirmations (confirmation_id, user_id, total_amount, expires_at, used) VALUES (?, ?, ?, ?, 0)",
        (conf_id, user["id"], total, expires_at),
    )
    conn.commit()
    conn.close()

    return {
        "confirmation_id": conf_id,
        "expires_in_sec": 300,
        "items": cart["items"],
        "total_amount": total,
        "requires_extra_confirmation": total > 2000,
        "message": (
            "Total exceeds ₹2,000. Please explicitly confirm before placing the order."
            if total > 2000
            else "Order preview ready. Pass this confirmation_id to place_order to confirm."
        ),
    }


def place_order(user: dict, confirmation_id: str):
    if not confirmation_id:
        return {"error": "confirmation_id from preview_order is required."}

    conn = get_conn()
    conf = conn.execute(
        "SELECT * FROM confirmations WHERE confirmation_id = ? AND user_id = ?",
        (confirmation_id, user["id"]),
    ).fetchone()
    if not conf:
        conn.close()
        return {"error": "Invalid confirmation_id."}
    if conf["used"]:
        conn.close()
        return {"error": "confirmation_id has already been used."}
    if time.time() > conf["expires_at"]:
        conn.close()
        return {"error": "confirmation_id has expired. Call preview_order again."}

    cart = view_cart(user)
    if not cart["items"]:
        conn.close()
        return {"error": "Cart is empty."}

    order_id = f"ORD_{uuid.uuid4().hex[:8].upper()}"
    rest_id = cart["items"][0]["restaurant_id"]
    now = time.time()

    conn.execute(
        """INSERT INTO orders (id, user_id, restaurant_id, items_json, total_amount, status, created_at)
        VALUES (?, ?, ?, ?, ?, 'PLACED', ?)""",
        (order_id, user["id"], rest_id, json.dumps(cart["items"]), cart["total_amount"], now),
    )
    conn.execute("UPDATE confirmations SET used = 1 WHERE confirmation_id = ?", (confirmation_id,))
    conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
    conn.commit()
    conn.close()

    return {
        "order_id": order_id,
        "status": "PLACED",
        "total_amount": cart["total_amount"],
        "items": cart["items"],
    }


def track_order(user: dict, order_id: str):
    conn = get_conn()
    order = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?",
        (order_id, user["id"]),
    ).fetchone()
    if not order:
        conn.close()
        return {"error": f"Order '{order_id}' not found."}

    status = order["status"]
    if status != "CANCELLED":
        elapsed = time.time() - order["created_at"]
        step = min(int(elapsed // 15), len(ORDER_LIFECYCLE) - 1)
        status = ORDER_LIFECYCLE[step]
        if status != order["status"]:
            conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
            conn.commit()
    conn.close()

    return {
        "order_id": order["id"],
        "status": status,
        "total_amount": order["total_amount"],
        "items": json.loads(order["items_json"]),
    }


def cancel_order(user: dict, order_id: str):
    conn = get_conn()
    order = conn.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?",
        (order_id, user["id"]),
    ).fetchone()
    if not order:
        conn.close()
        return {"error": f"Order '{order_id}' not found."}
    if order["status"] in ("OUT_FOR_DELIVERY", "DELIVERED"):
        conn.close()
        return {"error": f"Cannot cancel order in status '{order['status']}'."}
    conn.execute("UPDATE orders SET status = 'CANCELLED' WHERE id = ?", (order_id,))
    conn.commit()
    conn.close()
    return {"order_id": order_id, "status": "CANCELLED"}
