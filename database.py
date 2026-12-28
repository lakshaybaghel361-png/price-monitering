import pymysql
import pandas as pd
import random
import requests
from datetime import datetime, timedelta
from decimal import Decimal


# Fetch product data from API
def fetch_data():
    api_url = "https://fakestoreapi.com/products"

    response = requests.get(api_url, timeout=15)
    response.raise_for_status()

    data = response.json()
    df = pd.DataFrame(data)

    return clean(df)


# Clean API data
def clean(df):
    df["rating"] = df["rating"].apply(
        lambda x: x["rate"] if isinstance(x, dict) else x
    )

    return df.drop(columns=["image", "description"], errors="ignore")


# Connect to MySQL and create tables
# Connect to MySQL and create tables
def connection():
    conn = pymysql.connect(
        host="gateway01.ap-northeast-1.prod.aws.tidbcloud.com",
        port=4000,
        user="RDvLcpnxYzK1n92.root",
        password="Ffv5FZ3PjP3KaX72",
        database="price_monitor",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )

    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            category VARCHAR(100)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS price_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT,
            price DECIMAL(10,2) NOT NULL,
            checked_at DATETIME NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            old_price DECIMAL(10,2),
            new_price DECIMAL(10,2),
            change_percent DECIMAL(6,2),
            message TEXT,
            created_at DATETIME NOT NULL
        )
    """)

    cur.close()

    return conn


# Insert product and price history data
def fill(df):

    product_sql = """
    INSERT INTO products (id, title, category)
    VALUES (%s, %s, %s)
    ON DUPLICATE KEY UPDATE
    title = VALUES(title),
    category = VALUES(category)
    """

    history_sql = """
    INSERT INTO price_history
    (product_id, price, checked_at)
    VALUES (%s, %s, %s)
    """

    conn = connection()
    cur = conn.cursor()

    try:
        for i in range(len(df)):

            product_id = int(df["id"].iloc[i])
            title = df["title"].iloc[i]
            category = df["category"].iloc[i]
            price = float(df["price"].iloc[i])

            dt_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            cur.execute(product_sql, (product_id, title, category))
            cur.execute(history_sql, (product_id, price, dt_str))

        conn.commit()

    finally:
        cur.close()
        conn.close()


# Delete all data
def delete_all_data(conn, cur):

    cur.execute("DELETE FROM alerts")
    cur.execute("DELETE FROM price_history")
    cur.execute("DELETE FROM products")

    cur.execute("ALTER TABLE price_history AUTO_INCREMENT = 1")
    cur.execute("ALTER TABLE alerts AUTO_INCREMENT = 1")

    conn.commit()

    print("All data deleted")


def run_query(sql, params=None):
    conn = connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.commit()   # saves INSERT / UPDATE / DELETE
    cur.close()
    conn.close()

    for row in rows:
        for key in row:
            if isinstance(row[key], Decimal):
                row[key] = float(row[key])
    return rows


def simulate_price_changes(df):
    df = df.copy()

    df["price"] = df["price"].apply(
        lambda x: round(x * random.uniform(0.92, 1.08), 2)
    )

    return df


def backfill(df, days=14):
    conn = connection()
    cur = conn.cursor()
    rng = random.Random(42)

    records = df.to_dict("records")

    try:
        for p in records:
            cur.execute(
                """
                INSERT IGNORE INTO products
                (id, title, category)
                VALUES (%s, %s, %s)
                """,
                (p["id"], p["title"], p["category"])
            )

        for day in range(1, days + 1):
            date_time = datetime.now() - timedelta(days=day)

            for p in records:
                change = rng.uniform(0.95, 1.05)
                price = round(float(p["price"]) * change, 2)

                cur.execute(
                    """
                    INSERT INTO price_history
                    (product_id, price, checked_at)
                    VALUES (%s, %s, %s)
                    """,
                    (p["id"], price, date_time)
                )

        conn.commit()

    finally:
        cur.close()
        conn.close()

    print(f"{len(records) * days} rows backfilled")