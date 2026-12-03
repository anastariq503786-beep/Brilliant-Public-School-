from datetime import date, timedelta
from typing import Any, Dict

from backend.auth import assert_roles
from backend.config import ROLES
from backend.database import get_connection
from backend.router import router


@router.get("/api/dashboard")
def get_dashboard(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ROLES)
    role = user["role"]
    today_str = date.today().isoformat()

    with get_connection() as conn:
        # Role-filtered notices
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
        notices = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT id, title, content, target_audience, priority, publish_date, is_pinned
                FROM notices
                WHERE target_audience IN ({placeholders})
                ORDER BY is_pinned DESC, publish_date DESC, id DESC
                LIMIT 5
                """,
                allowed_aud,
            ).fetchall()
        ]

        upcoming_exams = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, name, exam_type, start_date, end_date, status
                FROM exams
                WHERE status IN ('Upcoming', 'Ongoing')
                ORDER BY start_date ASC
                LIMIT 5
                """
            ).fetchall()
        ]

        if role in ("parent", "student"):
            if role == "parent":
                parent = conn.execute("SELECT id FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
                stu_rows = (
                    conn.execute(
                        """
                        SELECT s.id, s.full_name, s.admission_no, c.name AS class_name, sec.name AS section_name
                        FROM students s
                        JOIN classes c ON c.id = s.class_id
                        JOIN sections sec ON sec.id = s.section_id
                        WHERE s.parent_id = ?
                        """,
                        (parent["id"],),
                    ).fetchall()
                    if parent
                    else []
                )
            else:
                stu_rows = conn.execute(
                    """
                    SELECT s.id, s.full_name, s.admission_no, c.name AS class_name, sec.name AS section_name
                    FROM students s
                    JOIN classes c ON c.id = s.class_id
                    JOIN sections sec ON sec.id = s.section_id
                    WHERE s.user_id = ?
                    """,
                    (user["uid"],),
                ).fetchall()

            student_ids = [r["id"] for r in stu_rows]
            if student_ids:
                ph = ",".join("?" for _ in student_ids)
                att_stats = conn.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total_days,
                        SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_days,
                        SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent_days,
                        SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) AS late_days
                    FROM student_attendance
                    WHERE student_id IN ({ph})
                    """,
                    student_ids,
                ).fetchone()
                fee_stats = conn.execute(
                    f"""
                    SELECT
                        COALESCE(SUM(net_amount), 0) AS total_billed,
                        COALESCE(SUM(paid_amount), 0) AS total_collected,
                        COALESCE(SUM(net_amount - paid_amount), 0) AS total_pending
                    FROM fee_invoices
                    WHERE student_id IN ({ph})
                    """,
                    student_ids,
                ).fetchone()
                fee_breakdown = [
                    dict(r)
                    for r in conn.execute(
                        f"""
                        SELECT status, COUNT(*) AS count, COALESCE(SUM(net_amount - paid_amount), 0) AS amount
                        FROM fee_invoices
                        WHERE student_id IN ({ph})
                        GROUP BY status
                        """,
                        student_ids,
                    ).fetchall()
                ]
            else:
                att_stats = {"total_days": 0, "present_days": 0, "absent_days": 0, "late_days": 0}
                fee_stats = {"total_billed": 0, "total_collected": 0, "total_pending": 0}
                fee_breakdown = []

            return {
                "role": role,
                "kpis": {
                    "linked_students": len(stu_rows),
                    "present_days": att_stats["present_days"] or 0,
                    "absent_days": att_stats["absent_days"] or 0,
                    "total_att_days": att_stats["total_days"] or 0,
                    "fee_collected": round(fee_stats["total_collected"] or 0, 2),
                    "fee_pending": round(fee_stats["total_pending"] or 0, 2),
                },
                "students": [dict(r) for r in stu_rows],
                "fee_breakdown": fee_breakdown,
                "upcoming_exams": upcoming_exams,
                "notices": notices,
            }

        # Staff roles: super_admin, school_admin, teacher, accountant
        total_students = conn.execute("SELECT COUNT(*) FROM students WHERE status = 'Active'").fetchone()[0]
        total_teachers = conn.execute("SELECT COUNT(*) FROM teachers WHERE status = 'Active'").fetchone()[0]
        total_classes = conn.execute("SELECT COUNT(*) FROM classes").fetchone()[0]
        total_sections = conn.execute("SELECT COUNT(*) FROM sections").fetchone()[0]

        today_att = conn.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_today,
                SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent_today,
                SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) AS late_today,
                COUNT(*) AS marked_today
            FROM student_attendance
            WHERE attendance_date = ?
            """,
            (today_str,),
        ).fetchone()

        teacher_today = conn.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_today,
                SUM(CASE WHEN status IN ('Absent', 'Leave') THEN 1 ELSE 0 END) AS absent_today
            FROM teacher_attendance
            WHERE attendance_date = ?
            """,
            (today_str,),
        ).fetchone()

        # Attendance trend (last 7 days with data or calendar days)
        trend_rows = []
        for offset in range(6, -1, -1):
            d_str = (date.today() - timedelta(days=offset)).isoformat()
            row = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present,
                    SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent,
                    SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) AS late
                FROM student_attendance
                WHERE attendance_date = ?
                """,
                (d_str,),
            ).fetchone()
            trend_rows.append(
                {
                    "date": d_str,
                    "label": (date.today() - timedelta(days=offset)).strftime("%b %d"),
                    "present": row["present"] or 0,
                    "absent": row["absent"] or 0,
                    "late": row["late"] or 0,
                }
            )

        # Fee summary (only returned for admin & accountant, hidden for teacher)
        fee_summary = None
        fee_breakdown = []
        if role in ("super_admin", "school_admin", "accountant"):
            fs = conn.execute(
                """
                SELECT
                    COALESCE(SUM(net_amount), 0) AS total_billed,
                    COALESCE(SUM(paid_amount), 0) AS total_collected,
                    COALESCE(SUM(CASE WHEN status IN ('Unpaid', 'Partial') THEN net_amount - paid_amount ELSE 0 END), 0) AS total_unpaid,
                    COALESCE(SUM(CASE WHEN status = 'Overdue' THEN net_amount - paid_amount ELSE 0 END), 0) AS total_overdue
                FROM fee_invoices
                """
            ).fetchone()
            fee_summary = {
                "total_billed": round(fs["total_billed"], 2),
                "total_collected": round(fs["total_collected"], 2),
                "total_unpaid": round(fs["total_unpaid"], 2),
                "total_overdue": round(fs["total_overdue"], 2),
            }
            fee_breakdown = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT status, COUNT(*) AS count, COALESCE(SUM(net_amount), 0) AS total_amount
                    FROM fee_invoices
                    GROUP BY status
                    """
                ).fetchall()
            ]

        class_strength = [
            dict(r)
            for r in conn.execute(
                """
                SELECT c.name AS class_name, COUNT(s.id) AS student_count
                FROM classes c
                LEFT JOIN students s ON s.class_id = c.id AND s.status = 'Active'
                GROUP BY c.id
                ORDER BY c.numeric_order ASC
                """
            ).fetchall()
        ]

        return {
            "role": role,
            "kpis": {
                "total_students": total_students,
                "total_teachers": total_teachers,
                "total_classes": total_classes,
                "total_sections": total_sections,
                "present_today": today_att["present_today"] or 0,
                "absent_today": today_att["absent_today"] or 0,
                "late_today": today_att["late_today"] or 0,
                "teachers_present_today": teacher_today["present_today"] or 0,
                "teachers_absent_today": teacher_today["absent_today"] or 0,
            },
            "fee_summary": fee_summary,
            "fee_breakdown": fee_breakdown,
            "attendance_trend": trend_rows,
            "class_strength": class_strength,
            "upcoming_exams": upcoming_exams,
            "notices": notices,
        }
