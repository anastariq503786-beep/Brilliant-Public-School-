from typing import Any, Dict

from backend.auth import assert_roles
from backend.backup import log_audit
from backend.config import ROLES
from backend.database import get_connection
from backend.router import router
from backend.validators import ValidationError, clean_str, require_fields, validate_int


@router.get("/api/classes")
def list_classes(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ROLES)
    search = clean_str(ctx["query"].get("search"), 100).lower()
    with get_connection() as conn:
        sql = "SELECT * FROM classes"
        params = []
        if search:
            sql += " WHERE LOWER(name) LIKE ? OR LOWER(COALESCE(description,'')) LIKE ?"
            params.extend([f"%{search}%", f"%{search}%"])
        sql += " ORDER BY numeric_order ASC, name ASC"
        classes = [dict(r) for r in conn.execute(sql, params).fetchall()]

        for c in classes:
            c["sections"] = [
                dict(s)
                for s in conn.execute(
                    """
                    SELECT sec.*, t.full_name AS class_teacher_name,
                           (SELECT COUNT(*) FROM students st WHERE st.section_id = sec.id AND st.status = 'Active') AS student_count
                    FROM sections sec
                    LEFT JOIN teachers t ON t.id = sec.class_teacher_id
                    WHERE sec.class_id = ?
                    ORDER BY sec.name ASC
                    """,
                    (c["id"],),
                ).fetchall()
            ]
            c["subjects"] = [
                dict(sub)
                for sub in conn.execute(
                    """
                    SELECT cs.id, cs.subject_id, cs.teacher_id, cs.section_id,
                           s.code AS subject_code, s.name AS subject_name,
                           t.full_name AS teacher_name
                    FROM class_subjects cs
                    JOIN subjects s ON s.id = cs.subject_id
                    LEFT JOIN teachers t ON t.id = cs.teacher_id
                    WHERE cs.class_id = ?
                    ORDER BY s.name ASC
                    """,
                    (c["id"],),
                ).fetchall()
            ]
            c["total_students"] = sum(s["student_count"] for s in c["sections"])
    return {"classes": classes}


@router.post("/api/classes")
def create_class(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["name"])
    name = clean_str(data.get("name"), 60)
    numeric_order = validate_int(data.get("numeric_order") or 1, "numeric_order", min_val=1, max_val=20)
    description = clean_str(data.get("description"), 200)
    default_section = clean_str(data.get("default_section") or "A", 10)

    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO classes (name, numeric_order, description) VALUES (?, ?, ?)",
            (name, numeric_order, description),
        )
        class_id = cur.lastrowid
        if default_section:
            conn.execute(
                "INSERT INTO sections (class_id, name, capacity) VALUES (?, ?, 40)",
                (class_id, default_section),
            )
        log_audit(conn, user, "CREATE", "classes", class_id, f"Created class {name}")
    return {"id": class_id, "message": f"Class '{name}' created successfully."}


@router.put("/api/classes/<int:class_id>")
def update_class(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    class_id = int(ctx["params"]["class_id"])
    data = ctx["body"]
    require_fields(data, ["name"])
    name = clean_str(data.get("name"), 60)
    numeric_order = validate_int(data.get("numeric_order") or 1, "numeric_order", min_val=1, max_val=20)
    description = clean_str(data.get("description"), 200)

    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE classes SET name = ?, numeric_order = ?, description = ? WHERE id = ?",
            (name, numeric_order, description, class_id),
        )
        if cur.rowcount == 0:
            raise ValidationError("Class not found.")
        log_audit(conn, user, "UPDATE", "classes", class_id, f"Updated class {name}")
    return {"message": "Class updated successfully."}


