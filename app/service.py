
import json
import math
import uuid
import secrets

from pathlib import Path
from datetime import datetime, timedelta, timezone

from .db import connect, ROOT




RESTAURANTS = json.loads(
    (ROOT / "data/restaurants.json").read_text(encoding="utf-8")
)

DISHES = json.loads(
    (ROOT / "data/dishes.json").read_text(encoding="utf-8")
)

R = {x["id"]: x for x in RESTAURANTS}
D = {x["id"]: x for x in DISHES}



def get_user(uid):
    c = connect()
    try:
        x = c.execute(
            "SELECT * FROM users WHERE id=?",
            (uid,)
        ).fetchone()

        if not x:
            raise ValueError("User not found")

        return dict(x)
    finally:
        c.close()




def distance_km(a, b):
    lat1 = math.radians(a["lat"])
    lon1 = math.radians(a["lng"])

    lat2 = math.radians(b["lat"])
    lon2 = math.radians(b["lng"])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 6371 * 2 * math.asin(math.sqrt(h))


def eta_for(restaurant, user):
   
    return 15



def search_restaurants(
    uid,
    cuisine=None,
    veg=None,
    max_price=None,
    min_rating=None,
    open_only=True
):
    u = get_user(uid)
    out = []

    for r in RESTAURANTS:

        if r["city"].lower() != u["city"].lower():
            continue

        if open_only and not r["is_open"]:
            continue

        if cuisine and cuisine.lower() not in r["cuisine"].lower():
            continue

        if min_rating and r["rating"] < float(min_rating):
            continue

        menu = [
            d for d in DISHES
            if d["restaurant_id"] == r["id"]
        ]

        if veg:
            menu = [
                d for d in menu
                if d["veg_type"] == veg
            ]

        if max_price is not None:
            menu = [
                d for d in menu
                if d["price"] <= float(max_price)
            ]

        if not menu:
            continue

        out.append({
            k: r[k]
            for k in [
                "id",
                "name",
                "city",
                "cuisine",
                "rating",
                "open_hours",
                "is_open",
                "price_band"
            ]
        })

    return out




def get_menu(uid, restaurant_id):
    u = get_user(uid)
    r = R.get(restaurant_id)

    if not r or r["city"].lower() != u["city"].lower():
        raise ValueError("Restaurant not found in your city")

    return {
        "restaurant": {
            k: r[k]
            for k in [
                "id",
                "name",
                "city",
                "cuisine",
                "rating",
                "open_hours",
                "is_open"
            ]
        },
        "dishes": [
            d for d in DISHES
            if d["restaurant_id"] == restaurant_id
        ]
    }




def _allowed(d, u):
    diet = u["diet"]

    if diet == "veg" and d["veg_type"] != "veg":
        return False

    if diet == "nonveg" and d["veg_type"] not in ("veg", "nonveg"):
        return False

    if diet == "jain" and not d["jain_friendly"]:
        return False

    allergens = set(json.loads(u["allergens"]))

    if allergens.intersection(set(d["allergens"])):
        return False

    return True



def cart(uid):
    c = connect()

    try:
        rows = c.execute(
            "SELECT dish_id, quantity FROM carts WHERE user_id=?",
            (uid,)
        ).fetchall()

        items = []

        for row in rows:
            d = D.get(row["dish_id"])

            if d:
                r = R[d["restaurant_id"]]

                items.append({
                    "dish_id": d["id"],
                    "name": d["name"],
                    "restaurant_id": r["id"],
                    "restaurant": r["name"],
                    "quantity": row["quantity"],
                    "unit_price": d["price"],
                    "line_total": d["price"] * row["quantity"],
                    "allergens": d["allergens"],
                    "veg_type": d["veg_type"]
                })

        return {
            "items": items,
            "total": sum(x["line_total"] for x in items)
        }

    finally:
        c.close()



def add_to_cart(uid, dish_id, quantity=1):

    if dish_id not in D:
        raise ValueError("Unknown dish id")

    if not isinstance(quantity, int) or quantity < 1 or quantity > 50:
        raise ValueError("Quantity must be 1 to 50")

    d = D[dish_id]
    r = R[d["restaurant_id"]]
    u = get_user(uid)

    if not r["is_open"]:
        raise ValueError("This restaurant is closed and cannot accept orders")

    if r["city"].lower() != u["city"].lower():
        raise ValueError("Restaurant is not in your city")

    if not _allowed(d, u):
        raise ValueError(
            "This dish violates your dietary profile or allergen restrictions"
        )

    c = connect()

    try:
        old = c.execute(
            "SELECT quantity FROM carts WHERE user_id=? AND dish_id=?",
            (uid, dish_id)
        ).fetchone()

        newq = (old["quantity"] if old else 0) + quantity

        if newq > 50:
            raise ValueError("Maximum cart quantity is 50")

        c.execute(
            """
            INSERT INTO carts(user_id, dish_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, dish_id)
            DO UPDATE SET quantity=excluded.quantity
            """,
            (uid, dish_id, newq)
        )

        c.commit()

    finally:
        c.close()

    return cart(uid)



