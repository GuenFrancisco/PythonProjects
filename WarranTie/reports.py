import sqlite3

from database import connect_db
from claims import CLAIM_STATUSES
from helpers import WarrantyError


def get_report():
    """Return the transaction statistics as a dictionary."""
    try:
        with connect_db() as conn:
            total_customers = conn.execute(
                "SELECT COUNT(*) AS total FROM customers"
            ).fetchone()["total"]

            total_purchases = conn.execute(
                "SELECT COUNT(*) AS total FROM purchases"
            ).fetchone()["total"]

            total_claims = conn.execute(
                "SELECT COUNT(*) AS total FROM claims"
            ).fetchone()["total"]

            # Dictionary stores each claim status and its current count.
            status_counts = {}
            for status in CLAIM_STATUSES:
                count = conn.execute("""
                    SELECT COUNT(*) AS total
                    FROM claims
                    WHERE status = ?
                """, (status,)).fetchone()["total"]
                status_counts[status] = count

        return {
            "total_customers": total_customers,
            "total_purchases": total_purchases,
            "total_claims": total_claims,
            "claim_statuses": status_counts
        }

    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")