from typing import Any, Dict

from backend.auth import AuthError, assert_roles, hash_password
from backend.backup import create_backup, get_backup_path, list_backups, log_audit, restore_backup
from backend.config import ROLES, ROLE_LABELS
from backend.database import get_connection
from backend.router import ResponseData, router
from backend.validators import ValidationError, clean_str, require_fields, validate_email, validate_phone


@router.get("/api/users")
def list_users(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    search = clean_str(ctx["query"].get("search"), 100).lower()
    role_filter = clean_str(ctx["query"].get("role"), 30)

    sql = """
        SELECT id, username, email, role, full_name, phone, is_active, last_login, created_at
        FROM users
        WHERE 1=1
    """
    params = []
    if search:
        like = f"%{search}%"
        sql += " AND (LOWER(username) LIKE ? OR LOWER(full_name) LIKE ? OR LOWER(COALESCE(email,'')) LIKE ?)"
        params.extend([like, like, like])
    if role_filter:
        sql += " AND role = ?"
        params.append(role_filter)
    sql += " ORDER BY id ASC"

    with get_connection() as conn:
        rows = []
        for r in conn.execute(sql, params).fetchall():
            item = dict(r)
            item["role_label"] = ROLE_LABELS.get(item["role"], item["role"])
            rows.append(item)
    return {"users": rows}


@router.post("/api/users")
def create_user(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["username", "password", "role", "full_name"])
    username = clean_str(data.get("username"), 50).lower()
    password = str(data.get("password"))
    if len(password) < 6:
        raise ValidationError("Password must be at least 6 characters long.", "password")
    role = clean_str(data.get("role"), 30)
    if role not in ROLES:
        raise ValidationError("Invalid role.", "role")
    if role == "super_admin" and user["role"] != "super_admin":
        raise AuthError("Only Super Admin can create Super Admin accounts.", 403)

    full_name = clean_str(data.get("full_name"), 120)
    email = validate_email(data.get("email"), "email")
    phone = validate_phone(data.get("phone"), "phone", required=False)

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO users (username, email, password_hash, role, full_name, phone)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (username, email, hash_password(password), role, full_name, phone),
        )
        log_audit(conn, user, "CREATE", "users", cur.lastrowid, f"Created user {username} ({role})")
    return {"id": cur.lastrowid, "message": f"User '{username}' created."}


@router.put("/api/users/<int:user_id>")
def update_user(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    target_id = int(ctx["params"]["user_id"])
    data = ctx["body"]

    with get_connection() as conn:
        target = conn.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
        if not target:
            raise ValidationError("User not found.")
        if target["role"] == "super_admin" and user["role"] != "super_admin":
            raise AuthError("Only Super Admin can modify Super Admin accounts.", 403)

        full_name = clean_str(data.get("full_name") or target["full_name"], 120)
        email = validate_email(data.get("email"), "email") if "email" in data else target["email"]
        phone = clean_str(data.get("phone"), 30) if "phone" in data else target["phone"]
        role = clean_str(data.get("role") or target["role"], 30)
        if role not in ROLES:
            raise ValidationError("Invalid role.")
        if role == "super_admin" and user["role"] != "super_admin":
            raise AuthError("Only Super Admin can assign Super Admin role.", 403)
        is_active = 1 if data.get("is_active", target["is_active"]) else 0
        if target_id == user["uid"] and not is_active:
            raise ValidationError("You cannot deactivate your own account.")

        conn.execute(
            "UPDATE users SET full_name = ?, email = ?, phone = ?, role = ?, is_active = ? WHERE id = ?",
            (full_name, email, phone, role, is_active, target_id),
        )
        if data.get("new_password"):
            pwd = str(data["new_password"])
            if len(pwd) < 6:
                raise ValidationError("New password must be at least 6 characters.", "new_password")
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(pwd), target_id))

        log_audit(conn, user, "UPDATE", "users", target_id, f"Updated user {target['username']}")
    return {"message": "User account updated."}


@router.delete("/api/users/<int:user_id>")
def delete_user(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin",))
    target_id = int(ctx["params"]["user_id"])
    if target_id == user["uid"]:
        raise ValidationError("You cannot delete your own account.")
    with get_connection() as conn:
        target = conn.execute("SELECT username FROM users WHERE id = ?", (target_id,)).fetchone()
        if not target:
            raise ValidationError("User not found.")
        conn.execute("DELETE FROM users WHERE id = ?", (target_id,))
        log_audit(conn, user, "DELETE", "users", target_id, f"Deleted user {target['username']}")
    return {"message": "User deleted."}


@router.get("/api/backups")
def get_backups(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    return {"backups": list_backups()}


@router.post("/api/backups")
def trigger_backup(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    info = create_backup(user, backup_type="Manual")
    return {"backup": info, "message": f"Database backup created: {info['filename']}"}


@router.get("/api/backups/download/<filename>")
def download_backup(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    filename = ctx["params"]["filename"]
    try:
        path = get_backup_path(filename)
    except FileNotFoundError:
        raise ValidationError("Backup file not found.")
    except ValueError as exc:
        raise ValidationError(str(exc))

    with open(path, "rb") as fh:
        data = fh.read()
    return ResponseData(
        data,
        status=200,
        content_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/api/backups/restore")
def restore_from_backup(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin",))
    data = ctx["body"]
    require_fields(data, ["filename"])
    filename = clean_str(data.get("filename"), 120)
    try:
        res = restore_backup(filename, user)
    except (ValueError, FileNotFoundError) as exc:
        raise ValidationError(str(exc))
    return {"result": res, "message": f"Database safely restored from {filename} (pre-restore snapshot saved)."}


@router.get("/api/audit-logs")
def get_audit_logs(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    search = clean_str(ctx["query"].get("search"), 100).lower()
    sql = "SELECT * FROM audit_logs WHERE 1=1"
    params = []
    if search:
        like = f"%{search}%"
        sql += " AND (LOWER(COALESCE(username,'')) LIKE ? OR LOWER(action) LIKE ? OR LOWER(entity) LIKE ? OR LOWER(COALESCE(details,'')) LIKE ?)"
        params.extend([like, like, like, like])
    sql += " ORDER BY id DESC LIMIT 120"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"logs": [dict(r) for r in rows]}
