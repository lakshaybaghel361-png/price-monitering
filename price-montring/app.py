import pandas as pd
import streamlit as st

from database import connect, create_tables
from api_client import fetch_products, clean, simulate_price_changes, store_prices
from alert import alerts
from report import price_summary, category_summary, price_history, recent_alerts


st.set_page_config(page_title="Price Monitoring System", page_icon="🛒", layout="wide")
st.title("🛒 Price Monitoring System")
st.caption("Monitor product prices and track price changes.")

@st.cache_resource
def initialize_database():
    create_tables()
    return True

try:
    initialize_database()
except Exception as exc:
    st.error("Database connection/setup failed.")
    st.warning(str(exc))
    st.info(
        "To enable live price tracking, add DB_HOST, DB_USER, DB_PASSWORD, "
        "DB_NAME and DB_PORT in the Render service Environment settings. "
        "Never share database passwords in chat or public repositories."
    )
    st.stop()


def run_query(query, params=()):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.close()


def get_products():
    return run_query("""
        SELECT p.id, p.title, p.category, ph.price AS current_price, ph.checked_at
        FROM products p
        LEFT JOIN price_history ph ON ph.id = (
            SELECT ph2.id FROM price_history ph2
            WHERE ph2.product_id = p.id
            ORDER BY ph2.checked_at DESC, ph2.id DESC LIMIT 1
        )
        ORDER BY p.id
    """)


def get_alerts():
    return run_query("""
        SELECT a.product_id, p.title, a.old_price, a.new_price,
               a.change_pct, a.created_at
        FROM alerts a JOIN products p ON a.product_id = p.id
        ORDER BY a.created_at DESC, a.id DESC
    """)


def get_history(product_id):
    return run_query(
        """SELECT price, checked_at FROM price_history
           WHERE product_id = %s ORDER BY checked_at, id""",
        (product_id,),
    )


st.sidebar.header("⚙️ Actions")
alert_percent = st.sidebar.slider("Alert Threshold (%)", 1, 20, 5)

if st.sidebar.button("🔄 Fetch New Prices", use_container_width=True):
    try:
        fresh = simulate_price_changes(clean(fetch_products()))
        if not fresh:
            st.sidebar.error("No valid product data was returned.")
        else:
            store_prices(fresh)
            new_alerts = alerts(alert_percent)
            st.sidebar.success(f"Saved {len(fresh)} products; generated {new_alerts} alerts.")
            st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Price update failed: {exc}")

st.sidebar.divider()
st.sidebar.info("Track product prices and identify price changes.")

try:
    products = get_products()
    alert_data = get_alerts()
    price_records = run_query("SELECT COUNT(*) AS total FROM price_history")[0]["total"]
except Exception as exc:
    st.error(f"Could not load dashboard data: {exc}")
    st.stop()

df = pd.DataFrame(products)
total_products = len(df)
total_alerts = len(alert_data)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Products", total_products)
c2.metric("Price Records", price_records)
c3.metric("Total Alerts", total_alerts)
c4.metric("Alert Threshold", f"{alert_percent}%")

tab1, tab2, tab3, tab4 = st.tabs(["📦 Products", "🚨 Alerts", "📈 Price History", "📊 Reports"])

with tab1:
    st.subheader("Product Details")
    if not df.empty:
        search = st.text_input("Search Product")
        categories = ["All"] + sorted(df["category"].dropna().unique().tolist())
        category = st.selectbox("Select Category", categories)
        filtered = df.copy()
        if search:
            filtered = filtered[filtered["title"].str.contains(search, case=False, na=False)]
        if category != "All":
            filtered = filtered[filtered["category"] == category]
        st.dataframe(filtered, use_container_width=True, hide_index=True)
    else:
        st.info("No products found. Use Fetch New Prices to load products.")

with tab2:
    st.subheader("Generated Price Alerts")
    alert_df = pd.DataFrame(alert_data)
    if alert_df.empty:
        st.info("No alerts generated yet.")
    else:
        st.dataframe(alert_df, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Product Price History")
    if not df.empty:
        product_names = {f'{row.title} (ID: {row.id})': int(row.id) for row in df.itertuples()}
        selected = st.selectbox("Choose Product", list(product_names))
        history = pd.DataFrame(get_history(product_names[selected]))
        if not history.empty:
            history["checked_at"] = pd.to_datetime(history["checked_at"])
            st.line_chart(history.set_index("checked_at")["price"])
            col1, col2, col3 = st.columns(3)
            col1.metric("Lowest Price", round(history["price"].min(), 2))
            col2.metric("Highest Price", round(history["price"].max(), 2))
            col3.metric("Latest Price", round(history["price"].iloc[-1], 2))
        else:
            st.info("No price history available.")
    else:
        st.info("Add products first.")

with tab4:
    st.subheader("📊 Price Reports")
    summary_df = price_summary()
    st.subheader("Current Price Summary")
    if not summary_df.empty:
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download Price Summary", summary_df.to_csv(index=False),
                           file_name="price_summary.csv", mime="text/csv")
    else:
        st.info("No price summary available.")

    st.divider()
    st.subheader("Category-wise Summary")
    category_df = category_summary()
    if not category_df.empty:
        st.dataframe(category_df, use_container_width=True, hide_index=True)
        st.bar_chart(category_df.set_index("category")["average_price"])
    else:
        st.info("No category data available.")

    st.divider()
    st.subheader("Recent Price Alerts")
    alerts_df = recent_alerts(limit=10)
    if not alerts_df.empty:
        st.dataframe(alerts_df, use_container_width=True, hide_index=True)
    else:
        st.info("No recent alerts available.")

    st.divider()
    st.subheader("Price History Report")
    if not df.empty:
        history_product = st.selectbox("Select Product ID", df["id"].astype(int).tolist())
        history_df = price_history(product_id=history_product)
        if not history_df.empty:
            history_df["checked_at"] = pd.to_datetime(history_df["checked_at"])
            st.line_chart(history_df.set_index("checked_at")["price"])
            st.dataframe(history_df, use_container_width=True, hide_index=True)
        else:
            st.info("No history available for this product.")
