import streamlit as st
import sqlite3
from datetime import datetime

st.set_page_config(page_title="NavyCart", page_icon="🛒", layout="centered")

# ---------------- DB ----------------
conn = sqlite3.connect("navycart.db", check_same_thread=False)
c = conn.cursor()

c.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS carts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    user_id INTEGER
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cart_id INTEGER,
    name TEXT,
    quantity_value REAL,
    quantity_unit TEXT,
    amount REAL,
    checked INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")
conn.commit()

# ---------------- TABS ----------------
tab_users, tab_cart = st.tabs(["👤 Manage Users", "🛒 Carts & Items"])

# =====================================================
# 👤 USERS TAB
# =====================================================
with tab_users:
    st.header("👤 Household Users")

    users = [u[0] for u in c.execute("SELECT name FROM users").fetchall()]
    st.write(users if users else "No users yet")

    new_user = st.text_input("Add New User")
    if st.button("Create User") and new_user:
        c.execute("INSERT OR IGNORE INTO users(name) VALUES (?)", (new_user,))
        conn.commit()
        st.success(f"User '{new_user}' added")

# =====================================================
# 🛒 CARTS & ITEMS TAB
# =====================================================
with tab_cart:
    st.header("🛒 NavyCart")

    users = [u[0] for u in c.execute("SELECT name FROM users").fetchall()]
    if not users:
        st.info("Please add a user first")
        st.stop()

    selected_user = st.selectbox("Select User", users)
    user_id = c.execute(
        "SELECT id FROM users WHERE name=?", (selected_user,)
    ).fetchone()[0]

    carts = [
        r[0] for r in c.execute(
            "SELECT name FROM carts WHERE user_id=?", (user_id,)
        ).fetchall()
    ]

    selected_cart = st.selectbox("Select Cart", carts)

    new_cart = st.text_input("New Cart Name")
    if st.button("Create Cart") and new_cart:
        c.execute(
            "INSERT INTO carts(name, user_id) VALUES (?,?)",
            (new_cart, user_id)
        )
        conn.commit()
        st.rerun()

    if not selected_cart:
        st.info("Create or select a cart")
        st.stop()

    cart_id = c.execute(
        "SELECT id FROM carts WHERE name=? AND user_id=?",
        (selected_cart, user_id)
    ).fetchone()[0]

    st.divider()
    st.subheader("➕ Add Item")

    all_items = [
        r[0] for r in c.execute("SELECT DISTINCT name FROM items").fetchall()
    ]
    name = st.selectbox("Item", [""] + all_items)
    custom = st.text_input("Or new item")
    final_name = custom if custom else name

    col1, col2, col3 = st.columns(3)
    qty_value = col1.number_input("Qty", min_value=0.0, step=0.5)
    qty_unit = col2.selectbox("Unit", ["pieces", "grams", "kg", "ml", "liter"])
    amount = col3.number_input("Amount", min_value=0.0, step=1.0)

    if st.button("Add Item") and final_name:
        c.execute("""
        INSERT INTO items(cart_id, name, quantity_value, quantity_unit, amount)
        VALUES (?,?,?,?,?)
        """, (cart_id, final_name, qty_value, qty_unit, amount))
        conn.commit()
        st.rerun()

    st.divider()
    st.subheader("🧾 Cart Items")

    items = c.execute("""
    SELECT id, name, quantity_value, quantity_unit, amount, checked
    FROM items WHERE cart_id=?
    """, (cart_id,)).fetchall()

    total = 0.0

    for item_id, name, qv, qu, amt, chk in items:
        col1, col2, col3, col4 = st.columns([0.1, 0.35, 0.35, 0.2])

        with col1:
            new_chk = st.checkbox("", value=bool(chk), key=f"chk{item_id}")
            if new_chk != bool(chk):
                c.execute(
                    "UPDATE items SET checked=? WHERE id=?",
                    (int(new_chk), item_id)
                )
                conn.commit()

        with col2:
            new_qv = st.number_input(
                name, value=qv, key=f"qv{item_id}", step=0.5
            )
            new_qu = st.selectbox(
                "Unit", ["pieces", "grams", "kg", "ml", "liter"],
                index=["pieces","grams","kg","ml","liter"].index(qu),
                key=f"qu{item_id}"
            )

        with col3:
            new_amt = st.number_input(
                "₹ Amount", value=amt, step=1.0, key=f"amt{item_id}"
            )

        with col4:
            if st.button("❌", key=f"del{item_id}"):
                c.execute("DELETE FROM items WHERE id=?", (item_id,))
                conn.commit()
                st.rerun()

        if (new_qv, new_qu, new_amt) != (qv, qu, amt):
            c.execute("""
            UPDATE items
            SET quantity_value=?, quantity_unit=?, amount=?
            WHERE id=?
            """, (new_qv, new_qu, new_amt, item_id))
            conn.commit()

        if new_chk:
            total += new_amt

    st.divider()
    st.metric("💰 Total (Checked Items Only)", f"₹ {total:.2f}")

    # ---------------- MONTHLY SPEND ----------------
    st.divider()
    st.subheader("📊 Monthly Spend (Checked Items)")

    month = datetime.now().strftime("%Y-%m")
    monthly_total = c.execute("""
    SELECT SUM(amount) FROM items i
    JOIN carts c ON i.cart_id = c.id
    WHERE c.user_id=?
      AND i.checked=1
      AND strftime('%Y-%m', i.created_at)=?
    """, (user_id, month)).fetchone()[0] or 0.0

    st.metric(f"{selected_user} – {month}", f"₹ {monthly_total:.2f}")

    if st.button("🗑️ Delete Entire Cart"):
        c.execute("DELETE FROM items WHERE cart_id=?", (cart_id,))
        c.execute("DELETE FROM carts WHERE id=?", (cart_id,))
        conn.commit()
        st.rerun()
