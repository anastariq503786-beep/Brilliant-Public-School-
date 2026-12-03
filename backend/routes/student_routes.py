import base64
import os
import re
import secrets
from datetime import date
from typing import Any, Dict, Optional

from backend.auth import AuthError, assert_roles, hash_password
from backend.backup import log_audit
from backend.config import UPLOAD_DIR, ensure_directories
from backend.database import get_connection
from backend.router import router
from backend.validators import (
    ValidationError,
    clean_str,
    require_fields,
    validate_date,
    validate_email,
    validate_int,
    validate_phone,
)


def _save_base64_photo(data_url: Optional[str], prefix: str) -> Optional[str]:
    if not data_url:
        return None
    if not isinstance(data_url, str) or not data_url.startswith("data:image/"):
        return None
    match = re.match(r"^data:image/(png|jpeg|jpg|webp);base64,(.+)$", data_url, re.IGNORECASE)
    if not match:
        raise ValidationError("Unsupported photo format. Use PNG, JPG, or WEBP.", "photo")
    ext = match.group(1).lower()
    if ext == "jpeg":
        ext = "jpg"
    raw = base64.b64decode(match.group(2))
    if len(raw) > 2 * 1024 * 1024:
        raise ValidationError("Photo size must be under 2 MB.", "photo")
    ensure_directories()
    fname = f"{prefix}_{secrets.token_hex(6)}.{ext}"
    fpath = os.path.join(UPLOAD_DIR, fname)
    with open(fpath, "wb") as fh:
        fh.write(raw)
    return f"/uploads/{fname}"


