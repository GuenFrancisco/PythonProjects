import sqlite3
from datetime import date

from database import connect_db
from helpers import WarrantyError, require
from purchases import find_purchase

# A list of the valid claim statuses.
CLAIM_STATUSES = ["Pending", "Approved", "Rejected", "Completed"]

# A tuple of the available resolution choices.
RESOLUTION_TYPES = ("Repair", "Replacement")

_CLAIM_QUERY = """
    SELECT
        cl.claim_id, cl.purchase_id, cl.issue, cl.claim_date, cl.status,
        cl.resolution_type, cl.resolution_notes,
        p.product_name, p.receipt_no, c.name AS customer_name
    FROM claims cl
    JOIN purchases p ON cl.purchase_id = p.purchase_id
    JOIN customers c ON p.customer_id = c.customer_id
"""


def submit_claim(receipt_no, issue):
    """Create a Pending claim for an active warranty. Returns the new claim ID."""
    receipt_no = require(receipt_no, "Receipt number")
    issue = require(issue, "Product issue")

    purchase = find_purchase(receipt_no)
    if purchase is None:
        raise WarrantyError("Purchase record not found.")
    if purchase["status"] == "EXPIRED":
        raise WarrantyError("Claim rejected: warranty has expired.")

    try:
        with connect_db() as conn:
            cursor = conn.execute("""
                INSERT INTO claims (purchase_id, issue, claim_date, status)
                VALUES (?, ?, ?, ?)
            """, (
                purchase["purchase_id"],
                issue,
                date.today().isoformat(),
                CLAIM_STATUSES[0]
            ))
            return cursor.lastrowid
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def list_claims(status=None):
    """Return claims as a list of dictionaries, optionally for one status."""
    try:
        with connect_db() as conn:
            if status:
                rows = conn.execute(
                    _CLAIM_QUERY + " WHERE cl.status = ? ORDER BY cl.claim_id DESC",
                    (status,)
                ).fetchall()
            else:
                rows = conn.execute(
                    _CLAIM_QUERY + " ORDER BY cl.claim_id DESC"
                ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def get_claim(claim_id):
    """Return one claim as a dictionary, or None if it does not exist."""
    try:
        with connect_db() as conn:
            row = conn.execute(
                _CLAIM_QUERY + " WHERE cl.claim_id = ?", (claim_id,)
            ).fetchone()
        return dict(row) if row else None
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def review_claim(claim_id, decision):
    """Approve or reject a Pending claim. Decision is "Approved" or "Rejected"."""
    if decision not in ("Approved", "Rejected"):
        raise WarrantyError("Invalid decision.")

    try:
        with connect_db() as conn:
            claim = conn.execute(
                "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
            ).fetchone()

            if claim is None:
                raise WarrantyError("Claim record not found.")
            if claim["status"] != CLAIM_STATUSES[0]:
                raise WarrantyError(
                    f"This claim has already been reviewed ({claim['status']})."
                )

            conn.execute(
                "UPDATE claims SET status = ? WHERE claim_id = ?",
                (decision, claim_id)
            )
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")


def record_resolution(claim_id, resolution, notes):
    """Complete an Approved claim with a Repair or Replacement."""
    if resolution not in RESOLUTION_TYPES:
        raise WarrantyError("Choose Repair or Replacement.")
    notes = require(notes, "Resolution details")

    try:
        with connect_db() as conn:
            claim = conn.execute(
                "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
            ).fetchone()

            if claim is None:
                raise WarrantyError("Claim record not found.")
            if claim["status"] != "Approved":
                raise WarrantyError("Only approved claims can be completed.")

            conn.execute("""
                UPDATE claims
                SET status = ?, resolution_type = ?, resolution_notes = ?
                WHERE claim_id = ?
            """, ("Completed", resolution, notes, claim_id))
    except sqlite3.Error as error:
        raise WarrantyError(f"Database error: {error}")
