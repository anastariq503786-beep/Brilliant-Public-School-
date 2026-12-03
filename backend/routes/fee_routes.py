from datetime import date, datetime
from typing import Any, Dict

from backend.auth import AuthError, assert_roles
from backend.backup import log_audit
from backend.config import SCHOOL_INFO
from backend.database import get_connection
from backend.router import router
from backend.validators import ValidationError, clean_str, require_fields, validate_date, validate_float, validate_int


def _sync_overdue_invoices(conn) -> None:
    today_str = date.today().isoformat()
    conn.execute(
        """
        UPDATE fee_invoices
        SET status = 'Overdue'
        WHERE status IN ('Unpaid', 'Partial') AND due_date < ? AND paid_amount < net_amount
        """,
        (today_str,),
    )


@router.get("/api/fees/structures")
def list_fee_structures(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant"))
    class_id = ctx["query"].get("class_id")
    sql = """
        SELECT fs.*, c.name AS class_name
        FROM fee_structures fs
        JOIN classes c ON c.id = fs.class_id
        WHERE 1=1
    """
    params = []
    if class_id:
        sql += " AND fs.class_id = ?"
        params.append(int(class_id))
    sql += " ORDER BY c.numeric_order ASC, fs.fee_type ASC"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"structures": [dict(r) for r in rows]}


@router.post("/api/fees/structures")
def upsert_fee_structure(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant"))
    data = ctx["body"]
    require_fields(data, ["class_id", "fee_type", "amount"])
    class_id = validate_int(data.get("class_id"), "class_id")
    fee_type = clean_str(data.get("fee_type"), 80)
    amount = validate_float(data.get("amount"), "amount", min_val=0)
    frequency = clean_str(data.get("frequency") or "Monthly", 20)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO fee_structures (class_id, fee_type, amount, frequency, is_active)
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT(class_id, fee_type) DO UPDATE SET
                amount = excluded.amount,
                frequency = excluded.frequency,
                is_active = 1
            """,
            (class_id, fee_type, amount, frequency),
        )
        log_audit(conn, user, "UPSERT", "fee_structures", class_id, f"{fee_type}: {amount}")
    return {"message": "Fee structure saved successfully."}


@router.delete("/api/fees/structures/<int:structure_id>")
def delete_fee_structure(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant"))
    structure_id = int(ctx["params"]["structure_id"])
    with get_connection() as conn:
        conn.execute("DELETE FROM fee_structures WHERE id = ?", (structure_id,))
        log_audit(conn, user, "DELETE", "fee_structures", structure_id, "Removed fee structure item")
    return {"message": "Fee structure item removed."}


@router.get("/api/fees/invoices")
def list_invoices(ctx: Dict[str, Any]):
    user = assert_roles(
        ctx.get("user"),
        ("super_admin", "school_admin", "accountant", "parent", "student"),
    )
    q = ctx["query"]
    search = clean_str(q.get("search"), 100).lower()
    class_id = q.get("class_id")
    status = clean_str(q.get("status"), 20)
    month = clean_str(q.get("month"), 7)

    with get_connection() as conn:
        _sync_overdue_invoices(conn)
        sql = """
            SELECT fi.*, s.full_name AS student_name, s.admission_no, s.roll_number,
                   s.guardian_name, s.guardian_phone,
                   c.name AS class_name, sec.name AS section_name
            FROM fee_invoices fi
            JOIN students s ON s.id = fi.student_id
            JOIN classes c ON c.id = fi.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE 1=1
        """
        params: list[Any] = []

        if user["role"] == "student":
            sql += " AND s.user_id = ?"
            params.append(user["uid"])
        elif user["role"] == "parent":
            parent = conn.execute("SELECT id FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
            if not parent:
                return {"invoices": []}
            sql += " AND s.parent_id = ?"
            params.append(parent["id"])

        if search:
            like = f"%{search}%"
            sql += " AND (LOWER(s.full_name) LIKE ? OR LOWER(s.admission_no) LIKE ? OR LOWER(fi.invoice_no) LIKE ?)"
            params.extend([like, like, like])
        if class_id:
            sql += " AND fi.class_id = ?"
            params.append(int(class_id))
        if status:
            sql += " AND fi.status = ?"
            params.append(status)
        if month:
            sql += " AND fi.billing_month = ?"
            params.append(month)

        sql += " ORDER BY fi.created_at DESC, fi.id DESC"
        rows = conn.execute(sql, params).fetchall()
    return {"invoices": [dict(r) for r in rows]}


@router.post("/api/fees/generate")
def generate_monthly_fees(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant"))
    data = ctx["body"]
    require_fields(data, ["billing_month", "due_date"])
    billing_month = clean_str(data.get("billing_month"), 7)
    try:
        dt = datetime.strptime(billing_month, "%Y-%m")
    except ValueError:
        raise ValidationError("Billing month must be in YYYY-MM format.", "billing_month")

    due_date = validate_date(data.get("due_date"), "due_date")
    class_id = int(data["class_id"]) if data.get("class_id") else None
    title = clean_str(data.get("title") or f"{dt.strftime('%B %Y')} Monthly Fee", 120)
    default_discount = validate_float(data.get("discount_amount") or 0, "discount_amount", min_val=0)
    discount_reason = clean_str(data.get("discount_reason"), 120)

    with get_connection() as conn:
        stu_sql = "SELECT id, class_id FROM students WHERE status = 'Active'"
        params: list[Any] = []
        if class_id:
            stu_sql += " AND class_id = ?"
            params.append(class_id)
        students = conn.execute(stu_sql, params).fetchall()
        if not students:
            raise ValidationError("No active students found for the selected scope.")

        created = 0
        skipped = 0
        seq = conn.execute("SELECT COUNT(*) FROM fee_invoices").fetchone()[0] + 1

        for stu in students:
            exists = conn.execute(
                "SELECT 1 FROM fee_invoices WHERE student_id = ? AND billing_month = ? AND title = ?",
                (stu["id"], billing_month, title),
            ).fetchone()
            if exists:
                skipped += 1
                continue

            base_amount = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM fee_structures WHERE class_id = ? AND is_active = 1 AND frequency = 'Monthly'",
                (stu["class_id"],),
            ).fetchone()[0]
            if base_amount <= 0:
                continue

            disc = min(default_discount, base_amount)
            net_amount = round(base_amount - disc, 2)
            inv_no = f"INV-{billing_month.replace('-', '')}-{seq:04d}"
            while conn.execute("SELECT 1 FROM fee_invoices WHERE invoice_no = ?", (inv_no,)).fetchone():
                seq += 1
                inv_no = f"INV-{billing_month.replace('-', '')}-{seq:04d}"
            seq += 1

            status = "Overdue" if due_date < date.today().isoformat() else "Unpaid"
            conn.execute(
                """
                INSERT INTO fee_invoices (
                    invoice_no, student_id, class_id, billing_month, title,
                    base_amount, discount_amount, discount_reason, net_amount, paid_amount, due_date, status, generated_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    inv_no,
                    stu["id"],
                    stu["class_id"],
                    billing_month,
                    title,
                    base_amount,
                    disc,
                    discount_reason,
                    net_amount,
                    due_date,
                    status,
                    user["uid"],
                ),
            )
            created += 1

        log_audit(conn, user, "FEE_GENERATE", "fee_invoices", billing_month, f"Generated {created} invoices, skipped {skipped}")
    return {
        "created": created,
        "skipped": skipped,
        "message": f"Generated {created} fee invoice(s) for {title} ({skipped} already existed).",
    }