def remove_from_cart(uid, dish_id):

    if dish_id not in D:
        raise ValueError("Unknown dish id")

    c = connect()

    try:
        result = c.execute(
            "DELETE FROM carts WHERE user_id=? AND dish_id=?",
            (uid, dish_id)
        )

        c.commit()

        if result.rowcount == 0:
            raise ValueError("This dish is not in your cart")

    finally:
        c.close()

    return cart(uid)




def preview_order(uid):
    u = get_user(uid)
    current = cart(uid)

    if not current["items"]:
        raise ValueError("Your cart is empty")

    for item in current["items"]:

        if item["restaurant_id"] not in R:
            raise ValueError("Restaurant not found")

        if not R[item["restaurant_id"]]["is_open"]:
            raise ValueError("A restaurant in your cart is closed")

        if not _allowed(D[item["dish_id"]], u):
            raise ValueError("Cart contains a dish that violates your profile")

    if current["total"] > 2000:
        raise ValueError(
            "Cart total exceeds ₹2,000. Please reduce your cart total."
        )

    if current["total"] > float(u["default_budget"]):
        raise ValueError(
            f"Cart total ₹{current['total']} exceeds your "
            f"default budget ₹{u['default_budget']}."
        )

    cid = secrets.token_urlsafe(24)

    expiry = (
        datetime.now(timezone.utc) + timedelta(minutes=5)
    ).isoformat()

    c = connect()

    try:
        c.execute(
            """
            INSERT INTO confirmations
            (id, user_id, cart_json, total, expires_at, used)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (
                cid,
                uid,
                json.dumps(current),
                current["total"],
                expiry
            )
        )

        c.commit()

    finally:
        c.close()

    return {
        "confirmation_id": cid,
        "expires_at": expiry,
        "cart": current,
        "message": (
            "Review the cart. No order has been placed. "
            "Call place_order only after explicit user confirmation."
        )
    }




def place_order(uid, confirmation_id):

    c = connect()

    try:
        row = c.execute(
            "SELECT * FROM confirmations WHERE id=? AND user_id=?",
            (confirmation_id, uid)
        ).fetchone()

        if not row:
            raise ValueError("Invalid confirmation id")

        if row["used"]:
            raise ValueError("Confirmation id has already been used")

        if (
            datetime.fromisoformat(row["expires_at"])
            < datetime.now(timezone.utc)
        ):
            raise ValueError("Confirmation expired. Preview the order again.")

        current = json.loads(row["cart_json"])
        live = cart(uid)

        if live != current:
            raise ValueError("Cart changed after preview. Preview again.")

        order_id = "ORD-" + uuid.uuid4().hex[:10].upper()

        user = get_user(uid)

        eta = max(
            (
                D[x["dish_id"]]["prep_minutes"]
                + eta_for(R[x["restaurant_id"]], user)
                for x in current["items"]
            ),
            default=20
        )

        c.execute(
            "UPDATE confirmations SET used=1 WHERE id=?",
            (confirmation_id,)
        )

        c.execute(
            """
            INSERT INTO orders
            (id, user_id, items, total, status, created_at, eta_minutes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                uid,
                json.dumps(current["items"]),
                current["total"],
                "PLACED",
                datetime.now(timezone.utc).isoformat(),
                eta
            )
        )

        c.execute(
            "DELETE FROM carts WHERE user_id=?",
            (uid,)
        )

        c.commit()

        return {
            "order_id": order_id,
            "status": "PLACED",
            "total": current["total"],
            "eta_minutes": eta,
            "message": "Order placed successfully in the local simulator."
        }

    except Exception:
        c.rollback()
        raise

    finally:
        c.close()




def track_order(uid, order_id):

    c = connect()

    try:
        row = c.execute(
            "SELECT * FROM orders WHERE id=? AND user_id=?",
            (order_id, uid)
        ).fetchone()

        if not row:
            raise ValueError("Order not found for this user")

        return {
            "order_id": row["id"],
            "status": row["status"],
            "total": row["total"],
            "eta_minutes": row["eta_minutes"],
            "created_at": row["created_at"],
            "items": json.loads(row["items"])
        }

    finally:
        c.close()



def cancel_order(uid, order_id):

    c = connect()

    try:
        row = c.execute(
            "SELECT * FROM orders WHERE id=? AND user_id=?",
            (uid, order_id)
        ).fetchone()

        if not row:
            raise ValueError("Order not found")

        if row["status"] not in ("PLACED", "ACCEPTED"):
            raise ValueError("This order can no longer be cancelled")

        c.execute(
            "UPDATE orders SET status='CANCELLED' WHERE id=?",
            (order_id,)
        )

        c.commit()

    finally:
        c.close()

    return track_order(uid, order_id)



def simulate_statuses():

    c = connect()

    try:
        for old, new in [
            ("PLACED", "ACCEPTED"),
            ("ACCEPTED", "PREPARING"),
            ("PREPARING", "OUT_FOR_DELIVERY"),
            ("OUT_FOR_DELIVERY", "DELIVERED")
        ]:

            c.execute(
                """
                UPDATE orders
                SET status=?
                WHERE status=? AND created_at < ?
                """,
                (
                    new,
                    old,
                    (
                        datetime.now(timezone.utc)
                        - timedelta(minutes=5)
                    ).isoformat()
                )
            )

        c.commit()

    finally:
        c.close()
