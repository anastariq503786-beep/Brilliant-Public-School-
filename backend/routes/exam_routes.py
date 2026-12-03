from typing import Any, Dict

from backend.auth import AuthError, assert_roles
from backend.backup import log_audit
from backend.config import ROLES, SCHOOL_INFO, calculate_grade
from backend.database import get_connection
from backend.router import router
from backend.validators import ValidationError, clean_str, require_fields, validate_date, validate_float, validate_int


@router.get("/api/exams")
def list_exams(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ROLES)
    status = clean_str(ctx["query"].get("status"), 20)
    search = clean_str(ctx["query"].get("search"), 100).lower()
    sql = "SELECT * FROM exams WHERE 1=1"
    params = []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if search:
        sql += " AND (LOWER(name) LIKE ? OR LOWER(exam_type) LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    sql += " ORDER BY start_date DESC, id DESC"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"exams": [dict(r) for r in rows]}


@router.post("/api/exams")
def create_exam(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["name", "start_date", "end_date"])
    name = clean_str(data.get("name"), 120)
    exam_type = clean_str(data.get("exam_type") or "Term", 30)
    academic_year = clean_str(data.get("academic_year") or "2026-2027", 30)
    start_date = validate_date(data.get("start_date"), "start_date")
    end_date = validate_date(data.get("end_date"), "end_date")
    status = clean_str(data.get("status") or "Upcoming", 20)
    desc = clean_str(data.get("description"), 250)

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO exams (name, exam_type, academic_year, start_date, end_date, status, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, exam_type, academic_year, start_date, end_date, status, desc),
        )
        log_audit(conn, user, "CREATE", "exams", cur.lastrowid, f"Created exam {name}")
    return {"id": cur.lastrowid, "message": "Exam created successfully."}


@router.put("/api/exams/<int:exam_id>")
def update_exam(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    exam_id = int(ctx["params"]["exam_id"])
    data = ctx["body"]
    require_fields(data, ["name", "start_date", "end_date"])
    name = clean_str(data.get("name"), 120)
    exam_type = clean_str(data.get("exam_type") or "Term", 30)
    status = clean_str(data.get("status") or "Upcoming", 20)
    start_date = validate_date(data.get("start_date"), "start_date")
    end_date = validate_date(data.get("end_date"), "end_date")
    desc = clean_str(data.get("description"), 250)

    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE exams SET name = ?, exam_type = ?, start_date = ?, end_date = ?, status = ?, description = ?
            WHERE id = ?
            """,
            (name, exam_type, start_date, end_date, status, desc, exam_id),
        )
        if cur.rowcount == 0:
            raise ValidationError("Exam not found.")
        log_audit(conn, user, "UPDATE", "exams", exam_id, f"Updated exam {name} ({status})")
    return {"message": "Exam updated."}


@router.delete("/api/exams/<int:exam_id>")
def delete_exam(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    exam_id = int(ctx["params"]["exam_id"])
    with get_connection() as conn:
        conn.execute("DELETE FROM exams WHERE id = ?", (exam_id,))
        log_audit(conn, user, "DELETE", "exams", exam_id, "Deleted exam")
    return {"message": "Exam deleted."}


@router.get("/api/exams/<int:exam_id>/schedules")
def list_exam_schedules(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ROLES)
    exam_id = int(ctx["params"]["exam_id"])
    class_id = ctx["query"].get("class_id")
    sql = """
        SELECT es.*, c.name AS class_name, sub.code AS subject_code, sub.name AS subject_name
        FROM exam_schedules es
        JOIN classes c ON c.id = es.class_id
        JOIN subjects sub ON sub.id = es.subject_id
        WHERE es.exam_id = ?
    """
    params: list[Any] = [exam_id]
    if class_id:
        sql += " AND es.class_id = ?"
        params.append(int(class_id))
    sql += " ORDER BY c.numeric_order ASC, es.exam_date ASC"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"schedules": [dict(r) for r in rows]}


@router.post("/api/exams/<int:exam_id>/schedules")
def save_exam_schedule(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    exam_id = int(ctx["params"]["exam_id"])
    data = ctx["body"]
    require_fields(data, ["class_id", "subject_id", "exam_date", "max_marks", "pass_marks"])
    class_id = validate_int(data.get("class_id"), "class_id")
    subject_id = validate_int(data.get("subject_id"), "subject_id")
    exam_date = validate_date(data.get("exam_date"), "exam_date")
    max_marks = validate_float(data.get("max_marks"), "max_marks", min_val=1, max_val=1000)
    pass_marks = validate_float(data.get("pass_marks"), "pass_marks", min_val=0, max_val=max_marks)
    room = clean_str(data.get("room_number"), 30)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO exam_schedules (exam_id, class_id, subject_id, exam_date, max_marks, pass_marks, room_number)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(exam_id, class_id, subject_id) DO UPDATE SET
                exam_date = excluded.exam_date,
                max_marks = excluded.max_marks,
                pass_marks = excluded.pass_marks,
                room_number = excluded.room_number
            """,
            (exam_id, class_id, subject_id, exam_date, max_marks, pass_marks, room),
        )
        log_audit(conn, user, "UPSERT", "exam_schedules", exam_id, f"Class {class_id} Subject {subject_id}")
    return {"message": "Exam subject schedule saved."}


