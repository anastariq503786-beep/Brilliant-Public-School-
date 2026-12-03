from typing import Any, Dict

from backend.auth import assert_roles
from backend.backup import log_audit
from backend.config import ROLES
from backend.database import get_connection
from backend.router import router
from backend.validators import ValidationError, clean_str, require_fields, validate_int


@router.get("/api/timetable")
def get_timetable(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ROLES)
    q = ctx["query"]
    class_id = q.get("class_id")
    section_id = q.get("section_id")
    teacher_id = q.get("teacher_id")

    with get_connection() as conn:
        if user["role"] == "student" and not class_id:
            stu = conn.execute(
                "SELECT class_id, section_id FROM students WHERE user_id = ?",
                (user["uid"],),
            ).fetchone()
            if stu:
                class_id = str(stu["class_id"])
                section_id = str(stu["section_id"])
        elif user["role"] == "teacher" and not class_id and not teacher_id:
            tch = conn.execute("SELECT id FROM teachers WHERE user_id = ?", (user["uid"],)).fetchone()
            if tch:
                teacher_id = str(tch["id"])

        sql = """
            SELECT tt.*, c.name AS class_name, sec.name AS section_name,
                   sub.code AS subject_code, sub.name AS subject_name,
                   t.full_name AS teacher_name
            FROM timetable_entries tt
            JOIN classes c ON c.id = tt.class_id
            JOIN sections sec ON sec.id = tt.section_id
            JOIN subjects sub ON sub.id = tt.subject_id
            LEFT JOIN teachers t ON t.id = tt.teacher_id
            WHERE 1=1
        """
        params: list[Any] = []
        if class_id:
            sql += " AND tt.class_id = ?"
            params.append(int(class_id))
        if section_id:
            sql += " AND tt.section_id = ?"
            params.append(int(section_id))
        if teacher_id:
            sql += " AND tt.teacher_id = ?"
            params.append(int(teacher_id))

        sql += """
            ORDER BY
                CASE tt.day_of_week
                    WHEN 'Monday' THEN 1
                    WHEN 'Tuesday' THEN 2
                    WHEN 'Wednesday' THEN 3
                    WHEN 'Thursday' THEN 4
                    WHEN 'Friday' THEN 5
                    WHEN 'Saturday' THEN 6
                END,
                tt.period_number ASC
        """
        rows = conn.execute(sql, params).fetchall()
    return {"entries": [dict(r) for r in rows]}


@router.post("/api/timetable")
def save_timetable_entry(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    data = ctx["body"]
    require_fields(data, ["class_id", "section_id", "day_of_week", "period_number", "start_time", "end_time", "subject_id"])
    class_id = validate_int(data.get("class_id"), "class_id")
    section_id = validate_int(data.get("section_id"), "section_id")
    day = clean_str(data.get("day_of_week"), 20)
    if day not in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"):
        raise ValidationError("Invalid day of week.", "day_of_week")
    period_num = validate_int(data.get("period_number"), "period_number", min_val=1, max_val=12)
    start_time = clean_str(data.get("start_time"), 10)
    end_time = clean_str(data.get("end_time"), 10)
    subject_id = validate_int(data.get("subject_id"), "subject_id")
    teacher_id = int(data["teacher_id"]) if data.get("teacher_id") else None
    room = clean_str(data.get("room_number"), 30)

    with get_connection() as conn:
        if teacher_id:
            clash = conn.execute(
                """
                SELECT c.name AS class_name, sec.name AS section_name
                FROM timetable_entries tt
                JOIN classes c ON c.id = tt.class_id
                JOIN sections sec ON sec.id = tt.section_id
                WHERE tt.teacher_id = ? AND tt.day_of_week = ? AND tt.period_number = ?
                  AND NOT (tt.class_id = ? AND tt.section_id = ?)
                """,
                (teacher_id, day, period_num, class_id, section_id),
            ).fetchone()
            if clash:
                raise ValidationError(
                    f"Teacher conflict: Selected teacher is already assigned to {clash['class_name']} - {clash['section_name']} on {day} Period {period_num}.",
                    "teacher_id",
                )

        conn.execute(
            """
            INSERT INTO timetable_entries (
                class_id, section_id, day_of_week, period_number, start_time, end_time,
                subject_id, teacher_id, room_number
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(class_id, section_id, day_of_week, period_number) DO UPDATE SET
                start_time = excluded.start_time,
                end_time = excluded.end_time,
                subject_id = excluded.subject_id,
                teacher_id = excluded.teacher_id,
                room_number = excluded.room_number
            """,
            (class_id, section_id, day, period_num, start_time, end_time, subject_id, teacher_id, room),
        )
        log_audit(conn, user, "UPSERT", "timetable_entries", f"{class_id}-{section_id}", f"{day} Period {period_num}")
    return {"message": "Timetable slot saved."}


@router.delete("/api/timetable/<int:entry_id>")
def delete_timetable_entry(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin"))
    entry_id = int(ctx["params"]["entry_id"])
    with get_connection() as conn:
        conn.execute("DELETE FROM timetable_entries WHERE id = ?", (entry_id,))
        log_audit(conn, user, "DELETE", "timetable_entries", entry_id, "Removed timetable slot")
    return {"message": "Timetable slot removed."}
