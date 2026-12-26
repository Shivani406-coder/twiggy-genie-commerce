
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import (
    init_db,
    create_user,
    login,
    public_user,
    user_by_token,
    update_profile,
    connect
)
from . import service


# --------------------------------------------------
# APPLICATION STARTUP
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Twiggy Genie",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def current_user(
    authorization: str | None = Header(default=None)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Send Authorization: Bearer <token>"
        )

    u = user_by_token(authorization[7:])

    if not u:
        raise HTTPException(
            status_code=401,
            detail="Invalid bearer token"
        )

    return u


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class Register(BaseModel):
    email: str
    password: str = Field(min_length=8)
    full_name: str
    address: str
    city: str
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: float = 500


class Login(BaseModel):
    email: str
    password: str


class Profile(BaseModel):
    full_name: str
    address: str
    city: str
    diet: str
    allergens: list[str]
    default_budget: float


class AddItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class OrderConfirm(BaseModel):
    confirmation_id: str


class Chat(BaseModel):
    message: str


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "ok": True,
        "service": "Twiggy Genie",
        "dataset": {
            "restaurants": len(service.RESTAURANTS),
            "dishes": len(service.DISHES)
        }
    }


# --------------------------------------------------
# REGISTER
# --------------------------------------------------

@app.post("/api/auth/register")
def register(x: Register):

    if x.diet not in ("veg", "nonveg", "jain"):
        raise HTTPException(
            status_code=400,
            detail="diet must be veg, nonveg or jain"
        )

    try:
        u = create_user(x.model_dump())

        return {
            "token": u["token"],
            "user": public_user(u)
        }

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not register. Email may already exist."
        )


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.post("/api/auth/login")
def signin(x: Login):

    u = login(x.email, x.password)

    if not u:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    return {
        "token": u["token"],
        "user": public_user(u)
    }


# --------------------------------------------------
# USER PROFILE
# --------------------------------------------------

@app.get("/api/me")
def me(u=Depends(current_user)):
    return public_user(u)


@app.put("/api/me")
def profile(x: Profile, u=Depends(current_user)):

    if x.diet not in ("veg", "nonveg", "jain"):
        raise HTTPException(
            status_code=400,
            detail="Invalid diet"
        )

    return public_user(
        update_profile(u["id"], x.model_dump())
    )


# --------------------------------------------------
# RESTAURANTS
# --------------------------------------------------

@app.get("/api/restaurants")
def restaurants(
    cuisine: str | None = None,
    veg: str | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    u=Depends(current_user)
):
    return service.search_restaurants(
        u["id"],
        cuisine,
        veg,
        max_price,
        min_rating
    )


# --------------------------------------------------
# MENU
# --------------------------------------------------

@app.get("/api/menu/{restaurant_id}")
def menu(restaurant_id: str, u=Depends(current_user)):

    try:
        return service.get_menu(u["id"], restaurant_id)

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )


# --------------------------------------------------
# CART - VIEW
# --------------------------------------------------

@app.get("/api/cart")
def get_cart(u=Depends(current_user)):
    return service.cart(u["id"])


# --------------------------------------------------
# CART - ADD ITEM
# --------------------------------------------------