@router.put("/api/fees/invoices/<int:invoice_id>")
def update_invoice_adjustments(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant"))
    invoice_id = int(ctx["params"]["invoice_id"])
    data = ctx["body"]
    discount_amount = validate_float(data.get("discount_amount") or 0, "discount_amount", min_val=0)
    discount_reason = clean_str(data.get("discount_reason"), 150)
    late_fine = validate_float(data.get("late_fine") or 0, "late_fine", min_val=0)

    with get_connection() as conn:
        inv = conn.execute("SELECT * FROM fee_invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not inv:
            raise ValidationError("Invoice not found.")
        net = max(0.0, round(inv["base_amount"] - discount_amount + late_fine, 2))
        if net < inv["paid_amount"]:
            raise ValidationError("Net amount cannot be less than already paid amount.")

        if inv["paid_amount"] >= net:
            status = "Paid"
        elif inv["paid_amount"] > 0:
            status = "Overdue" if inv["due_date"] < date.today().isoformat() else "Partial"
        else:
            status = "Overdue" if inv["due_date"] < date.today().isoformat() else "Unpaid"

        conn.execute(
            """
            UPDATE fee_invoices
            SET discount_amount = ?, discount_reason = ?, late_fine = ?, net_amount = ?, status = ?
            WHERE id = ?
            """,
            (discount_amount, discount_reason, late_fine, net, status, invoice_id),
        )
        log_audit(conn, user, "FEE_ADJUST", "fee_invoices", invoice_id, f"Discount {discount_amount}, Fine {late_fine}")
    return {"message": "Invoice adjustments updated."}


@router.post("/api/fees/pay")
def collect_fee_payment(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant"))
    data = ctx["body"]
    require_fields(data, ["invoice_id", "amount_paid", "payment_method"])
    invoice_id = validate_int(data.get("invoice_id"), "invoice_id")
    amount_paid = validate_float(data.get("amount_paid"), "amount_paid", min_val=0.01)
    method = clean_str(data.get("payment_method"), 30)
    if method not in ("Cash", "Bank Transfer", "Card", "Cheque", "Online"):
        raise ValidationError("Invalid payment method.", "payment_method")
    payment_date = validate_date(data.get("payment_date") or date.today().isoformat(), "payment_date")
    reference_no = clean_str(data.get("reference_no"), 60)
    remarks = clean_str(data.get("remarks"), 200)

    with get_connection() as conn:
        inv = conn.execute("SELECT * FROM fee_invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not inv:
            raise ValidationError("Invoice not found.")
        balance = round(inv["net_amount"] - inv["paid_amount"], 2)
        if balance <= 0:
            raise ValidationError("This invoice is already fully paid.")
        if amount_paid > balance + 0.01:
            raise ValidationError(f"Payment amount exceeds remaining balance (${balance:.2f}).", "amount_paid")

        seq = conn.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0] + 1
        receipt_no = f"RCPT-{seq:05d}"
        while conn.execute("SELECT 1 FROM fee_payments WHERE receipt_no = ?", (receipt_no,)).fetchone():
            seq += 1
            receipt_no = f"RCPT-{seq:05d}"

        cur = conn.execute(
            """
            INSERT INTO fee_payments (
                receipt_no, invoice_id, student_id, amount_paid, payment_method,
                reference_no, payment_date, remarks, collected_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (receipt_no, invoice_id, inv["student_id"], amount_paid, method, reference_no, payment_date, remarks, user["uid"]),
        )
        new_paid = round(inv["paid_amount"] + amount_paid, 2)
        new_status = "Paid" if new_paid >= inv["net_amount"] - 0.01 else "Partial"
        conn.execute(
            "UPDATE fee_invoices SET paid_amount = ?, status = ? WHERE id = ?",
            (new_paid, new_status, invoice_id),
        )
        log_audit(conn, user, "FEE_PAYMENT", "fee_payments", cur.lastrowid, f"Collected {amount_paid} for {inv['invoice_no']} ({receipt_no})")
    return {
        "payment_id": cur.lastrowid,
        "receipt_no": receipt_no,
        "message": f"Payment recorded successfully. Receipt: {receipt_no}",
    }


@router.get("/api/fees/payments")
def list_payments(ctx: Dict[str, Any]):
    user = assert_roles(
        ctx.get("user"),
        ("super_admin", "school_admin", "accountant", "parent", "student"),
    )
    search = clean_str(ctx["query"].get("search"), 100).lower()
    with get_connection() as conn:
        sql = """
            SELECT fp.*, fi.invoice_no, fi.title AS invoice_title, fi.billing_month,
                   s.full_name AS student_name, s.admission_no,
                   c.name AS class_name, u.full_name AS collected_by_name
            FROM fee_payments fp
            JOIN fee_invoices fi ON fi.id = fp.invoice_id
            JOIN students s ON s.id = fp.student_id
            JOIN classes c ON c.id = s.class_id
            LEFT JOIN users u ON u.id = fp.collected_by
            WHERE 1=1
        """
        params: list[Any] = []
        if user["role"] == "student":
            sql += " AND s.user_id = ?"
            params.append(user["uid"])
        elif user["role"] == "parent":
            parent = conn.execute("SELECT id FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
            if not parent:
                return {"payments": []}
            sql += " AND s.parent_id = ?"
            params.append(parent["id"])

        if search:
            like = f"%{search}%"
            sql += " AND (LOWER(fp.receipt_no) LIKE ? OR LOWER(fi.invoice_no) LIKE ? OR LOWER(s.full_name) LIKE ?)"
            params.extend([like, like, like])
        sql += " ORDER BY fp.payment_date DESC, fp.id DESC"
        rows = conn.execute(sql, params).fetchall()
    return {"payments": [dict(r) for r in rows]}


@router.get("/api/fees/receipt/<int:payment_id>")
def get_receipt(ctx: Dict[str, Any]):
    user = assert_roles(
        ctx.get("user"),
        ("super_admin", "school_admin", "accountant", "parent", "student"),
    )
    payment_id = int(ctx["params"]["payment_id"])
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT fp.*, fi.invoice_no, fi.title AS invoice_title, fi.billing_month,
                   fi.base_amount, fi.discount_amount, fi.discount_reason, fi.late_fine,
                   fi.net_amount, fi.paid_amount AS total_paid_on_invoice, fi.status AS invoice_status,
                   s.id AS stu_id, s.user_id AS stu_user_id, s.parent_id AS stu_parent_id,
                   s.full_name AS student_name, s.admission_no, s.roll_number, s.guardian_name,
                   c.name AS class_name, sec.name AS section_name,
                   u.full_name AS collected_by_name
            FROM fee_payments fp
            JOIN fee_invoices fi ON fi.id = fp.invoice_id
            JOIN students s ON s.id = fp.student_id
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN users u ON u.id = fp.collected_by
            WHERE fp.id = ?
            """,
            (payment_id,),
        ).fetchone()
        if not row:
            raise ValidationError("Receipt not found.")
        if user["role"] == "student" and row["stu_user_id"] != user["uid"]:
            raise AuthError("Access denied.", 403)
        if user["role"] == "parent":
            parent = conn.execute("SELECT id FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
            if not parent or row["stu_parent_id"] != parent["id"]:
                raise AuthError("Access denied.", 403)
    return {"receipt": dict(row), "school": SCHOOL_INFO}
