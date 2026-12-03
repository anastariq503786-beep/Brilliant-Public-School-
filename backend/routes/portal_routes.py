from typing import Any, Dict

from backend.auth import assert_roles
from backend.config import calculate_grade
from backend.database import get_connection
from backend.router import router


@router.get("/api/portal/overview")
def get_portal_overview(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("parent", "student"))
    selected_student_id = ctx["query"].get("student_id")

    with get_connection() as conn:
        if user["role"] == "parent":
            parent = conn.execute("SELECT * FROM parents WHERE user_id = ?", (user["uid"],)).fetchone()
            if not parent:
                return {"children": [], "selected": None}
            children = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT s.*, c.name AS class_name, sec.name AS section_name,
                           t.full_name AS class_teacher_name
                    FROM students s
                    JOIN classes c ON c.id = s.class_id
                    JOIN sections sec ON sec.id = s.section_id
                    LEFT JOIN teachers t ON t.id = sec.class_teacher_id
                    WHERE s.parent_id = ?
                    ORDER BY c.numeric_order ASC, s.full_name ASC
                    """,
                    (parent["id"],),
                ).fetchall()
            ]
        else:
            children = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT s.*, c.name AS class_name, sec.name AS section_name,
                           t.full_name AS class_teacher_name
                    FROM students s
                    JOIN classes c ON c.id = s.class_id
                    JOIN sections sec ON sec.id = s.section_id
                    LEFT JOIN teachers t ON t.id = sec.class_teacher_id
                    WHERE s.user_id = ?
                    """,
                    (user["uid"],),
                ).fetchall()
            ]

        if not children:
            return {"children": [], "selected": None}

        target = children[0]
        if selected_student_id:
            for ch in children:
                if str(ch["id"]) == str(selected_student_id):
                    target = ch
                    break

        sid = target["id"]
        # Attendance history & summary
        att_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT attendance_date, status, remarks
                FROM student_attendance
                WHERE student_id = ?
                ORDER BY attendance_date DESC
                LIMIT 30
                """,
                (sid,),
            ).fetchall()
        ]
        att_summary = dict(
            conn.execute(
                """
                SELECT COUNT(*) AS total_days,
                       SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END) AS present_days,
                       SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent_days,
                       SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END) AS late_days
                FROM student_attendance
                WHERE student_id = ?
                """,
                (sid,),
            ).fetchone()
        )
        tot = att_summary["total_days"] or 0
        pres = (att_summary["present_days"] or 0) + (att_summary["late_days"] or 0)
        att_summary["percentage"] = round((pres / tot) * 100, 1) if tot > 0 else 0.0

        # Fee invoices & payments
        invoices = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM fee_invoices
                WHERE student_id = ?
                ORDER BY billing_month DESC, id DESC
                """,
                (sid,),
            ).fetchall()
        ]
        payments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fp.*, fi.invoice_no, fi.title AS invoice_title
                FROM fee_payments fp
                JOIN fee_invoices fi ON fi.id = fp.invoice_id
                WHERE fp.student_id = ?
                ORDER BY fp.payment_date DESC, fp.id DESC
                """,
                (sid,),
            ).fetchall()
        ]

        # Exam results
        exams = conn.execute(
            """
            SELECT DISTINCT e.id, e.name, e.exam_type, e.start_date, e.status
            FROM exams e
            JOIN exam_marks em ON em.exam_id = e.id
            WHERE em.student_id = ?
            ORDER BY e.start_date DESC
            """,
            (sid,),
        ).fetchall()
        exam_results = []
        for ex in exams:
            marks = [
                dict(m)
                for m in conn.execute(
                    """
                    SELECT em.*, sub.code AS subject_code, sub.name AS subject_name
                    FROM exam_marks em
                    JOIN subjects sub ON sub.id = em.subject_id
                    WHERE em.exam_id = ? AND em.student_id = ?
                    ORDER BY sub.name ASC
                    """,
                    (ex["id"], sid),
                ).fetchall()
            ]
            obt = sum(m["marks_obtained"] for m in marks)
            mx = sum(m["max_marks"] for m in marks)
            pct = round((obt / mx) * 100, 2) if mx > 0 else 0.0
            exam_results.append(
                {
                    "exam_id": ex["id"],
                    "exam_name": ex["name"],
                    "exam_type": ex["exam_type"],
                    "start_date": ex["start_date"],
                    "total_obtained": round(obt, 2),
                    "total_max": round(mx, 2),
                    "percentage": pct,
                    "overall_grade": calculate_grade(pct),
                    "subjects": marks,
                }
            )

        # Timetable
        timetable = [
            dict(r)
            for r in conn.execute(
                """
                SELECT tt.*, sub.name AS subject_name, sub.code AS subject_code, t.full_name AS teacher_name
                FROM timetable_entries tt
                JOIN subjects sub ON sub.id = tt.subject_id
                LEFT JOIN teachers t ON t.id = tt.teacher_id
                WHERE tt.class_id = ? AND tt.section_id = ?
                ORDER BY tt.period_number ASC
                """,
                (target["class_id"], target["section_id"]),
            ).fetchall()
        ]

        # Notices
        audience = ("All", "Parents") if user["role"] == "parent" else ("All", "Students")
        notices = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM notices
                WHERE target_audience IN (?, ?)
                ORDER BY is_pinned DESC, publish_date DESC
                LIMIT 10
                """,
                audience,
            ).fetchall()
        ]

    return {
        "children": children,
        "selected": {
            "student": target,
            "attendance_summary": att_summary,
            "attendance_records": att_rows,
            "invoices": invoices,
            "payments": payments,
            "exam_results": exam_results,
            "timetable": timetable,
            "notices": notices,
        },
    }