@app.post("/api/cart/items")
def add_item(
    x: AddItem,
    u=Depends(current_user)
):

    try:
        return service.add_to_cart(
            u["id"],
            x.dish_id,
            x.quantity
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# --------------------------------------------------
# CART - DELETE ITEM
# --------------------------------------------------

@app.delete("/api/cart/items/{dish_id}")
def remove_item(
    dish_id: str,
    u=Depends(current_user)
):

    try:
        return service.remove_from_cart(
            u["id"],
            dish_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# --------------------------------------------------
# ORDER PREVIEW
# --------------------------------------------------

@app.post("/api/orders/preview")
def preview(u=Depends(current_user)):

    try:
        return service.preview_order(u["id"])

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# --------------------------------------------------
# PLACE ORDER
# --------------------------------------------------

@app.post("/api/orders/place")
def place(
    x: OrderConfirm,
    u=Depends(current_user)
):

    try:
        return service.place_order(
            u["id"],
            x.confirmation_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# --------------------------------------------------
# TRACK ORDER
# --------------------------------------------------

@app.get("/api/orders/{order_id}")
def track(
    order_id: str,
    u=Depends(current_user)
):

    try:
        return service.track_order(
            u["id"],
            order_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )


# --------------------------------------------------
# CANCEL ORDER
# --------------------------------------------------

@app.post("/api/orders/{order_id}/cancel")
def cancel(
    order_id: str,
    u=Depends(current_user)
):

    try:
        return service.cancel_order(
            u["id"],
            order_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# --------------------------------------------------
# AI CHAT ASSISTANT
# --------------------------------------------------

def agent_reply(uid, message):

    m = message.lower().strip()
    trace = []
    u = service.get_user(uid)

    # 1. Detect explicit add-to-cart requests.

    add_intent = bool(
        re.search(r"\badd\b.*\bto\s+(?:the\s+)?cart\b", m)
    ) or any(
        phrase in m
        for phrase in [
            "add it",
            "add this",
            "put in cart",
            "add item"
        ]
    )

    # 2. Preview order BEFORE restaurant search.

    if any(x in m for x in [
        "preview my order",
        "preview order",
        "order preview",
        "review my order"
    ]):

        result = service.preview_order(uid)

        trace.append({
            "tool": "preview_order",
            "result": result
        })

        cart_data = result["cart"]

        lines = ["Here is your order preview:"]

        for item in cart_data["items"]:
            lines.append(
                f"{item['name']} x {item['quantity']} "
                f"— ₹{item['line_total']}"
            )

        lines.append(f"Total: ₹{cart_data['total']}")
        lines.append("")
        lines.append(
            "Your order has NOT been placed yet. "
            "Please confirm separately to place it."
        )

        return {
            "reply": "\n".join(lines),
            "preview": result,
            "trace": trace
        }

    # 3. Track latest order.

    if any(x in m for x in [
        "track",
        "where is my order",
        "order status"
    ]):

        c = connect()

        try:
            row = c.execute(
                """
                SELECT id FROM orders
                WHERE user_id=?
                ORDER BY created_at DESC LIMIT 1
                """,
                (uid,)
            ).fetchone()
        finally:
            c.close()

        if not row:
            return {
                "reply": "You do not have an order yet.",
                "trace": trace
            }

        result = service.track_order(uid, row["id"])

        trace.append({
            "tool": "track_order",
            "result": result
        })

        return {
            "reply": (
                f"Your order {result['order_id']} is "
                f"{result['status']}. Estimated time: "
                f"{result['eta_minutes']} minutes."
            ),
            "trace": trace
        }

    # 4. View cart, unless the user is adding an item.

    if ("cart" in m or "basket" in m) and not add_intent:

        result = service.cart(uid)

        trace.append({
            "tool": "view_cart",
            "result": result
        })

        return {
            "reply": (
                f"Your cart has {len(result['items'])} item(s), "
                f"total ₹{result['total']}."
            ),
            "cart": result,
            "trace": trace
        }

    # 5. Detect filters.

    cuisine = next(
        (
            x for x in [
                "south indian",
                "north indian",
                "chinese",
                "biryani",
                "seafood",
                "street food",
                "healthy",
                "desserts"
            ]
            if x in m
        ),
        None
    )

    budget = re.search(
        r"(?:under|below|within)\s*₹?\s*(\d+)",
        m
    )

    veg = (
        "veg"
        if ("vegetarian" in m or "veg" in m)
        and "nonveg" not in m
        else None
    )

    results = service.search_restaurants(
        uid,
        cuisine,
        veg,
        float(budget.group(1)) if budget else None
    )

    trace.append({
        "tool": "search_restaurants",
        "result": results[:8]
    })

    if not results:
        return {
            "reply": (
                "I couldn't find an open restaurant matching "
                "those filters in your profile city."
            ),
            "trace": trace
        }

    # 6. Extract requested dish name.

    requested_text = m

    if add_intent:
        match = re.search(
            r"\badd\b(.*?)\bto\s+(?:the\s+)?cart\b",
            m
        )

        if match:
            requested_text = match.group(1).strip()

    stop_words = {
        "add", "to", "cart", "the", "a", "an",
        "please", "i", "want", "get", "me",
        "find", "show", "suggest", "recommend",
        "food", "order", "one", "some"
    }

    requested_words = set(
        re.findall(r"[a-z]+", requested_text)
    )

    requested_words -= stop_words

    # 7. Search menus.

    candidates = []

    for restaurant in results:

        menu_data = service.get_menu(
            uid,
            restaurant["id"]
        )

        trace.append({
            "tool": "get_menu",
            "restaurant": restaurant["name"],
            "dish_count": len(menu_data["dishes"])
        })

        restaurant_words = set(
            re.findall(
                r"[a-z]+",
                restaurant["name"].lower()
            )
        )

        dish_request_words = requested_words - restaurant_words

        for dish in menu_data["dishes"]:

            if not service._allowed(dish, u):
                continue

            if budget and dish["price"] > int(budget.group(1)):
                continue

            if "spicy" in m and dish["spice_level"] < 3:
                continue

            if "jain" in m and not dish["jain_friendly"]:
                continue

            dish_words = set(
                re.findall(
                    r"[a-z]+",
                    dish["name"].lower()
                )
            )

            matched = dish_request_words & dish_words

            candidates.append({
                "dish": dish,
                "restaurant": restaurant,
                "matched": len(matched),
                "matched_words": matched
            })

    if not candidates:
        return {
            "reply": (
                "I couldn't find a dish matching your request "
                "that satisfies your dietary, allergen and budget rules."
            ),
            "trace": trace
        }

    # 8. Add item only when explicitly requested.

    if add_intent:

        if not requested_words:
            return {
                "reply": "Please tell me the dish name you want to add.",
                "trace": trace
            }

        candidates.sort(
            key=lambda x: (
                -x["matched"],
                -x["dish"]["rating"],
                x["dish"]["price"]
            )
        )

        best = candidates[0]

        if best["matched"] == 0:
            return {
                "reply": (
                    "I couldn't identify that exact dish. "
                    "Please check the dish name and try again."
                ),
                "trace": trace
            }

        tied = [
            x for x in candidates
            if x["matched"] == best["matched"]
            and x["dish"]["name"].lower()
            == best["dish"]["name"].lower()
            and x["restaurant"]["name"]
            != best["restaurant"]["name"]
        ]

        if tied:

            choices = [
                f"{x['dish']['name']} — {x['restaurant']['name']}"
                for x in [best] + tied
            ]

            return {
                "reply": (
                    "I found this dish at more than one restaurant. "
                    "Please specify which one: "
                    + "; ".join(choices)
                ),
                "trace": trace
            }

        current = service.add_to_cart(
            uid,
            best["dish"]["id"],
            1
        )

        trace.append({
            "tool": "add_to_cart",
            "result": current
        })

        return {
            "reply": (
                f"I added {best['dish']['name']} from "
                f"{best['restaurant']['name']} to your cart "
                f"for ₹{best['dish']['price']}. "
                f"Your cart total is ₹{current['total']}."
            ),
            "cart": current,
            "trace": trace
        }

    # 9. Recommendations do NOT add anything to cart.

    candidates.sort(
        key=lambda x: (
            -x["matched"],
            -x["dish"]["rating"],
            x["dish"]["price"]
        )
    )

    top = candidates[:5]

    lines = ["Here are some matching dishes:"]

    for item in top:

        dish = item["dish"]
        restaurant = item["restaurant"]

        lines.append(
            f"{dish['name']} — {restaurant['name']} "
            f"— ₹{dish['price']} "
            f"(Rating: {dish['rating']})"
        )

    lines.append("")
    lines.append(
        "To add one, type: Add [dish name] to cart."
    )

    return {
        "reply": "\n".join(lines),
        "recommendations": top,
        "trace": trace
    }


# --------------------------------------------------
# CHAT API
# --------------------------------------------------

@app.post("/api/chat")
def chat(
    x: Chat,
    u=Depends(current_user)
):

    try:
        return agent_reply(
            u["id"],
            x.message
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


# --------------------------------------------------
# SERVE WEBSITE
# --------------------------------------------------

app.mount(
    "/",
    StaticFiles(
        directory=str(service.ROOT / "web"),
        html=True
    ),
    name="web"
)
