
"""
Twiggy Genie Remote MCP Server

Run:
    python mcp_server.py

MCP endpoint:
    http://127.0.0.1:8001/mcp

Each tool requires:
    Authorization: Bearer <per-user token>
"""

import os
import uvicorn

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.transport_security import TransportSecuritySettings

from app.db import init_db, user_by_token
from app import service


init_db()


mcp = FastMCP(
    "Twiggy Genie Commerce",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False
    )
)



def uid_from_context(ctx: Context):
    request = ctx.request_context.request

    auth = request.headers.get("authorization", "")

    if not auth.startswith("Bearer "):
        raise ValueError("Missing bearer token")

    token = auth[7:].strip()

    user = user_by_token(token)

    if not user:
        raise ValueError("Invalid bearer token")

    return user["id"]



@mcp.tool()
def search_restaurants(
    cuisine: str | None = None,
    veg: str | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    ctx: Context = None
) -> list:
    """
    Search open restaurants in the authenticated user's city.

    Optional filters:
    cuisine, veg type, maximum dish price, minimum rating.
    """
    user_id = uid_from_context(ctx)

    return service.search_restaurants(
        user_id,
        cuisine,
        veg,
        max_price,
        min_rating
    )



@mcp.tool()
def get_menu(
    restaurant_id: str,
    ctx: Context = None
) -> dict:
    """Get the menu of a restaurant in the user's city."""

    user_id = uid_from_context(ctx)

    return service.get_menu(
        user_id,
        restaurant_id
    )



@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    ctx: Context = None
) -> dict:
    """Add a dish to the authenticated user's cart."""

    user_id = uid_from_context(ctx)

    return service.add_to_cart(
        user_id,
        dish_id,
        quantity
    )



@mcp.tool()
def view_cart(
    ctx: Context = None
) -> dict:
    """View the authenticated user's shopping cart."""

    user_id = uid_from_context(ctx)

    return service.cart(user_id)


@mcp.tool()
def preview_order(
    ctx: Context = None
) -> dict:
    """
    Validate the cart and create a five-minute
    single-use order confirmation ID.

    This tool does not place an order.
    """

    user_id = uid_from_context(ctx)

    return service.preview_order(user_id)



@mcp.tool()
def place_order(
    confirmation_id: str,
    ctx: Context = None
) -> dict:
    """
    Place an order using a valid confirmation ID.
    Requires explicit user confirmation.
    """

    user_id = uid_from_context(ctx)

    return service.place_order(
        user_id,
        confirmation_id
    )



@mcp.tool()
def track_order(
    order_id: str,
    ctx: Context = None
) -> dict:
    """Track an order belonging to the authenticated user."""

    user_id = uid_from_context(ctx)

    return service.track_order(
        user_id,
        order_id
    )



@mcp.tool()
def cancel_order(
    order_id: str,
    ctx: Context = None
) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    user_id = uid_from_context(ctx)

    return service.cancel_order(
        user_id,
        order_id
    )



app = mcp.streamable_http_app()



if __name__ == "__main__":

    print("Starting Twiggy Genie MCP Server...")

    uvicorn.run(
        app,
        host=os.getenv("MCP_HOST", "127.0.0.1"),
        port=int(os.getenv("MCP_PORT", "8001"))
    )
