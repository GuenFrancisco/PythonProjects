import sqlite3
from pathlib import Path
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parent
DB_NAME = BASE_DIR / "warrantie.db"


@contextmanager
def connect_db():
    """Open a database connection and safely commit or roll back changes."""
    conn = sqlite3.connect(str(DB_NAME))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database():
    """Create the required tables if they do not exist yet."""
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT NOT NULL UNIQUE,
                email TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                purchase_id INTEGER PRIMARY KEY,
                customer_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                brand TEXT NOT NULL,
                model TEXT NOT NULL,
                receipt_no TEXT NOT NULL UNIQUE,
                purchase_date TEXT NOT NULL,
                warranty_days INTEGER NOT NULL,
                expiration_date TEXT NOT NULL,
                FOREIGN KEY (customer_id)
                    REFERENCES customers(customer_id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS claims (
                claim_id INTEGER PRIMARY KEY,
                purchase_id INTEGER NOT NULL,
                issue TEXT NOT NULL,
                claim_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                resolution_type TEXT,
                resolution_notes TEXT,
                FOREIGN KEY (purchase_id)
                    REFERENCES purchases(purchase_id)
            )
        """)
