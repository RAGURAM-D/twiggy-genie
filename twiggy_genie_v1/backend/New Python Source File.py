from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import Context
import service

mcp = FastMCP("Twiggy Genie MCP Server")


def _extract_user(ctx: Context):
    """Extract Bearer token from HTTP Authorization header."""
    headers = {}
    if ctx and ctx.request_context and ctx.request_context.request:
        headers = ctx.request_context.request.headers
    auth = headers.get("authorization") or headers.get("Authorization")
    user = service.get_user_by_token(auth)
    return user


@mcp.tool()
def search_restaurants(
    cuisine: str = None,
    city: str = None,
    veg_only: bool = False,
    max_eta: int = None,
    min_rating: float = None,
):
    """Search open restaurants with optional cuisine, city, rating, and ETA filters."""
    return service.search_restaurants(
        cuisine=cuisine,
        city=city,
        veg_only=veg_only,
        max_eta=max_eta,
        min_rating=min_rating,
        open_only=True,
    )


@mcp.tool()
def get_menu(
    restaurant_id: str,
    veg_only: bool = False,
    max_price: float = None,
    ctx: Context = None,
):
    """Get available menu items for a restaurant, marked safe/unsafe for the current user."""
    user = _extract_user(ctx)
    return service.get_menu(restaurant_id, user=user, veg_only=veg_only, max_price=max_price)


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1, ctx: Context = None):
    """Add a dish to the user's cart. Enforces diet, allergen, and open-restaurant guardrails."""
    user = _extract_user(ctx)
    if not user:
        return {"error": "Unauthorized: valid Bearer token required."}
    return service.add_to_cart(user, dish_id, quantity)


@mcp.tool()
def view_cart(ctx: Context = None):
    """View items and total amount in the current user's cart."""
    user = _extract_user(ctx)
    if not user:
        return {"error": "Unauthorized: valid Bearer token required."}
    return service.view_cart(user)


@mcp.tool()
def preview_order(ctx: Context = None):
    """Preview the order and return a confirmation_id valid for 5 minutes."""
    user = _extract_user(ctx)
    if not user:
        return {"error": "Unauthorized: valid Bearer token required."}
    return service.preview_order(user)


@mcp.tool()
def place_order(confirmation_id: str, ctx: Context = None):
    """Place an order using a valid, unexpired confirmation_id from preview_order."""
    user = _extract_user(ctx)
    if not user:
        return {"error": "Unauthorized: valid Bearer token required."}
    return service.place_order(user, confirmation_id)


@mcp.tool()
def track_order(order_id: str, ctx: Context = None):
    """Track the live simulated status of an order."""
    user = _extract_user(ctx)
    if not user:
        return {"error": "Unauthorized: valid Bearer token required."}
    return service.track_order(user, order_id)


@mcp.tool()
def cancel_order(order_id: str, ctx: Context = None):
    """Cancel an order if it is not yet out for delivery or delivered."""
    user = _extract_user(ctx)
    if not user:
        return {"error": "Unauthorized: valid Bearer token required."}
    return service.cancel_order(user, order_id)
