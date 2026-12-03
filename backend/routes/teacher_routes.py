from datetime import date
from typing import Any, Dict

from backend.auth import assert_roles, hash_password
from backend.backup import log_audit
from backend.database import get_connection
from backend.router import router
from backend.routes.student_routes import _save_base64_photo
from backend.validators import (
    ValidationError,
    clean_str,
    require_fields,
    validate_date,
    validate_email,
    validate_float,
    validate_phone,
)


@router.get("/api/teachers")
def list_teachers(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher", "accountant"))
    q = ctx["query"]
    search = clean_str(q.get("search"), 100).lower()
    status = clean_str(q.get("status"), 20)

    sql = "SELECT * FROM teachers WHERE 1=1"
    params = []
    if search:
        like = f"%{search}%"
        sql += " AND (LOWER(full_name) LIKE ? OR LOWER(employee_code) LIKE ? OR LOWER(specialization) LIKE ? OR LOWER(phone) LIKE ?)"
        params.extend([like, like, like, like])
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY employee_code ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        teachers = []
        for r in rows:
            t = dict(r)
            assigned_classes = conn.execute(
                """
                SELECT DISTINCT c.name || ' - ' || sec.name AS label
                FROM sections sec
                JOIN classes c ON c.id = sec.class_id
                WHERE sec.class_teacher_id = ?
                """,
                (t["id"],),
            ).fetchall()
            assigned_subjects = conn.execute(
                """
                SELECT DISTINCT sub.name AS subject_name, c.name AS class_name
                FROM class_subjects cs
                JOIN subjects sub ON sub.id = cs.subject_id
                JOIN classes c ON c.id = cs.class_id
                WHERE cs.teacher_id = ?
                """,
                (t["id"],),
            ).fetchall()
            t["class_teacher_of"] = [x["label"] for x in assigned_classes]
            t["subjects_assigned"] = [f"{x['subject_name']} ({x['class_name']})" for x in assigned_subjects]
            teachers.append(t)
    return {"teachers": teachers}


@router.get("/api/teachers/<int:teacher_id>")
def get_teacher(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher", "accountant"))
    teacher_id = int(ctx["params"]["teacher_id"])
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM teachers WHERE id = ?", (teacher_id,)).fetchone()
        if not row:
            raise ValidationError("Teacher not found.")
        t = dict(row)
        t["class_teacher_of"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT sec.id, c.name AS class_name, sec.name AS section_name, sec.room_number
                FROM sections sec
                JOIN classes c ON c.id = sec.class_id
                WHERE sec.class_teacher_id = ?
                """,
                (teacher_id,),
            ).fetchall()
        ]
        t["subjects_assigned"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT cs.id, c.name AS class_name, sub.code, sub.name AS subject_name
                FROM class_subjects cs
                JOIN classes c ON c.id = cs.class_id
                JOIN subjects sub ON sub.id = cs.subject_id
                WHERE cs.teacher_id = ?
                """,
                (teacher_id,),
            ).fetchall()
        ]
        t["recent_attendance"] = [
            dict(r)
            for r in conn.execute(
                """
                SELECT attendance_date, status, check_in_time, remarks
                FROM teacher_attendance
                WHERE teacher_id = ?
                ORDER BY attendance_date DESC
                LIMIT 15
                """,
                (teacher_id,),
            ).fetchall()
        ]
    return {"teacher": t}


@router.post("/api/teachers")
def create_teacher(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["full_name", "phone", "specialization"])

    full_name = clean_str(data.get("full_name"), 120)
    gender = clean_str(data.get("gender") or "Male", 20)
    dob = validate_date(data.get("dob"), "dob") if data.get("dob") else None
    email = validate_email(data.get("email"), "email")
    phone = validate_phone(data.get("phone"), "phone")
    qualification = clean_str(data.get("qualification"), 120)
    specialization = clean_str(data.get("specialization"), 120)
    joining_date = validate_date(data.get("joining_date") or date.today().isoformat(), "joining_date")
    salary = validate_float(data.get("salary") or 0, "salary", min_val=0)
    address = clean_str(data.get("address"), 250)
    status = clean_str(data.get("status") or "Active", 20)
    photo_url = _save_base64_photo(data.get("photo_data"), "tch")

    with get_connection() as conn:
        emp_code = clean_str(data.get("employee_code"), 30)
        if not emp_code:
            cnt = conn.execute("SELECT COUNT(*) FROM teachers").fetchone()[0] + 1
            emp_code = f"BPS-T-{cnt:03d}"
            while conn.execute("SELECT 1 FROM teachers WHERE employee_code = ?", (emp_code,)).fetchone():
                cnt += 1
                emp_code = f"BPS-T-{cnt:03d}"

        teacher_user_id = None
        if data.get("create_login") and data.get("username"):
            uname = clean_str(data.get("username"), 50).lower()
            pwd = str(data.get("password") or "Teacher@123")
            u_cur = conn.execute(
                """
                INSERT INTO users (username, email, password_hash, role, full_name, phone)
                VALUES (?, ?, ?, 'teacher', ?, ?)
                """,
                (uname, email, hash_password(pwd), full_name, phone),
            )
            teacher_user_id = u_cur.lastrowid

        cur = conn.execute(
            """
            INSERT INTO teachers (
                user_id, employee_code, full_name, gender, dob, email, phone,
                qualification, specialization, joining_date, salary, address, photo_url, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                teacher_user_id,
                emp_code,
                full_name,
                gender,
                dob,
                email,
                phone,
                qualification,
                specialization,
                joining_date,
                salary,
                address,
                photo_url,
                status,
            ),
        )
        new_id = cur.lastrowid
        log_audit(conn, user, "CREATE", "teachers", new_id, f"Added teacher {full_name} ({emp_code})")
        teacher = conn.execute("SELECT * FROM teachers WHERE id = ?", (new_id,)).fetchone()
    return {"teacher": dict(teacher), "message": "Teacher added successfully."}


@router.put("/api/teachers/<int:teacher_id>")
def update_teacher(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    teacher_id = int(ctx["params"]["teacher_id"])
    data = ctx["body"]
    require_fields(data, ["full_name", "phone", "specialization"])

    full_name = clean_str(data.get("full_name"), 120)
    gender = clean_str(data.get("gender") or "Male", 20)
    dob = validate_date(data.get("dob"), "dob") if data.get("dob") else None
    email = validate_email(data.get("email"), "email")
    phone = validate_phone(data.get("phone"), "phone")
    qualification = clean_str(data.get("qualification"), 120)
    specialization = clean_str(data.get("specialization"), 120)
    joining_date = validate_date(data.get("joining_date") or date.today().isoformat(), "joining_date")
    salary = validate_float(data.get("salary") or 0, "salary", min_val=0)
    address = clean_str(data.get("address"), 250)
    status = clean_str(data.get("status") or "Active", 20)
    new_photo = _save_base64_photo(data.get("photo_data"), "tch")

    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM teachers WHERE id = ?", (teacher_id,)).fetchone()
        if not existing:
            raise ValidationError("Teacher not found.")
        photo_url = new_photo if new_photo else existing["photo_url"]
        conn.execute(
            """
            UPDATE teachers SET
                full_name = ?, gender = ?, dob = ?, email = ?, phone = ?,
                qualification = ?, specialization = ?, joining_date = ?,
                salary = ?, address = ?, photo_url = ?, status = ?
            WHERE id = ?
            """,
            (
                full_name,
                gender,
                dob,
                email,
                phone,
                qualification,
                specialization,
                joining_date,
                salary,
                address,
                photo_url,
                status,
                teacher_id,
            ),
        )
        log_audit(conn, user, "UPDATE", "teachers", teacher_id, f"Updated teacher {full_name}")
        updated = conn.execute("SELECT * FROM teachers WHERE id = ?", (teacher_id,)).fetchone()
    return {"teacher": dict(updated), "message": "Teacher profile updated."}


@router.delete("/api/teachers/<int:teacher_id>")
def delete_teacher(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    teacher_id = int(ctx["params"]["teacher_id"])
    with get_connection() as conn:
        existing = conn.execute("SELECT full_name, employee_code FROM teachers WHERE id = ?", (teacher_id,)).fetchone()
        if not existing:
            raise ValidationError("Teacher not found.")
        conn.execute("DELETE FROM teachers WHERE id = ?", (teacher_id,))
        log_audit(conn, user, "DELETE", "teachers", teacher_id, f"Deleted teacher {existing['full_name']} ({existing['employee_code']})")
    return {"message": "Teacher deleted successfully."}
