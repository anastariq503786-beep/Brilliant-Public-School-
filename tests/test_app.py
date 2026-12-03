import http.cookiejar
import io
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import backend.backup
import backend.config
import backend.database

_TMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB = os.path.join(_TMP_DIR.name, "test_school.db")
_TEST_BACKUPS = os.path.join(_TMP_DIR.name, "backups")
os.makedirs(_TEST_BACKUPS, exist_ok=True)

backend.config.DB_PATH = _TEST_DB
backend.config.BACKUP_DIR = _TEST_BACKUPS
backend.database.DB_PATH = _TEST_DB
backend.backup.DB_PATH = _TEST_DB
backend.backup.BACKUP_DIR = _TEST_BACKUPS

from backend.database import init_db
from backend.server import SchoolHTTPHandler


class ApiClient:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))

    def request(self, method: str, path: str, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=10) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return resp.status, json.loads(raw.decode("utf-8"))
                return resp.status, raw
        except urllib.error.HTTPError as err:
            raw = err.read()
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception:
                payload = {"raw": raw.decode("utf-8", "replace")}
            err.close()
            return err.code, payload

    def login(self, username: str, password: str, role: str | None = None):
        payload = {"username": username, "password": password}
        if role:
            payload["role"] = role
        return self.request("POST", "/api/auth/login", payload)


class SchoolManagementIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), SchoolHTTPHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        _TMP_DIR.cleanup()

    def test_01_static_and_auth_boundaries(self):
        client = ApiClient(self.base_url)
        status, html = client.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Brilliant Public School", html)

        status, _ = client.request("GET", "/api/dashboard")
        self.assertEqual(status, 401)

        status, _ = client.login("admin", "WrongPassword")
        self.assertEqual(status, 401)

        status, _ = client.login("teacher1", "Teacher@123", role="super_admin")
        self.assertEqual(status, 403)

    def test_02_all_six_roles_login_and_rbac(self):
        accounts = [
            ("superadmin", "SuperAdmin@123", "super_admin"),
            ("admin", "Admin@123", "school_admin"),
            ("teacher1", "Teacher@123", "teacher"),
            ("accountant", "Account@123", "accountant"),
            ("parent1", "Parent@123", "parent"),
            ("student1", "Student@123", "student"),
        ]
        for uname, pwd, role in accounts:
            c = ApiClient(self.base_url)
            st, res = c.login(uname, pwd, role=role)
            self.assertEqual(st, 200, f"Login failed for {uname}: {res}")
            self.assertEqual(res["user"]["role"], role)
            st_d, dash = c.request("GET", "/api/dashboard")
            self.assertEqual(st_d, 200)
            self.assertEqual(dash["role"], role)

        parent_c = ApiClient(self.base_url)
        parent_c.login("parent1", "Parent@123")
        self.assertEqual(parent_c.request("GET", "/api/students")[0], 403)
        self.assertEqual(parent_c.request("GET", "/api/backups")[0], 403)
        st_p, portal = parent_c.request("GET", "/api/portal/overview")
        self.assertEqual(st_p, 200)
        self.assertGreaterEqual(len(portal["children"]), 2)

        teacher_c = ApiClient(self.base_url)
        teacher_c.login("teacher1", "Teacher@123")
        self.assertEqual(teacher_c.request("GET", "/api/fees/structures")[0], 403)
        self.assertEqual(teacher_c.request("GET", "/api/reports/data?type=fees")[0], 403)

        acc_c = ApiClient(self.base_url)
        acc_c.login("accountant", "Account@123")
        self.assertEqual(acc_c.request("GET", "/api/backups")[0], 403)
        self.assertEqual(acc_c.request("GET", "/api/reports/data?type=fees")[0], 200)

    def test_03_full_modules_workflow(self):
        admin_c = ApiClient(self.base_url)
        self.assertEqual(admin_c.login("superadmin", "SuperAdmin@123")[0], 200)

        # Classes & sections
        st, cls_data = admin_c.request("GET", "/api/classes")
        self.assertEqual(st, 200)
        first_cls = cls_data["classes"][0]
        second_cls = cls_data["classes"][1]

        # Admit & promote student
        st, stu_res = admin_c.request(
            "POST",
            "/api/students",
            {
                "full_name": "Test Student Alpha",
                "gender": "Female",
                "dob": "2014-05-10",
                "class_id": first_cls["id"],
                "section_id": first_cls["sections"][0]["id"],
                "roll_number": "999",
                "guardian_name": "Test Guardian",
                "guardian_phone": "+1 555 888 9999",
                "address": "100 Test Road",
            },
        )
        self.assertEqual(st, 200, stu_res)
        stu_id = stu_res["student"]["id"]

        st, promo_res = admin_c.request(
            "POST",
            "/api/promotions",
            {
                "student_ids": [stu_id],
                "to_class_id": second_cls["id"],
                "to_section_id": second_cls["sections"][0]["id"],
            },
        )
        self.assertEqual(st, 200)
        self.assertEqual(promo_res["promoted_count"], 1)

        # Attendance
        st, att_res = admin_c.request(
            "POST",
            "/api/attendance/students",
            {"date": "2026-12-03", "records": [{"student_id": stu_id, "status": "Present", "remarks": "On time"}]},
        )
        self.assertEqual(st, 200)
        self.assertEqual(att_res["saved"], 1)

        # Fees & receipts
        st, _ = admin_c.request(
            "POST",
            "/api/fees/generate",
            {"billing_month": "2026-11", "due_date": "2026-11-15", "class_id": second_cls["id"]},
        )
        self.assertEqual(st, 200)
        st, inv_list = admin_c.request("GET", "/api/fees/invoices?month=2026-11&search=Test%20Student")
        self.assertEqual(st, 200)
        inv = inv_list["invoices"][0]

        st, pay_res = admin_c.request(
            "POST",
            "/api/fees/pay",
            {"invoice_id": inv["id"], "amount_paid": inv["net_amount"], "payment_method": "Cash"},
        )
        self.assertEqual(st, 200)
        st, rcpt = admin_c.request("GET", f"/api/fees/receipt/{pay_res['payment_id']}")
        self.assertEqual(st, 200)
        self.assertEqual(rcpt["receipt"]["invoice_status"], "Paid")

        # Exams & auto-grade
        st, ex_list = admin_c.request("GET", "/api/exams")
        exam_id = ex_list["exams"][0]["id"]
        st, sub_list = admin_c.request("GET", "/api/subjects")
        sub_id = sub_list["subjects"][0]["id"]
        st, _ = admin_c.request(
            "POST",
            f"/api/exams/{exam_id}/marks",
            {"subject_id": sub_id, "max_marks": 100, "records": [{"student_id": stu_id, "marks_obtained": 94}]},
        )
        self.assertEqual(st, 200)
        st, rc_res = admin_c.request("GET", f"/api/exams/{exam_id}/report-card/{stu_id}")
        self.assertEqual(st, 200)
        self.assertEqual(rc_res["summary"]["overall_grade"], "A+")

        # Timetable clash detection
        st, tch_list = admin_c.request("GET", "/api/teachers")
        tid = tch_list["teachers"][0]["id"]
        st_tt, _ = admin_c.request(
            "POST",
            "/api/timetable",
            {
                "class_id": second_cls["id"],
                "section_id": second_cls["sections"][0]["id"],
                "day_of_week": "Saturday",
                "period_number": 1,
                "start_time": "08:00",
                "end_time": "08:45",
                "subject_id": sub_id,
                "teacher_id": tid,
            },
        )
        self.assertEqual(st_tt, 200)
        st_clash, _ = admin_c.request(
            "POST",
            "/api/timetable",
            {
                "class_id": first_cls["id"],
                "section_id": first_cls["sections"][0]["id"],
                "day_of_week": "Saturday",
                "period_number": 1,
                "start_time": "08:00",
                "end_time": "08:45",
                "subject_id": sub_id,
                "teacher_id": tid,
            },
        )
        self.assertEqual(st_clash, 400)

        # Notice audience scoping
        admin_c.request(
            "POST",
            "/api/notices",
            {"title": "Teachers Only Memo", "content": "Staff briefing at 3 PM", "target_audience": "Teachers", "priority": "Important"},
        )
        parent_c = ApiClient(self.base_url)
        parent_c.login("parent1", "Parent@123")
        _, p_notices = parent_c.request("GET", "/api/notices")
        self.assertFalse(any(n["title"] == "Teachers Only Memo" for n in p_notices["notices"]))

        # Exports: PDF, XLSX, CSV
        st_pdf, pdf_bytes = admin_c.request("GET", "/api/reports/export?type=students&format=pdf")
        self.assertEqual(st_pdf, 200)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))

        st_xlsx, xlsx_bytes = admin_c.request("GET", "/api/reports/export?type=fees&format=xlsx")
        self.assertEqual(st_xlsx, 200)
        with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
            self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())

        # Backup & restore
        st_bk, bk_res = admin_c.request("POST", "/api/backups", {})
        self.assertEqual(st_bk, 200)
        st_rs, _ = admin_c.request("POST", "/api/backups/restore", {"filename": bk_res["backup"]["filename"]})
        self.assertEqual(st_rs, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
