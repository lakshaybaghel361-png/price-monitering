import pymysql
from decimal import Decimal

def connect():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="12345",
        database="honda",
        autocommit=True

    )
def detup_tables():
    conn = connect()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS products(
    )""")

cur.execute("""
CREATE TABLE IF NOT EXISTS alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    old_price DECIMAL(10,2),
    new_price DECIMAL(10,2),
    change_pct DECIMAL(6,2),
    created_at DATETIME NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id)
)
""")


def simulate_price_changes(products):
    for p in products:
        p["price"] = round(p["price"] * random.uniform(0.92, 1.09),2)
     return products 

def store_prices(products):
    conn = connect()
    cur = conn.cursor()
    now = datetime.now()
    for p in products:

from datetime import datetime
from db import connect

def check_alerts(alert_percent=2):
    conn = connect()
    cur = conn.cursor()
    message = []

    cur.execute("SELECT id,title FROM products")
    products_db = cur.fetchall()

     for product in product_db:
        pid = product["id"]
        title = product["title"]

        cur.execute(
            "SELECT price FROM price_history WHERE product_id = %s"
            "ORDER BY checked_at DESC, id DESC LIMIT 2",
            (pid,)
        )
        rows = cur.fetchall()

        if len(rows) < 2:
            contiune

        new_price = float(rows[0]["price"]) 
        old_price = float(rows[1]["price"])
        percent = (new_price - old_price) / old_price * 100

        if abs(percent) >= alert_percent:
            cur.execute(
                "INSERT INTO alerts (product_id, old_price, new_price, change_pct, created_at)"
                "VALUES (%s, %s, %s, %s, %s)",
                (pid, old_price, new_price, round(percent,2), datetime.now())
            )
            word = "DROP" if percent < 0 else "RISE"
            message.append(f"{word}: {title[:35]} {old_price} -> {new_price} ({percent:+.1f}%)")

    conn.commit()
    cur.close()
    conn.close()
    return message