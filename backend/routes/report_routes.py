from datetime import date
from typing import Any, Dict, List, Tuple

from backend.auth import AuthError, assert_roles
from backend.config import calculate_grade
from backend.database import get_connection
from backend.exporters import export_csv_bytes, export_pdf_bytes, export_xlsx_bytes
from backend.router import ResponseData, router
from backend.validators import ValidationError, clean_str


def _build_report_dataset(report_type: str, query: Dict[str, str], role: str) -> Tuple[str, List[str], List[List[Any]]]:
    if report_type == "fees" and role not in ("super_admin", "school_admin", "accountant"):
        raise AuthError("You do not have permission to access fee reports.", 403)
    if report_type in ("attendance", "results") and role not in ("super_admin", "school_admin", "teacher"):
        raise AuthError("You do not have permission to access this academic report.", 403)

    class_id = query.get("class_id")
    status = clean_str(query.get("status"), 30)
    month = clean_str(query.get("month") or date.today().strftime("%Y-%m"), 7)
    exam_id = query.get("exam_id")

    with get_connection() as conn:
        if report_type == "students":
            sql = """
                SELECT s.admission_no, s.roll_number, s.full_name, c.name AS class_name,
                       sec.name AS section_name, s.gender, s.dob, s.guardian_name,
                       s.guardian_phone, s.admission_date, s.status
                FROM students s
                JOIN classes c ON c.id = s.class_id
                JOIN sections sec ON sec.id = s.section_id
                WHERE 1=1
            """
            params: list[Any] = []
            if class_id:
                sql += " AND s.class_id = ?"
                params.append(int(class_id))
            if status:
                sql += " AND s.status = ?"
                params.append(status)
            sql += " ORDER BY c.numeric_order ASC, sec.name ASC, CAST(s.roll_number AS INTEGER) ASC"
            rows = conn.execute(sql, params).fetchall()
            headers = [
                "Admission No",
                "Roll No",
                "Student Name",
                "Class",
                "Section",
                "Gender",
                "DOB",
                "Guardian",
                "Phone",
                "Admission Date",
                "Status",
            ]
            data_rows = [[r[k] for k in r.keys()] for r in rows]
            return "Student Enrollment Report", headers, data_rows

        if report_type == "fees":
            sql = """
                SELECT fi.invoice_no, s.admission_no, s.full_name, c.name AS class_name,
                       fi.billing_month, fi.base_amount, fi.discount_amount,
                       fi.net_amount, fi.paid_amount,
                       ROUND(fi.net_amount - fi.paid_amount, 2) AS balance,
                       fi.due_date, fi.status
                FROM fee_invoices fi
                JOIN students s ON s.id = fi.student_id
                JOIN classes c ON c.id = fi.class_id
                WHERE 1=1
            """
            params = []
            if class_id:
                sql += " AND fi.class_id = ?"
                params.append(int(class_id))
            if month and query.get("month"):
                sql += " AND fi.billing_month = ?"
                params.append(month)
            if status:
                sql += " AND fi.status = ?"
                params.append(status)
            sql += " ORDER BY fi.billing_month DESC, c.numeric_order ASC, s.full_name ASC"
            rows = conn.execute(sql, params).fetchall()
            headers = [
                "Invoice No",
                "Admission No",
                "Student Name",
                "Class",
                "Month",
                "Base ($)",
                "Discount ($)",
                "Net ($)",
                "Paid ($)",
                "Balance ($)",
                "Due Date",
                "Status",
            ]
            data_rows = [[r[k] for k in r.keys()] for r in rows]
            return "Fee Collection Report", headers, data_rows

        if report_type == "attendance":
            sql = """
                SELECT s.admission_no, s.roll_number, s.full_name, c.name AS class_name,
                       sec.name AS section_name,
                       COUNT(sa.id) AS total_days,
                       SUM(CASE WHEN sa.status = 'Present' THEN 1 ELSE 0 END) AS present_days,
                       SUM(CASE WHEN sa.status = 'Absent' THEN 1 ELSE 0 END) AS absent_days,
                       SUM(CASE WHEN sa.status = 'Late' THEN 1 ELSE 0 END) AS late_days
                FROM students s
                JOIN classes c ON c.id = s.class_id
                JOIN sections sec ON sec.id = s.section_id
                LEFT JOIN student_attendance sa
                       ON sa.student_id = s.id AND substr(sa.attendance_date, 1, 7) = ?
                WHERE s.status = 'Active'
            """
            params = [month]
            if class_id:
                sql += " AND s.class_id = ?"
                params.append(int(class_id))
            sql += " GROUP BY s.id ORDER BY c.numeric_order ASC, CAST(s.roll_number AS INTEGER) ASC"
            rows = conn.execute(sql, params).fetchall()
            headers = [
                "Admission No",
                "Roll No",
                "Student Name",
                "Class",
                "Section",
                "Total Days",
                "Present",
                "Absent",
                "Late",
                "Attendance %",
            ]
            data_rows = []
            for r in rows:
                tot = r["total_days"] or 0
                pres = (r["present_days"] or 0) + (r["late_days"] or 0)
                pct = round((pres / tot) * 100, 1) if tot > 0 else 0.0
                data_rows.append(
                    [
                        r["admission_no"],
                        r["roll_number"],
                        r["full_name"],
                        r["class_name"],
                        r["section_name"],
                        tot,
                        r["present_days"] or 0,
                        r["absent_days"] or 0,
                        r["late_days"] or 0,
                        f"{pct}%",
                    ]
                )
            return f"Monthly Attendance Report ({month})", headers, data_rows

        if report_type == "results":
            if not exam_id:
                first_exam = conn.execute("SELECT id FROM exams ORDER BY start_date DESC LIMIT 1").fetchone()
                exam_id = str(first_exam["id"]) if first_exam else "0"
            exam_row = conn.execute("SELECT name FROM exams WHERE id = ?", (int(exam_id),)).fetchone()
            exam_name = exam_row["name"] if exam_row else "Exam Results"

            sql = """
                SELECT s.admission_no, s.roll_number, s.full_name, c.name AS class_name,
                       sec.name AS section_name,
                       COUNT(em.id) AS subjects,
                       ROUND(SUM(em.marks_obtained), 2) AS total_obtained,
                       ROUND(SUM(em.max_marks), 2) AS total_max,
                       SUM(CASE WHEN em.grade IN ('F', 'AB') THEN 1 ELSE 0 END) AS failed_cnt
                FROM students s
                JOIN classes c ON c.id = s.class_id
                JOIN sections sec ON sec.id = s.section_id
                JOIN exam_marks em ON em.student_id = s.id AND em.exam_id = ?
                WHERE 1=1
            """
            params = [int(exam_id)]
            if class_id:
                sql += " AND s.class_id = ?"
                params.append(int(class_id))
            sql += " GROUP BY s.id ORDER BY total_obtained DESC"
            rows = conn.execute(sql, params).fetchall()
            headers = [
                "Rank",
                "Admission No",
                "Roll No",
                "Student Name",
                "Class",
                "Section",
                "Subjects",
                "Obtained",
                "Max Marks",
                "Percentage",
                "Grade",
                "Result",
            ]
            data_rows = []
            for rank, r in enumerate(rows, start=1):
                mx = r["total_max"] or 0
                obt = r["total_obtained"] or 0
                pct = round((obt / mx) * 100, 2) if mx > 0 else 0.0
                grade = calculate_grade(pct)
                res_status = "Fail" if (r["failed_cnt"] or 0) > 0 or pct < 33 else "Pass"
                data_rows.append(
                    [
                        rank,
                        r["admission_no"],
                        r["roll_number"],
                        r["full_name"],
                        r["class_name"],
                        r["section_name"],
                        r["subjects"],
                        obt,
                        mx,
                        f"{pct}%",
                        grade,
                        res_status,
                    ]
                )
            return f"Result Report - {exam_name}", headers, data_rows

    raise ValidationError("Unsupported report type. Choose students, fees, attendance, or results.")


