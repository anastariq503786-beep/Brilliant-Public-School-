from datetime import date
from typing import Any, Dict

from backend.auth import assert_roles
from backend.backup import log_audit
from backend.database import get_connection
from backend.router import router
from backend.validators import ValidationError, clean_str, require_fields, validate_date, validate_int


@router.get("/api/attendance/students")
def get_student_attendance_sheet(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    q = ctx["query"]
    att_date = validate_date(q.get("date") or date.today().isoformat(), "date")
    class_id = q.get("class_id")
    section_id = q.get("section_id")

    sql = """
        SELECT s.id AS student_id, s.admission_no, s.roll_number, s.full_name,
               s.class_id, s.section_id, c.name AS class_name, sec.name AS section_name,
               sa.status, sa.remarks
        FROM students s
        JOIN classes c ON c.id = s.class_id
        JOIN sections sec ON sec.id = s.section_id
        LEFT JOIN student_attendance sa
               ON sa.student_id = s.id AND sa.attendance_date = ?
        WHERE s.status = 'Active'
    """
    params: list[Any] = [att_date]
    if class_id:
        sql += " AND s.class_id = ?"
        params.append(int(class_id))
    if section_id:
        sql += " AND s.section_id = ?"
        params.append(int(section_id))
    sql += " ORDER BY c.numeric_order ASC, sec.name ASC, CAST(s.roll_number AS INTEGER) ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"date": att_date, "records": [dict(r) for r in rows]}


@router.post("/api/attendance/students")
def save_student_attendance(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    data = ctx["body"]
    require_fields(data, ["date", "records"])
    att_date = validate_date(data.get("date"), "date")
    records = data.get("records")
    if not isinstance(records, list) or not records:
        raise ValidationError("Attendance records list cannot be empty.", "records")

    valid_statuses = ("Present", "Absent", "Late", "Excused")
    with get_connection() as conn:
        saved = 0
        for rec in records:
            sid = validate_int(rec.get("student_id"), "student_id")
            status = clean_str(rec.get("status"), 20)
            if status not in valid_statuses:
                raise ValidationError(f"Invalid attendance status '{status}'.", "status")
            remarks = clean_str(rec.get("remarks"), 200)
            stu = conn.execute("SELECT class_id, section_id FROM students WHERE id = ?", (sid,)).fetchone()
            if not stu:
                continue
            conn.execute(
                """
                INSERT INTO student_attendance (student_id, class_id, section_id, attendance_date, status, remarks, marked_by)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, attendance_date) DO UPDATE SET
                    status = excluded.status,
                    remarks = excluded.remarks,
                    marked_by = excluded.marked_by,
                    class_id = excluded.class_id,
                    section_id = excluded.section_id
                """,
                (sid, stu["class_id"], stu["section_id"], att_date, status, remarks, user["uid"]),
            )
            saved += 1
        log_audit(conn, user, "MARK_ATTENDANCE", "student_attendance", att_date, f"Saved {saved} student records for {att_date}")
    return {"saved": saved, "message": f"Saved attendance for {saved} student(s) on {att_date}."}


@router.get("/api/attendance/absent")
def list_absent_students(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    q = ctx["query"]
    att_date = validate_date(q.get("date") or date.today().isoformat(), "date")
    class_id = q.get("class_id")
    search = clean_str(q.get("search"), 100).lower()

    sql = """
        SELECT sa.attendance_date, sa.status, sa.remarks,
               s.id AS student_id, s.admission_no, s.roll_number, s.full_name,
               s.guardian_name, s.guardian_phone,
               c.name AS class_name, sec.name AS section_name
        FROM student_attendance sa
        JOIN students s ON s.id = sa.student_id
        JOIN classes c ON c.id = sa.class_id
        JOIN sections sec ON sec.id = sa.section_id
        WHERE sa.attendance_date = ? AND sa.status IN ('Absent', 'Late')
    """
    params: list[Any] = [att_date]
    if class_id:
        sql += " AND sa.class_id = ?"
        params.append(int(class_id))
    if search:
        like = f"%{search}%"
        sql += " AND (LOWER(s.full_name) LIKE ? OR LOWER(s.admission_no) LIKE ?)"
        params.extend([like, like])
    sql += " ORDER BY c.numeric_order ASC, s.full_name ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"date": att_date, "absent_students": [dict(r) for r in rows]}


@router.get("/api/attendance/monthly")
def get_monthly_attendance_report(ctx: Dict[str, Any]):
    assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    q = ctx["query"]
    month = clean_str(q.get("month") or date.today().strftime("%Y-%m"), 7)
    class_id = q.get("class_id")
    section_id = q.get("section_id")

    sql = """
        SELECT s.id AS student_id, s.admission_no, s.roll_number, s.full_name,
               c.name AS class_name, sec.name AS section_name,
               COUNT(sa.id) AS total_marked,
               SUM(CASE WHEN sa.status = 'Present' THEN 1 ELSE 0 END) AS present_days,
               SUM(CASE WHEN sa.status = 'Absent' THEN 1 ELSE 0 END) AS absent_days,
               SUM(CASE WHEN sa.status = 'Late' THEN 1 ELSE 0 END) AS late_days,
               SUM(CASE WHEN sa.status = 'Excused' THEN 1 ELSE 0 END) AS excused_days
        FROM students s
        JOIN classes c ON c.id = s.class_id
        JOIN sections sec ON sec.id = s.section_id
        LEFT JOIN student_attendance sa
               ON sa.student_id = s.id AND substr(sa.attendance_date, 1, 7) = ?
        WHERE s.status = 'Active'
    """
    params: list[Any] = [month]
    if class_id:
        sql += " AND s.class_id = ?"
        params.append(int(class_id))
    if section_id:
        sql += " AND s.section_id = ?"
        params.append(int(section_id))
    sql += " GROUP BY s.id ORDER BY c.numeric_order ASC, CAST(s.roll_number AS INTEGER) ASC"

    with get_connection() as conn:
        rows = []
        for r in conn.execute(sql, params).fetchall():
            item = dict(r)
            tot = item["total_marked"] or 0
            pres = (item["present_days"] or 0) + (item["late_days"] or 0)
            item["percentage"] = round((pres / tot) * 100, 1) if tot > 0 else 0.0
            rows.append(item)
    return {"month": month, "summary": rows}


@router.get("/api/attendance/teachers")
def get_teacher_attendance_sheet(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "teacher"))
    q = ctx["query"]
    att_date = validate_date(q.get("date") or date.today().isoformat(), "date")

    sql = """
        SELECT t.id AS teacher_id, t.employee_code, t.full_name, t.specialization, t.phone,
               ta.status, ta.check_in_time, ta.remarks
        FROM teachers t
        LEFT JOIN teacher_attendance ta
               ON ta.teacher_id = t.id AND ta.attendance_date = ?
        WHERE t.status != 'Inactive'
    """
    params: list[Any] = [att_date]
    if user["role"] == "teacher":
        sql += " AND t.user_id = ?"
        params.append(user["uid"])
    sql += " ORDER BY t.employee_code ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"date": att_date, "records": [dict(r) for r in rows]}


@router.post("/api/attendance/teachers")
def save_teacher_attendance(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["date", "records"])
    att_date = validate_date(data.get("date"), "date")
    records = data.get("records")
    if not isinstance(records, list) or not records:
        raise ValidationError("Teacher attendance records cannot be empty.", "records")

    valid_statuses = ("Present", "Absent", "Late", "Leave")
    with get_connection() as conn:
        saved = 0
        for rec in records:
            tid = validate_int(rec.get("teacher_id"), "teacher_id")
            status = clean_str(rec.get("status"), 20)
            if status not in valid_statuses:
                raise ValidationError(f"Invalid teacher attendance status '{status}'.", "status")
            check_in = clean_str(rec.get("check_in_time"), 10)
            remarks = clean_str(rec.get("remarks"), 200)
            conn.execute(
                """
                INSERT INTO teacher_attendance (teacher_id, attendance_date, status, check_in_time, remarks, marked_by)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(teacher_id, attendance_date) DO UPDATE SET
                    status = excluded.status,
                    check_in_time = excluded.check_in_time,
                    remarks = excluded.remarks,
                    marked_by = excluded.marked_by
                """,
                (tid, att_date, status, check_in, remarks, user["uid"]),
            )
            saved += 1
        log_audit(conn, user, "MARK_TEACHER_ATTENDANCE", "teacher_attendance", att_date, f"Saved {saved} teacher attendance records")
    return {"saved": saved, "message": f"Saved teacher attendance for {att_date}."}
