import os
import re
import certifi
import pymysql
from decimal import Decimal


def _settings():
    required = ("DB_HOST", "DB_USER", "DB_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(
            "Missing Render environment variables: "
            + ", ".join(missing)
            + ". Add your database connection details in Render > Environment."
        )
    try:
        port = int(os.getenv("DB_PORT", "4000"))
    except ValueError as exc:
        raise RuntimeError("DB_PORT must be a valid number (TiDB Cloud usually uses 4000).") from exc
    return {
        "host": os.getenv("DB_HOST"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "port": port,
    }


def connect(use_database=True):
    config = _settings()
    if use_database:
        config["database"] = os.getenv("DB_NAME", "price_monitoring")
    # TiDB Cloud requires TLS.
    config["ssl"] = {"ca": certifi.where()}
    config["cursorclass"] = pymysql.cursors.DictCursor
    config["autocommit"] = False
    config["connect_timeout"] = 15
    return pymysql.connect(**config)


def create_database():
    database_name = os.getenv("DB_NAME", "price_monitoring")
    if not re.fullmatch(r"[A-Za-z0-9_]+", database_name):
        raise ValueError("DB_NAME contains unsupported characters")

    conn = connect(use_database=False)
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database_name}`")
        conn.commit()
    finally:
        conn.close()


def create_tables():
    create_database()
    conn = connect()
    try:
        with conn.cursor() as cur:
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
                    product_id INT NOT NULL,
                    price DECIMAL(10,2) NOT NULL,
                    checked_at DATETIME NOT NULL,
                    INDEX idx_price_product_date (product_id, checked_at),
                    FOREIGN KEY (product_id) REFERENCES products(id)
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    product_id INT NOT NULL,
                    old_price DECIMAL(10,2),
                    new_price DECIMAL(10,2),
                    change_pct DECIMAL(6,2),
                    created_at DATETIME NOT NULL,
                    previous_history_id INT,
                    current_history_id INT,
                    UNIQUE KEY unique_price_comparison
                        (previous_history_id, current_history_id),
                    FOREIGN KEY (product_id) REFERENCES products(id),
                    FOREIGN KEY (previous_history_id) REFERENCES price_history(id),
                    FOREIGN KEY (current_history_id) REFERENCES price_history(id)
                )
            """)
        conn.commit()
    finally:
        conn.close()


def run_query(sql, params=()):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        for row in rows:
            for key, value in row.items():
                if isinstance(value, Decimal):
                    row[key] = float(value)
        return rows
    finally:
        conn.close()


def delete_all_data():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM alerts")
            cur.execute("DELETE FROM price_history")
            cur.execute("DELETE FROM products")
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    create_tables()
    print("Database and tables are ready.")