@router.get("/api/students")
def list_students(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher", "accountant"))
    q = ctx["query"]
    search = clean_str(q.get("search"), 100).lower()
    class_id = clean_str(q.get("class_id"), 20)
    section_id = clean_str(q.get("section_id"), 20)
    status = clean_str(q.get("status"), 20)

    sql = """
        SELECT s.*, c.name AS class_name, sec.name AS section_name
        FROM students s
        JOIN classes c ON c.id = s.class_id
        JOIN sections sec ON sec.id = s.section_id
        WHERE 1=1
    """
    params = []
    if search:
        like = f"%{search}%"
        sql += " AND (LOWER(s.full_name) LIKE ? OR LOWER(s.admission_no) LIKE ? OR LOWER(s.roll_number) LIKE ? OR LOWER(s.guardian_name) LIKE ? OR LOWER(s.guardian_phone) LIKE ?)"
        params.extend([like, like, like, like, like])
    if class_id:
        sql += " AND s.class_id = ?"
        params.append(int(class_id))
    if section_id:
        sql += " AND s.section_id = ?"
        params.append(int(section_id))
    if status:
        sql += " AND s.status = ?"
        params.append(status)

    sql += " ORDER BY c.numeric_order ASC, sec.name ASC, CAST(s.roll_number AS INTEGER) ASC, s.full_name ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"students": [dict(r) for r in rows]}


@router.get("/api/students/<int:student_id>")
def get_student(ctx: Dict[str, Any]):
    user = assert_roles(
        ctx.get("user"),
        ("super_admin", "school_admin", "teacher", "accountant", "student", "parent"),
    )
    student_id = int(ctx["params"]["student_id"])
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT s.*, c.name AS class_name, sec.name AS section_name,
                   t.full_name AS class_teacher_name
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN teachers t ON t.id = sec.class_teacher_id
            WHERE s.id = ?
            """,
            (student_id,),
        ).fetchone()
        if not row:
            raise ValidationError("Student not found.")

        if user["role"] == "student" and row["user_id"] != user["uid"]:
            raise AuthError("You can only view your own student profile.", 403)
        if user["role"] == "parent":
            parent = conn.execute("SELECT id FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
            if not parent or row["parent_id"] != parent["id"]:
                raise AuthError("You can only view your own child's profile.", 403)

    return {"student": dict(row)}


@router.post("/api/students")
def create_student(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(
        data,
        ["full_name", "gender", "dob", "class_id", "section_id", "roll_number", "guardian_name", "guardian_phone", "address"],
    )

    full_name = clean_str(data.get("full_name"), 120)
    gender = clean_str(data.get("gender"), 20)
    if gender not in ("Male", "Female", "Other"):
        raise ValidationError("Invalid gender selection.", "gender")
    dob = validate_date(data.get("dob"), "dob")
    class_id = validate_int(data.get("class_id"), "class_id")
    section_id = validate_int(data.get("section_id"), "section_id")
    roll_number = clean_str(data.get("roll_number"), 20)
    admission_date = validate_date(data.get("admission_date") or date.today().isoformat(), "admission_date")
    guardian_name = clean_str(data.get("guardian_name"), 120)
    guardian_relation = clean_str(data.get("guardian_relation") or "Father", 40)
    guardian_phone = validate_phone(data.get("guardian_phone"), "guardian_phone")
    guardian_email = validate_email(data.get("guardian_email"), "guardian_email")
    address = clean_str(data.get("address"), 300)
    blood_group = clean_str(data.get("blood_group"), 10)
    emergency_contact = clean_str(data.get("emergency_contact"), 40)
    medical_notes = clean_str(data.get("medical_notes"), 300)
    previous_school = clean_str(data.get("previous_school"), 150)
    status = clean_str(data.get("status") or "Active", 20)
    photo_url = _save_base64_photo(data.get("photo_data"), "stu")

    with get_connection() as conn:
        sec = conn.execute(
            "SELECT id FROM sections WHERE id = ? AND class_id = ?",
            (section_id, class_id),
        ).fetchone()
        if not sec:
            raise ValidationError("Selected section does not belong to the chosen class.", "section_id")

        admission_no = clean_str(data.get("admission_no"), 40)
        if not admission_no:
            count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0] + 1
            admission_no = f"BPS-{date.today().year}-{count:03d}"
            while conn.execute("SELECT 1 FROM students WHERE admission_no = ?", (admission_no,)).fetchone():
                count += 1
                admission_no = f"BPS-{date.today().year}-{count:03d}"

        # Link or create parent record
        parent_id = data.get("parent_id")
        if not parent_id:
            existing_parent = conn.execute(
                "SELECT id FROM parents WHERE phone = ? AND LOWER(full_name) = ?",
                (guardian_phone, guardian_name.lower()),
            ).fetchone()
            if existing_parent:
                parent_id = existing_parent["id"]
            else:
                p_user_id = None
                if data.get("create_parent_account") and data.get("parent_username"):
                    p_uname = clean_str(data.get("parent_username"), 50).lower()
                    p_pwd = str(data.get("parent_password") or "Parent@123")
                    p_cur = conn.execute(
                        """
                        INSERT INTO users (username, email, password_hash, role, full_name, phone)
                        VALUES (?, ?, ?, 'parent', ?, ?)
                        """,
                        (p_uname, guardian_email, hash_password(p_pwd), guardian_name, guardian_phone),
                    )
                    p_user_id = p_cur.lastrowid
                cur_p = conn.execute(
                    """
                    INSERT INTO parents (user_id, full_name, relation_type, phone, email, address)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (p_user_id, guardian_name, guardian_relation, guardian_phone, guardian_email, address),
                )
                parent_id = cur_p.lastrowid

        student_user_id = None
        if data.get("create_student_account") and data.get("student_username"):
            s_uname = clean_str(data.get("student_username"), 50).lower()
            s_pwd = str(data.get("student_password") or "Student@123")
            s_cur = conn.execute(
                """
                INSERT INTO users (username, password_hash, role, full_name, phone)
                VALUES (?, ?, 'student', ?, ?)
                """,
                (s_uname, hash_password(s_pwd), full_name, guardian_phone),
            )
            student_user_id = s_cur.lastrowid

        cur = conn.execute(
            """
            INSERT INTO students (
                user_id, parent_id, admission_no, roll_number, full_name, gender, dob,
                blood_group, class_id, section_id, admission_date, guardian_name,
                guardian_relation, guardian_phone, guardian_email, address,
                emergency_contact, medical_notes, previous_school, photo_url, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_user_id,
                parent_id,
                admission_no,
                roll_number,
                full_name,
                gender,
                dob,
                blood_group,
                class_id,
                section_id,
                admission_date,
                guardian_name,
                guardian_relation,
                guardian_phone,
                guardian_email,
                address,
                emergency_contact,
                medical_notes,
                previous_school,
                photo_url,
                status,
            ),
        )
        new_id = cur.lastrowid
        log_audit(conn, user, "CREATE", "students", new_id, f"Admitted student {full_name} ({admission_no})")
        student = conn.execute(
            """
            SELECT s.*, c.name AS class_name, sec.name AS section_name
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE s.id = ?
            """,
            (new_id,),
        ).fetchone()
    return {"student": dict(student), "message": "Student admitted successfully."}


@router.put("/api/students/<int:student_id>")
def update_student(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    student_id = int(ctx["params"]["student_id"])
    data = ctx["body"]
    require_fields(
        data,
        ["full_name", "gender", "dob", "class_id", "section_id", "roll_number", "guardian_name", "guardian_phone", "address"],
    )

    full_name = clean_str(data.get("full_name"), 120)
    gender = clean_str(data.get("gender"), 20)
    dob = validate_date(data.get("dob"), "dob")
    class_id = validate_int(data.get("class_id"), "class_id")
    section_id = validate_int(data.get("section_id"), "section_id")
    roll_number = clean_str(data.get("roll_number"), 20)
    guardian_name = clean_str(data.get("guardian_name"), 120)
    guardian_relation = clean_str(data.get("guardian_relation") or "Father", 40)
    guardian_phone = validate_phone(data.get("guardian_phone"), "guardian_phone")
    guardian_email = validate_email(data.get("guardian_email"), "guardian_email")
    address = clean_str(data.get("address"), 300)
    blood_group = clean_str(data.get("blood_group"), 10)
    emergency_contact = clean_str(data.get("emergency_contact"), 40)
    medical_notes = clean_str(data.get("medical_notes"), 300)
    previous_school = clean_str(data.get("previous_school"), 150)
    status = clean_str(data.get("status") or "Active", 20)
    new_photo = _save_base64_photo(data.get("photo_data"), "stu")

    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not existing:
            raise ValidationError("Student not found.")
        sec = conn.execute(
            "SELECT id FROM sections WHERE id = ? AND class_id = ?",
            (section_id, class_id),
        ).fetchone()
        if not sec:
            raise ValidationError("Selected section does not belong to the chosen class.", "section_id")

        photo_url = new_photo if new_photo else existing["photo_url"]
        conn.execute(
            """
            UPDATE students SET
                roll_number = ?, full_name = ?, gender = ?, dob = ?, blood_group = ?,
                class_id = ?, section_id = ?, guardian_name = ?, guardian_relation = ?,
                guardian_phone = ?, guardian_email = ?, address = ?, emergency_contact = ?,
                medical_notes = ?, previous_school = ?, photo_url = ?, status = ?
            WHERE id = ?
            """,
            (
                roll_number,
                full_name,
                gender,
                dob,
                blood_group,
                class_id,
                section_id,
                guardian_name,
                guardian_relation,
                guardian_phone,
                guardian_email,
                address,
                emergency_contact,
                medical_notes,
                previous_school,
                photo_url,
                status,
                student_id,
            ),
        )
        log_audit(conn, user, "UPDATE", "students", student_id, f"Updated student {full_name}")
        updated = conn.execute(
            """
            SELECT s.*, c.name AS class_name, sec.name AS section_name
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE s.id = ?
            """,
            (student_id,),
        ).fetchone()
    return {"student": dict(updated), "message": "Student profile updated."}


@router.delete("/api/students/<int:student_id>")
def delete_student(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    student_id = int(ctx["params"]["student_id"])
    with get_connection() as conn:
        existing = conn.execute("SELECT full_name, admission_no FROM students WHERE id = ?", (student_id,)).fetchone()
        if not existing:
            raise ValidationError("Student not found.")
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        log_audit(conn, user, "DELETE", "students", student_id, f"Deleted student {existing['full_name']} ({existing['admission_no']})")
    return {"message": "Student deleted successfully."}
