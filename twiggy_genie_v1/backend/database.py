import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "twiggy.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        token TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        email TEXT,
        address TEXT DEFAULT 'Bengaluru',
        diet TEXT DEFAULT 'veg',
        allergens TEXT DEFAULT '[]',
        budget INTEGER DEFAULT 500
    );

    CREATE TABLE IF NOT EXISTS restaurants (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        city TEXT DEFAULT '',
        cuisine TEXT DEFAULT '',
        rating REAL DEFAULT 4.0,
        is_open INTEGER DEFAULT 1,
        prep_time_min INTEGER DEFAULT 20,
        distance_km REAL DEFAULT 3.0,
        description TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS dishes (
        id TEXT PRIMARY KEY,
        restaurant_id TEXT NOT NULL,
        name TEXT NOT NULL,
        diet TEXT DEFAULT 'veg',
        available INTEGER DEFAULT 1,
        spice_level INTEGER DEFAULT 1,
        allergens TEXT DEFAULT '[]',
        price REAL NOT NULL,
        prep_time_min INTEGER DEFAULT 15,
        rating REAL DEFAULT 4.0,
        FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        dish_id TEXT NOT NULL,
        restaurant_id TEXT NOT NULL,
        quantity INTEGER DEFAULT 1,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (dish_id) REFERENCES dishes(id)
    );

    CREATE TABLE IF NOT EXISTS confirmations (
        confirmation_id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        total_amount REAL NOT NULL,
        expires_at REAL NOT NULL,
        used INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        restaurant_id TEXT NOT NULL,
        items_json TEXT NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT DEFAULT 'PLACED',
        created_at REAL NOT NULL
    );
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized at:", DB_PATH)