@router.get("/api/reports/data")
def get_report_preview(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant", "teacher"))
    report_type = clean_str(ctx["query"].get("type") or "students", 30)
    title, headers, rows = _build_report_dataset(report_type, ctx["query"], user["role"])
    return {"title": title, "headers": headers, "rows": rows, "total": len(rows)}


@router.get("/api/reports/export")
def export_report_file(ctx: Dict[str, Any]):
    user = assert_roles(ctx.get("user"), ("super_admin", "school_admin", "accountant", "teacher"))
    report_type = clean_str(ctx["query"].get("type") or "students", 30)
    fmt = clean_str(ctx["query"].get("format") or "xlsx", 10).lower()
    title, headers, rows = _build_report_dataset(report_type, ctx["query"], user["role"])

    safe_slug = report_type.lower()
    if fmt == "xlsx":
        payload = export_xlsx_bytes(title, headers, rows)
        return ResponseData(
            payload,
            status=200,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="BPS_{safe_slug}_report.xlsx"'},
        )
    if fmt == "pdf":
        payload = export_pdf_bytes(title, headers, rows)
        return ResponseData(
            payload,
            status=200,
            content_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="BPS_{safe_slug}_report.pdf"'},
        )
    if fmt == "csv":
        payload = export_csv_bytes(headers, rows)
        return ResponseData(
            payload,
            status=200,
            content_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="BPS_{safe_slug}_report.csv"'},
        )
    raise ValidationError("Unsupported export format. Use pdf, xlsx, or csv.")
