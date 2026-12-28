from database import connect


def alerts(alert_percent=5):
    conn = connect()
    alert_count = 0
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT product_id FROM price_history")
            product_list = cur.fetchall()

            for item in product_list:
                product_id = item["product_id"]
                cur.execute(
                    """SELECT id, price FROM price_history
                       WHERE product_id = %s
                       ORDER BY checked_at DESC, id DESC LIMIT 2""",
                    (product_id,),
                )
                prices = cur.fetchall()
                if len(prices) < 2:
                    continue

                current, previous = prices[0], prices[1]
                new_price = float(current["price"])
                old_price = float(previous["price"])
                if old_price == 0:
                    continue

                change_pct = (new_price - old_price) / old_price * 100
                if abs(change_pct) >= float(alert_percent):
                    cur.execute(
                        """INSERT IGNORE INTO alerts
                           (product_id, old_price, new_price, change_pct,
                            created_at, previous_history_id, current_history_id)
                           VALUES (%s, %s, %s, %s, NOW(), %s, %s)""",
                        (
                            product_id, old_price, new_price, round(change_pct, 2),
                            previous["id"], current["id"],
                        ),
                    )
                    alert_count += cur.rowcount
        conn.commit()
        return alert_count
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    print(f"{alerts()} new alerts generated.")