@router.get("/api/exams/<int:exam_id>/marks")
def get_marks_entry_grid(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    exam_id = int(ctx["params"]["exam_id"])
    class_id = ctx["query"].get("class_id")
    section_id = ctx["query"].get("section_id")
    subject_id = ctx["query"].get("subject_id")
    if not class_id or not subject_id:
        raise ValidationError("class_id and subject_id are required.")

    with get_connection() as conn:
        sched = conn.execute(
            "SELECT max_marks, pass_marks FROM exam_schedules WHERE exam_id = ? AND class_id = ? AND subject_id = ?",
            (exam_id, int(class_id), int(subject_id)),
        ).fetchone()
        max_marks = sched["max_marks"] if sched else 100.0
        pass_marks = sched["pass_marks"] if sched else 33.0

        sql = """
            SELECT s.id AS student_id, s.admission_no, s.roll_number, s.full_name,
                   sec.name AS section_name,
                   em.marks_obtained, em.is_absent, em.grade, em.remarks
            FROM students s
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN exam_marks em
                   ON em.exam_id = ? AND em.student_id = s.id AND em.subject_id = ?
            WHERE s.status = 'Active' AND s.class_id = ?
        """
        params: list[Any] = [exam_id, int(subject_id), int(class_id)]
        if section_id:
            sql += " AND s.section_id = ?"
            params.append(int(section_id))
        sql += " ORDER BY sec.name ASC, CAST(s.roll_number AS INTEGER) ASC"
        rows = conn.execute(sql, params).fetchall()
    return {
        "max_marks": max_marks,
        "pass_marks": pass_marks,
        "students": [dict(r) for r in rows],
    }


@router.post("/api/exams/<int:exam_id>/marks")
def save_exam_marks(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    exam_id = int(ctx["params"]["exam_id"])
    data = ctx["body"]
    require_fields(data, ["subject_id", "records"])
    subject_id = validate_int(data.get("subject_id"), "subject_id")
    max_marks = validate_float(data.get("max_marks") or 100, "max_marks", min_val=1, max_val=1000)
    records = data.get("records")
    if not isinstance(records, list) or not records:
        raise ValidationError("Marks records list cannot be empty.", "records")

    with get_connection() as conn:
        saved = 0
        for rec in records:
            sid = validate_int(rec.get("student_id"), "student_id")
            is_absent = 1 if rec.get("is_absent") else 0
            marks = 0.0 if is_absent else validate_float(rec.get("marks_obtained") or 0, "marks_obtained", min_val=0, max_val=max_marks)
            pct = (marks / max_marks) * 100.0 if max_marks > 0 else 0.0
            grade = calculate_grade(pct, is_absent=bool(is_absent))
            remarks = clean_str(rec.get("remarks"), 150)
            conn.execute(
                """
                INSERT INTO exam_marks (exam_id, student_id, subject_id, marks_obtained, max_marks, is_absent, grade, remarks, entered_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(exam_id, student_id, subject_id) DO UPDATE SET
                    marks_obtained = excluded.marks_obtained,
                    max_marks = excluded.max_marks,
                    is_absent = excluded.is_absent,
                    grade = excluded.grade,
                    remarks = excluded.remarks,
                    entered_by = excluded.entered_by,
                    updated_at = datetime('now')
                """,
                (exam_id, sid, subject_id, marks, max_marks, is_absent, grade, remarks, user["uid"]),
            )
            saved += 1
        log_audit(conn, user, "MARKS_ENTRY", "exam_marks", exam_id, f"Saved {saved} marks for subject {subject_id}")
    return {"saved": saved, "message": f"Saved marks and auto-calculated grades for {saved} student(s)."}


@router.get("/api/exams/<int:exam_id>/results")
def get_class_results(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    exam_id = int(ctx["params"]["exam_id"])
    class_id = ctx["query"].get("class_id")
    section_id = ctx["query"].get("section_id")

    with get_connection() as conn:
        exam = conn.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if not exam:
            raise ValidationError("Exam not found.")

        stu_sql = """
            SELECT s.id AS student_id, s.admission_no, s.roll_number, s.full_name,
                   c.name AS class_name, sec.name AS section_name
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE s.status = 'Active'
        """
        params: list[Any] = []
        if class_id:
            stu_sql += " AND s.class_id = ?"
            params.append(int(class_id))
        if section_id:
            stu_sql += " AND s.section_id = ?"
            params.append(int(section_id))
        stu_sql += " ORDER BY c.numeric_order ASC, CAST(s.roll_number AS INTEGER) ASC"

        students = conn.execute(stu_sql, params).fetchall()
        results = []
        for st in students:
            marks_rows = conn.execute(
                """
                SELECT em.*, sub.code AS subject_code, sub.name AS subject_name
                FROM exam_marks em
                JOIN subjects sub ON sub.id = em.subject_id
                WHERE em.exam_id = ? AND em.student_id = ?
                ORDER BY sub.name ASC
                """,
                (exam_id, st["student_id"]),
            ).fetchall()
            if not marks_rows:
                continue
            total_obtained = sum(m["marks_obtained"] for m in marks_rows)
            total_max = sum(m["max_marks"] for m in marks_rows)
            pct = round((total_obtained / total_max) * 100, 2) if total_max > 0 else 0.0
            failed_any = any(m["grade"] in ("F", "AB") for m in marks_rows)
            results.append(
                {
                    "student_id": st["student_id"],
                    "admission_no": st["admission_no"],
                    "roll_number": st["roll_number"],
                    "full_name": st["full_name"],
                    "class_name": st["class_name"],
                    "section_name": st["section_name"],
                    "subjects_count": len(marks_rows),
                    "total_obtained": round(total_obtained, 2),
                    "total_max": round(total_max, 2),
                    "percentage": pct,
                    "overall_grade": calculate_grade(pct),
                    "result_status": "Fail" if failed_any or pct < 33 else "Pass",
                    "subjects": [dict(m) for m in marks_rows],
                }
            )

        results.sort(key=lambda x: x["percentage"], reverse=True)
        for rank, item in enumerate(results, start=1):
            item["rank"] = rank
    return {"exam": dict(exam), "results": results}


@router.get("/api/exams/<int:exam_id>/report-card/<int:student_id>")
def get_student_report_card(ctx: Dict[str, Any]):
    user = assert_roles(
        ctx.get("user"),
        ("super_admin", "school_admin", "teacher", "student", "parent"),
    )
    exam_id = int(ctx["params"]["exam_id"])
    student_id = int(ctx["params"]["student_id"])

    with get_connection() as conn:
        exam = conn.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if not exam:
            raise ValidationError("Exam not found.")
        student = conn.execute(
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
        if not student:
            raise ValidationError("Student not found.")

        if user["role"] == "student" and student["user_id"] != user["uid"]:
            raise AuthError("You can only view your own report card.", 403)
        if user["role"] == "parent":
            parent = conn.execute("SELECT id FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
            if not parent or student["parent_id"] != parent["id"]:
                raise AuthError("You can only view your child's report card.", 403)

        marks = [
            dict(r)
            for r in conn.execute(
                """
                SELECT em.*, sub.code AS subject_code, sub.name AS subject_name,
                       COALESCE(es.pass_marks, 33) AS pass_marks
                FROM exam_marks em
                JOIN subjects sub ON sub.id = em.subject_id
                LEFT JOIN exam_schedules es
                       ON es.exam_id = em.exam_id AND es.class_id = ? AND es.subject_id = em.subject_id
                WHERE em.exam_id = ? AND em.student_id = ?
                ORDER BY sub.name ASC
                """,
                (student["class_id"], exam_id, student_id),
            ).fetchall()
        ]
        total_obtained = round(sum(m["marks_obtained"] for m in marks), 2)
        total_max = round(sum(m["max_marks"] for m in marks), 2)
        pct = round((total_obtained / total_max) * 100, 2) if total_max > 0 else 0.0
        failed_any = any(m["grade"] in ("F", "AB") or m["marks_obtained"] < m["pass_marks"] for m in marks)

        att = conn.execute(
            """
            SELECT COUNT(*) AS total_days,
                   SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_days
            FROM student_attendance
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()

    return {
        "school": SCHOOL_INFO,
        "exam": dict(exam),
        "student": dict(student),
        "marks": marks,
        "summary": {
            "total_obtained": total_obtained,
            "total_max": total_max,
            "percentage": pct,
            "overall_grade": calculate_grade(pct) if marks else "N/A",
            "result_status": "Fail" if (not marks or failed_any or pct < 33) else "Pass",
            "attendance_present": att["present_days"] or 0,
            "attendance_total": att["total_days"] or 0,
        },
    }
