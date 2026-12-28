import os
import re
import sqlite3
from decimal import Decimal

# Render can run the project without external DB secrets using SQLite.
# Set DB_HOST, DB_USER and DB_PASSWORD to use the existing MySQL/TiDB setup.
USE_MYSQL = all(os.getenv(k) for k in ("DB_HOST", "DB_USER", "DB_PASSWORD"))


class SQLiteCursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=()):
        sql = sql.replace("%s", "?").replace("NOW()", "CURRENT_TIMESTAMP")
        self._cursor.execute(sql, params)
        return self

    def close(self):
        self._cursor.close()

    def fetchall(self):
        return [dict(row) for row in self._cursor.fetchall()]

    def fetchone(self):
        row = self._cursor.fetchone()
        return dict(row) if row is not None else None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._cursor.close()


class SQLiteConnection:
    def __init__(self, path):
        self._conn = sqlite3.connect(path, timeout=30)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")

    def cursor(self):
        return SQLiteCursor(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _mysql_settings():
    required = ("DB_HOST", "DB_USER", "DB_PASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError("Missing database settings: " + ", ".join(missing))
    try:
        port = int(os.getenv("DB_PORT", "4000"))
    except ValueError as exc:
        raise RuntimeError("DB_PORT must be a valid number.") from exc
    return {
        "host": os.getenv("DB_HOST"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "port": port,
    }


def connect(use_database=True):
    if not USE_MYSQL:
        path = os.getenv("SQLITE_PATH", "/tmp/price_monitoring.db")
        return SQLiteConnection(path)

    import certifi
    import pymysql

    config = _mysql_settings()
    if use_database:
        config["database"] = os.getenv("DB_NAME", "price_monitoring")
    config.update({
        "ssl": {"ca": certifi.where()},
        "cursorclass": pymysql.cursors.DictCursor,
        "autocommit": False,
        "connect_timeout": 15,
    })
    return pymysql.connect(**config)


def create_database():
    if not USE_MYSQL:
        return
    import pymysql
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
            if USE_MYSQL:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS products (
                        id INT PRIMARY KEY, title VARCHAR(255) NOT NULL,
                        category VARCHAR(100))
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS price_history (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        product_id INT NOT NULL, price DECIMAL(10,2) NOT NULL,
                        checked_at DATETIME NOT NULL,
                        INDEX idx_price_product_date (product_id, checked_at),
                        FOREIGN KEY (product_id) REFERENCES products(id))
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS alerts (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        product_id INT NOT NULL, old_price DECIMAL(10,2),
                        new_price DECIMAL(10,2), change_pct DECIMAL(6,2),
                        created_at DATETIME NOT NULL,
                        previous_history_id INT, current_history_id INT,
                        UNIQUE KEY unique_price_comparison
                            (previous_history_id, current_history_id),
                        FOREIGN KEY (product_id) REFERENCES products(id),
                        FOREIGN KEY (previous_history_id) REFERENCES price_history(id),
                        FOREIGN KEY (current_history_id) REFERENCES price_history(id))
                """)
            else:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS products (
                        id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                        category TEXT)
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS price_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        product_id INTEGER NOT NULL, price REAL NOT NULL,
                        checked_at TEXT NOT NULL,
                        FOREIGN KEY (product_id) REFERENCES products(id))
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_price_product_date
                    ON price_history(product_id, checked_at)
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS alerts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        product_id INTEGER NOT NULL, old_price REAL,
                        new_price REAL, change_pct REAL, created_at TEXT NOT NULL,
                        previous_history_id INTEGER, current_history_id INTEGER,
                        FOREIGN KEY (product_id) REFERENCES products(id))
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
