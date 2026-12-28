import os
import random
from datetime import datetime, timedelta

import requests

API_URL = "https://fakestoreapi.com/products"

OFFLINE_SAMPLE = [
    {"id": 1, "title": "Fjallraven Backpack", "price": 109.95, "category": "men's clothing"},
    {"id": 2, "title": "T-Shirt", "price": 22.30, "category": "men's clothing"},
    {"id": 3, "title": "Jacket", "price": 55.99, "category": "men's clothing"},
    {"id": 4, "title": "Slim Fit", "price": 15.99, "category": "men's clothing"},
    {"id": 5, "title": "Bracelet", "price": 695.00, "category": "jewelery"},
    {"id": 6, "title": "Gold Ring", "price": 168.00, "category": "jewelery"},
    {"id": 7, "title": "Princess Ring", "price": 9.99, "category": "jewelery"},
    {"id": 8, "title": "Earrings", "price": 10.99, "category": "jewelery"},
    {"id": 9, "title": "Hard Drive", "price": 64.00, "category": "electronics"},
    {"id": 10, "title": "SSD 1TB", "price": 109.00, "category": "electronics"},
    {"id": 11, "title": "SSD 256GB", "price": 109.00, "category": "electronics"},
    {"id": 12, "title": "PS4 Drive", "price": 114.00, "category": "electronics"},
    {"id": 13, "title": "Monitor 21.5", "price": 599.00, "category": "electronics"},
    {"id": 14, "title": "Gaming Monitor", "price": 999.99, "category": "electronics"},
    {"id": 15, "title": "Snowboard Jacket", "price": 56.99, "category": "women's clothing"},
    {"id": 16, "title": "Leather Jacket", "price": 29.95, "category": "women's clothing"},
    {"id": 17, "title": "Windbreaker", "price": 39.99, "category": "women's clothing"},
    {"id": 18, "title": "V-Neck Top", "price": 9.85, "category": "women's clothing"},
    {"id": 19, "title": "Moisture Tee", "price": 7.95, "category": "women's clothing"},
    {"id": 20, "title": "Cotton T-Shirt", "price": 12.99, "category": "women's clothing"},
]


def fetch_products():
    try:
        response = requests.get(API_URL, timeout=20)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list):
            raise ValueError("Product API returned an unexpected response")
        return data
    except (requests.RequestException, ValueError) as exc:
        print(f"Product API unavailable; using sample data: {exc}")
        return OFFLINE_SAMPLE


def clean(raw):
    cleaned = []
    for product in raw:
        try:
            cleaned.append({
                "id": int(product["id"]),
                "title": str(product["title"]).strip(),
                "category": str(product.get("category") or "unknown").strip(),
                "price": round(float(product["price"]), 2),
            })
        except (KeyError, TypeError, ValueError):
            continue
    return cleaned


def simulate_price_changes(products):
    for product in products:
        product["price"] = round(product["price"] * random.uniform(0.92, 1.08), 2)
    return products


def store_prices(products):
    from database import connect

    conn = connect()
    try:
        now = datetime.now()
        with conn.cursor() as cur:
            for product in products:
                if os.getenv("DB_HOST") and os.getenv("DB_USER") and os.getenv("DB_PASSWORD"):
                    cur.execute(
                        """INSERT INTO products (id, title, category)
                           VALUES (%s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                           title = VALUES(title), category = VALUES(category)""",
                        (product["id"], product["title"], product["category"]),
                    )
                else:
                    cur.execute(
                        """INSERT INTO products (id, title, category)
                           VALUES (%s, %s, %s)
                           ON CONFLICT(id) DO UPDATE SET
                           title = excluded.title, category = excluded.category""",
                        (product["id"], product["title"], product["category"]),
                    )
                cur.execute(
                    """INSERT INTO price_history (product_id, price, checked_at)
                       VALUES (%s, %s, %s)""",
                    (product["id"], product["price"], now),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def backfill(products, days=14):
    from database import connect

    conn = connect()
    try:
        random.seed(42)
        with conn.cursor() as cur:
            for day in range(1, days + 1):
                checked_at = datetime.now() - timedelta(days=day)
                for product in products:
                    price = round(product["price"] * random.uniform(0.95, 1.05), 2)
                    cur.execute(
                        """INSERT INTO price_history (product_id, price, checked_at)
                           VALUES (%s, %s, %s)""",
                        (product["id"], price, checked_at),
                    )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    products = simulate_price_changes(clean(fetch_products()))
    store_prices(products)
    print("Product prices stored successfully.")
