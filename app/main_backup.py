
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
    update_profile
)
from . import service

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




@app.get("/api/menu/{restaurant_id}")
def menu(restaurant_id: str, u=Depends(current_user)):

    try:
        return service.get_menu(u["id"], restaurant_id)

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )




@app.get("/api/cart")
def get_cart(u=Depends(current_user)):
    return service.cart(u["id"])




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



@app.post("/api/orders/preview")
def preview(u=Depends(current_user)):

    try:
        return service.preview_order(u["id"])

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )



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




def agent_reply(uid, message):

    m = message.lower()
    trace = []

    u = service.get_user(uid)

    # Track latest order
    if any(
        x in m
        for x in ["track", "where is my order", "order status"]
    ):

        from .db import connect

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
                f"Your order {result['order_id']} "
                f"is {result['status']}. "
                f"Estimated time: {result['eta_minutes']} minutes."
            ),
            "trace": trace
        }

    # View cart
    if "cart" in m or "basket" in m:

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

    
    if any(
        k in m
        for k in [
            "order",
            "get me",
            "i want",
            "find",
            "suggest",
            "recommend",
            "food",
            "lunch",
            "dinner"
        ]
    ):

        chosen = results[0]

        menu = service.get_menu(
            uid,
            chosen["id"]
        )

        trace.append({
            "tool": "get_menu",
            "result": {
                "restaurant": menu["restaurant"],
                "dish_count": len(menu["dishes"])
            }
        })

        dishes = [
            d for d in menu["dishes"]
            if service._allowed(d, u)
            and (
                not budget
                or d["price"] <= int(budget.group(1))
            )
        ]

        if "spicy" in m:
            dishes = [
                d for d in dishes
                if d["spice_level"] >= 3
            ]

        if "jain" in m:
            dishes = [
                d for d in dishes
                if d["jain_friendly"]
            ]

        if not dishes:
            return {
                "reply": (
                    "I found a restaurant, but no dish satisfies "
                    "your dietary, allergen and budget rules."
                ),
                "trace": trace
            }

        d = sorted(
            dishes,
            key=lambda x: (-x["rating"], x["price"])
        )[0]

        service.add_to_cart(
            uid,
            d["id"],
            1
        )

        current = service.cart(uid)

        trace.append({
            "tool": "add_to_cart",
            "result": current
        })

        return {
            "reply": (
                f"I added {d['name']} from {chosen['name']} "
                f"to your cart for ₹{d['price']}. "
                f"Your cart total is ₹{current['total']}. "
                "Say 'show cart' to review it."
            ),
            "cart": current,
            "trace": trace
        }

    return {
        "reply": (
            f"I found {len(results)} open restaurant(s) "
            f"in {u['city']}. Tell me a cuisine, dish, or budget "
            "to narrow the choices."
        ),
        "restaurants": results[:8],
        "trace": trace
    }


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




app.mount(
    "/",
    StaticFiles(
        directory=str(service.ROOT / "web"),
        html=True
    ),
    name="web"
)
