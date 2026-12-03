from datetime import date
from typing import Any, Dict

from backend.auth import assert_roles
from backend.backup import log_audit
from backend.config import ROLES
from backend.database import get_connection
from backend.router import router
from backend.validators import ValidationError, clean_str, require_fields, validate_date


@router.get("/api/notices")
def list_notices(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ROLES)
    role = user["role"]
    q = ctx["query"]
    search = clean_str(q.get("search"), 100).lower()
    audience_filter = clean_str(q.get("audience"), 20)
    priority_filter = clean_str(q.get("priority"), 20)

    audience_map = {
        "super_admin": ("All", "Students", "Teachers", "Parents", "Staff"),
        "school_admin": ("All", "Students", "Teachers", "Parents", "Staff"),
        "teacher": ("All", "Teachers", "Staff"),
        "accountant": ("All", "Staff"),
        "parent": ("All", "Parents"),
        "student": ("All", "Students"),
    }
    allowed_aud = audience_map[role]
    placeholders = ",".join("?" for _ in allowed_aud)

    sql = f"""
        SELECT n.*, u.full_name AS author_name
        FROM notices n
        LEFT JOIN users u ON u.id = n.created_by
        WHERE n.target_audience IN ({placeholders})
    """
    params: list[Any] = list(allowed_aud)
    if search:
        like = f"%{search}%"
        sql += " AND (LOWER(n.title) LIKE ? OR LOWER(n.content) LIKE ?)"
        params.extend([like, like])
    if audience_filter and audience_filter in allowed_aud:
        sql += " AND n.target_audience = ?"
        params.append(audience_filter)
    if priority_filter:
        sql += " AND n.priority = ?"
        params.append(priority_filter)

    sql += " ORDER BY n.is_pinned DESC, n.publish_date DESC, n.id DESC"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"notices": [dict(r) for r in rows]}


@router.post("/api/notices")
def create_notice(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    data = ctx["body"]
    require_fields(data, ["title", "content"])
    title = clean_str(data.get("title"), 160)
    content = clean_str(data.get("content"), 2000)
    audience = clean_str(data.get("target_audience") or "All", 20)
    if audience not in ("All", "Students", "Teachers", "Parents", "Staff"):
        raise ValidationError("Invalid target audience.", "target_audience")
    priority = clean_str(data.get("priority") or "Normal", 20)
    if priority not in ("Normal", "Important", "Urgent"):
        raise ValidationError("Invalid priority.", "priority")
    publish_date = validate_date(data.get("publish_date") or date.today().isoformat(), "publish_date")
    expiry_date = validate_date(data.get("expiry_date"), "expiry_date") if data.get("expiry_date") else None
    is_pinned = 1 if data.get("is_pinned") else 0

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO notices (title, content, target_audience, priority, publish_date, expiry_date, is_pinned, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, content, audience, priority, publish_date, expiry_date, is_pinned, user["uid"]),
        )
        log_audit(conn, user, "CREATE", "notices", cur.lastrowid, f"Published notice: {title} ({audience})")
    return {"id": cur.lastrowid, "message": "Notice published successfully."}


@router.put("/api/notices/<int:notice_id>")
def update_notice(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    notice_id = int(ctx["params"]["notice_id"])
    data = ctx["body"]
    require_fields(data, ["title", "content"])
    title = clean_str(data.get("title"), 160)
    content = clean_str(data.get("content"), 2000)
    audience = clean_str(data.get("target_audience") or "All", 20)
    priority = clean_str(data.get("priority") or "Normal", 20)
    publish_date = validate_date(data.get("publish_date") or date.today().isoformat(), "publish_date")
    expiry_date = validate_date(data.get("expiry_date"), "expiry_date") if data.get("expiry_date") else None
    is_pinned = 1 if data.get("is_pinned") else 0

    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE notices SET title = ?, content = ?, target_audience = ?, priority = ?,
                publish_date = ?, expiry_date = ?, is_pinned = ?
            WHERE id = ?
            """,
            (title, content, audience, priority, publish_date, expiry_date, is_pinned, notice_id),
        )
        if cur.rowcount == 0:
            raise ValidationError("Notice not found.")
        log_audit(conn, user, "UPDATE", "notices", notice_id, f"Updated notice: {title}")
    return {"message": "Notice updated."}


@router.delete("/api/notices/<int:notice_id>")
def delete_notice(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    notice_id = int(ctx["params"]["notice_id"])
    with get_connection() as conn:
        conn.execute("DELETE FROM notices WHERE id = ?", (notice_id,))
        log_audit(conn, user, "DELETE", "notices", notice_id, "Deleted notice")
    return {"message": "Notice deleted."}
