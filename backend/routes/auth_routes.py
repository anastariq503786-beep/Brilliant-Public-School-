from datetime import datetime
from typing import Any, Dict

from backend.auth import (
    AuthError,
    build_clear_cookie,
    build_session_cookie,
    create_session_token,
    hash_password,
    verify_password,
)
from backend.backup import log_audit
from backend.config import ROLE_LABELS, SCHOOL_INFO
from backend.database import get_connection
from backend.router import ResponseData, router
from backend.validators import ValidationError, clean_str, require_fields


def _build_user_profile(conn, user_row) -> Dict[str, Any]:
    role = user_row["role"]
    uid = user_row["id"]
    profile: Dict[str, Any] = {
        "id": uid,
        "username": user_row["username"],
        "email": user_row["email"],
        "role": role,
        "role_label": ROLE_LABELS.get(role, role),
        "full_name": user_row["full_name"],
        "phone": user_row["phone"],
        "avatar_url": user_row["avatar_url"],
        "teacher_id": None,
        "student_id": None,
        "parent_id": None,
    }
    if role == "teacher":
        t = conn.execute("SELECT id, employee_code FROM teachers WHERE user_id = ?", (uid,)).fetchone()
        if t:
            profile["teacher_id"] = t["id"]
            profile["employee_code"] = t["employee_code"]
    elif role == "student":
        s = conn.execute(
            "SELECT id, admission_no, class_id, section_id FROM students WHERE user_id = ?",
            (uid,),
        ).fetchone()
        if s:
            profile["student_id"] = s["id"]
            profile["admission_no"] = s["admission_no"]
            profile["class_id"] = s["class_id"]
            profile["section_id"] = s["section_id"]
    elif role == "parent":
        p = conn.execute("SELECT id FROM parents WHERE user_id = ?", (uid,)).fetchone()
        if p:
            profile["parent_id"] = p["id"]
    return profile


@router.get("/api/school-info")
def get_school_info(ctx: Dict[str, Any]):
    return {"school": SCHOOL_INFO}


@router.post("/api/auth/login")
def login(ctx: Dict[str, Any]):
    data = ctx["body"]
    require_fields(data, ["username", "password"])
    username = clean_str(data.get("username"), 100).lower()
    password = str(data.get("password") or "")
    expected_role = clean_str(data.get("role"), 30)

    with get_connection() as conn:
        user_row = conn.execute(
            "SELECT * FROM users WHERE LOWER(username) = ? OR LOWER(email) = ?",
            (username, username),
        ).fetchone()
        if not user_row or not verify_password(password, user_row["password_hash"]):
            raise AuthError("Invalid username or password.", 401)
        if not user_row["is_active"]:
            raise AuthError("This account has been deactivated. Contact School Admin.", 403)
        if expected_role and user_row["role"] != expected_role:
            raise AuthError(
                f"Account '{user_row['username']}' belongs to role '{ROLE_LABELS.get(user_row['role'])}', not '{ROLE_LABELS.get(expected_role, expected_role)}'.",
                403,
            )

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE users SET last_login = ? WHERE id = ?", (now_str, user_row["id"]))
        profile = _build_user_profile(conn, user_row)
        token = create_session_token(dict(user_row))
        log_audit(
            conn,
            {"uid": user_row["id"], "username": user_row["username"]},
            "LOGIN",
            "auth",
            user_row["id"],
            f"Signed in as {user_row['role']}",
        )

    return ResponseData(
        {"user": profile, "school": SCHOOL_INFO},
        status=200,
        headers={"Set-Cookie": build_session_cookie(token)},
    )


@router.post("/api/auth/logout")
def logout(ctx: Dict[str, Any]):
    user = ctx.get("user")
    if user:
        with get_connection() as conn:
            log_audit(conn, user, "LOGOUT", "auth", user["uid"], "User signed out")
    return ResponseData(
        {"message": "Logged out successfully."},
        status=200,
        headers={"Set-Cookie": build_clear_cookie()},
    )


@router.get("/api/auth/me")
def get_me(ctx: Dict[str, Any]):
    user = ctx.get("user")
    if not user:
        raise AuthError("Not authenticated.", 401)
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (user["uid"],)).fetchone()
        if not row:
            raise AuthError("Session user no longer active.", 401)
        profile = _build_user_profile(conn, row)
    return {"user": profile, "school": SCHOOL_INFO}


@router.post("/api/auth/change-password")
def change_password(ctx: Dict[str, Any]):
    user = ctx.get("user")
    if not user:
        raise AuthError("Authentication required.", 401)
    data = ctx["body"]
    require_fields(data, ["current_password", "new_password"])
    new_pwd = str(data["new_password"])
    if len(new_pwd) < 6:
        raise ValidationError("New password must be at least 6 characters long.", "new_password")

    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["uid"],)).fetchone()
        if not row or not verify_password(str(data["current_password"]), row["password_hash"]):
            raise ValidationError("Current password is incorrect.", "current_password")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new_pwd), user["uid"]),
        )
        log_audit(conn, user, "PASSWORD_CHANGE", "users", user["uid"], "User changed password")
    return {"message": "Password updated successfully."}
