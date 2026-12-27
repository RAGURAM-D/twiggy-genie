from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import service
from database import init_db

app = FastAPI(title="Twiggy Genie API & MCP Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


class TokenRequest(BaseModel):
    name: str = "Test User"
    diet: str = "veg"
    allergens: List[str] = []
    budget: int = 500
    address: str = "Bengaluru"


class AddCartRequest(BaseModel):
    dish_id: str
    quantity: int = 1


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


def require_user(authorization: Optional[str]):
    user = service.get_user_by_token(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or missing Bearer token")
    return user


@app.get("/")
def health():
    return {"status": "ok", "service": "Twiggy Genie Backend"}


@app.post("/api/test/token")
def create_test_token(req: TokenRequest):
    return service.get_or_create_user(
        name=req.name,
        diet=req.diet,
        allergens=req.allergens,
        budget=req.budget,
        address=req.address,
    )


@app.get("/api/restaurants")
def list_restaurants(
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    max_eta: Optional[int] = None,
    min_rating: Optional[float] = None,
    open_only: bool = True,
):
    return service.search_restaurants(cuisine, city, max_eta=max_eta, min_rating=min_rating, open_only=open_only)


@app.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str,
    veg_only: bool = False,
    max_price: Optional[float] = None,
    authorization: Optional[str] = Header(default=None),
):
    user = service.get_user_by_token(authorization) if authorization else None
    return service.get_menu(restaurant_id, user=user, veg_only=veg_only, max_price=max_price)


@app.post("/api/cart/add")
def cart_add(req: AddCartRequest, authorization: Optional[str] = Header(default=None)):
    user = require_user(authorization)
    return service.add_to_cart(user, req.dish_id, req.quantity)


@app.get("/api/cart")
def cart_view(authorization: Optional[str] = Header(default=None)):
    user = require_user(authorization)
    return service.view_cart(user)


@app.post("/api/orders/preview")
def order_preview(authorization: Optional[str] = Header(default=None)):
    user = require_user(authorization)
    return service.preview_order(user)


@app.post("/api/orders/place")
def order_place(req: PlaceOrderRequest, authorization: Optional[str] = Header(default=None)):
    user = require_user(authorization)
    return service.place_order(user, req.confirmation_id)


@app.get("/api/orders/{order_id}")
def order_track(order_id: str, authorization: Optional[str] = Header(default=None)):
    user = require_user(authorization)
    return service.track_order(user, order_id)


@app.post("/api/orders/{order_id}/cancel")
def order_cancel(order_id: str, authorization: Optional[str] = Header(default=None)):
    user = require_user(authorization)
    return service.cancel_order(user, order_id)
from mcp_server import mcp
app.mount("/mcp", mcp.streamable_http_app())
