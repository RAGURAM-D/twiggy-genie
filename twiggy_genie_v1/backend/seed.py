import json
from pathlib import Path
from database import get_conn, init_db

DATA_DIR = Path(__file__).parent.parent / "data"


def load_json(name):
    path = DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing dataset file: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def seed():
    init_db()
    conn = get_conn()
    cur = conn.cursor()

    restaurants = load_json("restaurants.json")
    for r in restaurants:
        cur.execute(
            """INSERT OR REPLACE INTO restaurants
            (id, name, city, cuisine, rating, is_open, prep_time_min, distance_km, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(r.get("id") or r.get("restaurant_id")),
                r.get("name", "Unknown"),
                r.get("city", ""),
                r.get("cuisine", ""),
                float(r.get("rating", 4.0)),
                1 if r.get("is_open", r.get("open", True)) else 0,
                int(r.get("prep_time_min", r.get("prep_time", 20))),
                float(r.get("distance_km", 3.0)),
                r.get("description", ""),
            ),
        )

    dishes = load_json("dishes.json")
    for d in dishes:
        allergens = d.get("allergens", [])
        if isinstance(allergens, str):
            allergens = [a.strip() for a in allergens.split(",") if a.strip()]
        cur.execute(
            """INSERT OR REPLACE INTO dishes
            (id, restaurant_id, name, diet, available, spice_level, allergens, price, prep_time_min, rating)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(d.get("id") or d.get("dish_id")),
                str(d.get("restaurant_id")),
                d.get("name", "Unknown Dish"),
                str(d.get("diet", "veg")).lower(),
                1 if d.get("available", d.get("is_available", True)) else 0,
                int(d.get("spice_level", d.get("spice", 1))),
                json.dumps([a.lower() for a in allergens]),
                float(d.get("price", 100)),
                int(d.get("prep_time_min", d.get("prep_time", 15))),
                float(d.get("rating", 4.0)),
            ),
        )

    conn.commit()
    conn.close()
    print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes.")


if __name__ == "__main__":
    seed()