@router.delete("/api/classes/<int:class_id>")
def delete_class(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    class_id = int(ctx["params"]["class_id"])
    with get_connection() as conn:
        stu_cnt = conn.execute("SELECT COUNT(*) FROM students WHERE class_id = ?", (class_id,)).fetchone()[0]
        if stu_cnt > 0:
            raise ValidationError(f"Cannot delete class with {stu_cnt} enrolled students. Reassign or promote them first.")
        conn.execute("DELETE FROM classes WHERE id = ?", (class_id,))
        log_audit(conn, user, "DELETE", "classes", class_id, "Deleted class")
    return {"message": "Class deleted."}


@router.post("/api/sections")
def create_section(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["class_id", "name"])
    class_id = validate_int(data.get("class_id"), "class_id")
    name = clean_str(data.get("name"), 20)
    capacity = validate_int(data.get("capacity") or 40, "capacity", min_val=1, max_val=200)
    teacher_id = int(data["class_teacher_id"]) if data.get("class_teacher_id") else None
    room_number = clean_str(data.get("room_number"), 30)

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO sections (class_id, name, capacity, class_teacher_id, room_number)
            VALUES (?, ?, ?, ?, ?)
            """,
            (class_id, name, capacity, teacher_id, room_number),
        )
        log_audit(conn, user, "CREATE", "sections", cur.lastrowid, f"Added section {name} to class {class_id}")
    return {"id": cur.lastrowid, "message": "Section created successfully."}


@router.put("/api/sections/<int:section_id>")
def update_section(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    section_id = int(ctx["params"]["section_id"])
    data = ctx["body"]
    require_fields(data, ["name"])
    name = clean_str(data.get("name"), 20)
    capacity = validate_int(data.get("capacity") or 40, "capacity", min_val=1, max_val=200)
    teacher_id = int(data["class_teacher_id"]) if data.get("class_teacher_id") else None
    room_number = clean_str(data.get("room_number"), 30)

    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE sections SET name = ?, capacity = ?, class_teacher_id = ?, room_number = ?
            WHERE id = ?
            """,
            (name, capacity, teacher_id, room_number, section_id),
        )
        if cur.rowcount == 0:
            raise ValidationError("Section not found.")
        log_audit(conn, user, "UPDATE", "sections", section_id, f"Updated section {name}")
    return {"message": "Section updated."}


@router.delete("/api/sections/<int:section_id>")
def delete_section(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    section_id = int(ctx["params"]["section_id"])
    with get_connection() as conn:
        stu_cnt = conn.execute("SELECT COUNT(*) FROM students WHERE section_id = ?", (section_id,)).fetchone()[0]
        if stu_cnt > 0:
            raise ValidationError(f"Cannot delete section with {stu_cnt} enrolled students.")
        conn.execute("DELETE FROM sections WHERE id = ?", (section_id,))
        log_audit(conn, user, "DELETE", "sections", section_id, "Deleted section")
    return {"message": "Section deleted."}


@router.get("/api/subjects")
def list_subjects(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ROLES)
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM subjects ORDER BY name ASC").fetchall()
    return {"subjects": [dict(r) for r in rows]}


@router.post("/api/subjects")
def create_subject(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["code", "name"])
    code = clean_str(data.get("code"), 20).upper()
    name = clean_str(data.get("name"), 100)
    desc = clean_str(data.get("description"), 200)
    with get_connection() as conn:
        cur = conn.execute("INSERT INTO subjects (code, name, description) VALUES (?, ?, ?)", (code, name, desc))
        log_audit(conn, user, "CREATE", "subjects", cur.lastrowid, f"Created subject {code} - {name}")
    return {"id": cur.lastrowid, "message": "Subject created."}


@router.delete("/api/subjects/<int:subject_id>")
def delete_subject(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    subject_id = int(ctx["params"]["subject_id"])
    with get_connection() as conn:
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        log_audit(conn, user, "DELETE", "subjects", subject_id, "Deleted subject")
    return {"message": "Subject deleted."}


@router.get("/api/class-subjects")
def list_class_subjects(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ROLES)
    class_id = ctx["query"].get("class_id")
    sql = """
        SELECT cs.*, c.name AS class_name, sub.code AS subject_code, sub.name AS subject_name,
               t.full_name AS teacher_name
        FROM class_subjects cs
        JOIN classes c ON c.id = cs.class_id
        JOIN subjects sub ON sub.id = cs.subject_id
        LEFT JOIN teachers t ON t.id = cs.teacher_id
    """
    params = []
    if class_id:
        sql += " WHERE cs.class_id = ?"
        params.append(int(class_id))
    sql += " ORDER BY c.numeric_order ASC, sub.name ASC"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"assignments": [dict(r) for r in rows]}


@router.post("/api/class-subjects")
def assign_class_subject(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["class_id", "subject_id"])
    class_id = validate_int(data.get("class_id"), "class_id")
    subject_id = validate_int(data.get("subject_id"), "subject_id")
    teacher_id = int(data["teacher_id"]) if data.get("teacher_id") else None

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM class_subjects WHERE class_id = ? AND section_id IS NULL AND subject_id = ?",
            (class_id, subject_id),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE class_subjects SET teacher_id = ? WHERE id = ?",
                (teacher_id, existing["id"]),
            )
            msg = "Updated subject teacher assignment."
        else:
            conn.execute(
                "INSERT INTO class_subjects (class_id, section_id, subject_id, teacher_id) VALUES (?, NULL, ?, ?)",
                (class_id, subject_id, teacher_id),
            )
            msg = "Assigned subject to class."
        log_audit(conn, user, "ASSIGN", "class_subjects", class_id, msg)
    return {"message": msg}


