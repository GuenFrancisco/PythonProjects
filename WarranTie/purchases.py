import sqlite3
from datetime import date, timedelta

from database import connect_db
from helpers import (
    WarrantyError, require, parse_purchase_date, parse_positive_integer
)


def warranty_status(expiration_iso):
    """Return ("ACTIVE" or "EXPIRED", days left). Days left is negative once expired."""
    expiration = date.fromisoformat(expiration_iso)
    days_left = (expiration - date.today()).days
    return ("ACTIVE" if days_left >= 0 else "EXPIRED"), days_left


def find_customer_by_phone(phone):
    """Return the saved customer with this phone number, or None."""
    phone = (phone or "").strip()
    if not phone:
        return None

    try:
        with connect_db() as conn:
            row = conn.execute("""
                SELECT customer_id, name, phone, email
                FROM customers
                WHERE phone = ?
            """, (phone,)).fetchone()
        return dict(row) if row else None
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def register_purchase(name, phone, email, product_name, brand, model,
                      receipt_no, purchase_date_text, warranty_days_text):
    """Validate the form values and save the purchase (and the customer if new)."""
    name = require(name, "Customer name")
    phone = require(phone, "Contact number")
    email = (email or "").strip() or None
    product_name = require(product_name, "Product name")
    brand = require(brand, "Brand")
    model = require(model, "Model")
    receipt_no = require(receipt_no, "Receipt number")
    purchase_date = parse_purchase_date(purchase_date_text)
    warranty_days = parse_positive_integer(warranty_days_text, "Warranty duration")
    try:
        expiration_date = purchase_date + timedelta(days=warranty_days)
    except OverflowError:
        raise WarrantyError("Warranty duration is too long.")

    try:
        with connect_db() as conn:
            customer = conn.execute("""
                SELECT customer_id, name
                FROM customers
                WHERE phone = ?
            """, (phone,)).fetchone()

            if customer:
                customer_id = customer["customer_id"]
                customer_name = customer["name"]
                existing_customer = True
            else:
                cursor = conn.execute("""
                    INSERT INTO customers (name, phone, email)
                    VALUES (?, ?, ?)
                """, (name, phone, email))
                customer_id = cursor.lastrowid
                customer_name = name
                existing_customer = False

            conn.execute("""
                INSERT INTO purchases (
                    customer_id, product_name, brand, model, receipt_no,
                    purchase_date, warranty_days, expiration_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                customer_id, product_name, brand, model, receipt_no,
                purchase_date.isoformat(), warranty_days,
                expiration_date.isoformat()
            ))

        return {
            "customer_name": customer_name,
            "product_name": product_name,
            "receipt_no": receipt_no,
            "expiration_date": expiration_date.isoformat(),
            "existing_customer": existing_customer,
        }

    except sqlite3.IntegrityError:
        raise WarrantyError("That receipt number is already registered.")
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


_PURCHASE_QUERY = """
    SELECT
        p.purchase_id, p.customer_id, p.product_name, p.brand,
        p.model, p.receipt_no, p.purchase_date, p.warranty_days,
        p.expiration_date, c.name AS customer_name,
        c.phone, c.email
    FROM purchases p
    JOIN customers c ON p.customer_id = c.customer_id
"""


def _with_status(row):
    purchase = dict(row)
    status, days_left = warranty_status(purchase["expiration_date"])
    purchase["status"] = status
    purchase["days_left"] = days_left
    return purchase


def find_purchase(receipt_no):
    """Return one purchase (with warranty status) by receipt number, or None."""
    receipt_no = (receipt_no or "").strip()
    if not receipt_no:
        return None

    try:
        with connect_db() as conn:
            row = conn.execute(
                _PURCHASE_QUERY + " WHERE p.receipt_no = ?", (receipt_no,)
            ).fetchone()
        return _with_status(row) if row else None
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def list_purchases():
    """Return every purchase, newest first, as a list of dictionaries."""
    try:
        with connect_db() as conn:
            rows = conn.execute(
                _PURCHASE_QUERY + " ORDER BY p.purchase_id DESC"
            ).fetchall()
        return [_with_status(row) for row in rows]
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def get_expiring_purchases(days=30):
    """Return active warranties that end within the given number of days."""
    soon = [p for p in list_purchases() if 0 <= p["days_left"] <= days]
    return sorted(soon, key=lambda p: p["days_left"])