@router.delete("/api/class-subjects/<int:assign_id>")
def delete_class_subject(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    assign_id = int(ctx["params"]["assign_id"])
    with get_connection() as conn:
        conn.execute("DELETE FROM class_subjects WHERE id = ?", (assign_id,))
        log_audit(conn, user, "DELETE", "class_subjects", assign_id, "Removed subject assignment")
    return {"message": "Subject assignment removed."}


@router.get("/api/promotions")
def list_promotions(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.*, s.full_name AS student_name, s.admission_no,
                   fc.name AS from_class, fs.name AS from_section,
                   tc.name AS to_class, ts.name AS to_section,
                   u.full_name AS promoted_by_name
            FROM student_promotions p
            JOIN students s ON s.id = p.student_id
            JOIN classes fc ON fc.id = p.from_class_id
            JOIN sections fs ON fs.id = p.from_section_id
            JOIN classes tc ON tc.id = p.to_class_id
            JOIN sections ts ON ts.id = p.to_section_id
            LEFT JOIN users u ON u.id = p.promoted_by
            ORDER BY p.promoted_at DESC
            LIMIT 100
            """
        ).fetchall()
    return {"promotions": [dict(r) for r in rows]}


@router.post("/api/promotions")
def promote_students(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["student_ids", "to_class_id", "to_section_id"])
    student_ids = data.get("student_ids") or []
    if not isinstance(student_ids, list) or not student_ids:
        raise ValidationError("Select at least one student to promote.", "student_ids")

    to_class_id = validate_int(data.get("to_class_id"), "to_class_id")
    to_section_id = validate_int(data.get("to_section_id"), "to_section_id")
    academic_year = clean_str(data.get("academic_year") or "2026-2027", 30)
    remarks = clean_str(data.get("remarks") or "Annual Class Promotion", 200)

    with get_connection() as conn:
        sec = conn.execute(
            "SELECT id FROM sections WHERE id = ? AND class_id = ?",
            (to_section_id, to_class_id),
        ).fetchone()
        if not sec:
            raise ValidationError("Target section does not belong to target class.", "to_section_id")

        promoted_count = 0
        for sid in student_ids:
            st = conn.execute("SELECT id, class_id, section_id FROM students WHERE id = ?", (int(sid),)).fetchone()
            if not st:
                continue
            conn.execute(
                """
                INSERT INTO student_promotions (
                    student_id, from_class_id, from_section_id, to_class_id, to_section_id,
                    academic_year, promoted_by, remarks
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (st["id"], st["class_id"], st["section_id"], to_class_id, to_section_id, academic_year, user["uid"], remarks),
            )
            conn.execute(
                "UPDATE students SET class_id = ?, section_id = ? WHERE id = ?",
                (to_class_id, to_section_id, st["id"]),
            )
            promoted_count += 1

        log_audit(conn, user, "PROMOTE", "students", to_class_id, f"Promoted {promoted_count} students")
    return {"promoted_count": promoted_count, "message": f"Successfully promoted {promoted_count} student(s)."}
