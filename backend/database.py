import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from typing import Iterator

from backend.auth import hash_password
from backend.config import DB_PATH, SCHEMA_PATH, calculate_grade, ensure_directories


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with foreign keys enabled."""
    ensure_directories()
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Initialize database schema and seed initial data if empty."""
    ensure_directories()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as fh:
        schema_sql = fh.read()
    with get_connection() as conn:
        conn.executescript(schema_sql)
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            _seed_demo_data(conn)


def _seed_demo_data(conn: sqlite3.Connection) -> None:
    today = date.today()
    today_str = today.isoformat()
    current_month = today.strftime("%Y-%m")
    prev_month_date = today.replace(day=1) - timedelta(days=1)
    prev_month = prev_month_date.strftime("%Y-%m")

    # 1. Academic Year
    conn.execute(
        "INSERT INTO academic_years (name, start_date, end_date, is_current) VALUES (?, ?, ?, 1)",
        ("2026-2027", "2026-04-01", "2027-03-31"),
    )

    # 2. Users for all 6 roles
    users_seed = [
        ("superadmin", "superadmin@brilliantpublicschool.edu", "SuperAdmin@123", "super_admin", "Dr. Arthur Vance", "+1 (555) 100-0001"),
        ("admin", "admin@brilliantpublicschool.edu", "Admin@123", "school_admin", "Margaret Holloway", "+1 (555) 100-0002"),
        ("teacher1", "sarah.jenkins@brilliantpublicschool.edu", "Teacher@123", "teacher", "Sarah Jenkins", "+1 (555) 100-0003"),
        ("accountant", "finance@brilliantpublicschool.edu", "Account@123", "accountant", "David Chen", "+1 (555) 100-0004"),
        ("parent1", "robert.carter@example.com", "Parent@123", "parent", "Robert Carter", "+1 (555) 201-1101"),
        ("student1", "emily.carter@brilliantpublicschool.edu", "Student@123", "student", "Emily Carter", "+1 (555) 201-1101"),
    ]
    user_ids = {}
    for uname, email, pwd, role, full_name, phone in users_seed:
        cur = conn.execute(
            """
            INSERT INTO users (username, email, password_hash, role, full_name, phone)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (uname, email, hash_password(pwd), role, full_name, phone),
        )
        user_ids[uname] = cur.lastrowid

    # 3. Classes
    classes_seed = [
        ("Grade 6", 6, "Middle School - Year 1"),
        ("Grade 7", 7, "Middle School - Year 2"),
        ("Grade 8", 8, "Middle School - Year 3"),
        ("Grade 9", 9, "High School - Year 1"),
        ("Grade 10", 10, "High School - Senior"),
    ]
    class_ids = {}
    for cname, order, desc in classes_seed:
        cur = conn.execute(
            "INSERT INTO classes (name, numeric_order, description) VALUES (?, ?, ?)",
            (cname, order, desc),
        )
        class_ids[cname] = cur.lastrowid

    # 4. Teachers
    teachers_seed = [
        (user_ids["teacher1"], "BPS-T-001", "Sarah Jenkins", "Female", "1988-05-14", "sarah.jenkins@brilliantpublicschool.edu", "+1 (555) 100-0003", "M.Sc. Mathematics, B.Ed.", "Mathematics", "2020-08-15", 5200.0, "42 Oakridge Lane", "Active"),
        (None, "BPS-T-002", "Michael Brooks", "Male", "1985-11-22", "michael.brooks@brilliantpublicschool.edu", "+1 (555) 100-0012", "M.A. English Literature", "English", "2019-06-10", 4950.0, "18 Maple Street", "Active"),
        (None, "BPS-T-003", "Priya Nair", "Female", "1990-02-09", "priya.nair@brilliantpublicschool.edu", "+1 (555) 100-0013", "M.Sc. Physics", "Science", "2021-04-01", 5100.0, "75 Riverview Ave", "Active"),
        (None, "BPS-T-004", "James Foster", "Male", "1983-07-30", "james.foster@brilliantpublicschool.edu", "+1 (555) 100-0014", "M.C.S. Computer Science", "Computer Science", "2018-09-01", 5400.0, "91 Cedar Boulevard", "Active"),
        (None, "BPS-T-005", "Elena Rostova", "Female", "1991-09-18", "elena.rostova@brilliantpublicschool.edu", "+1 (555) 100-0015", "M.A. History & Civics", "Social Studies", "2022-03-15", 4700.0, "14 Pinecrest Road", "Active"),
    ]
    teacher_ids = {}
    for row in teachers_seed:
        cur = conn.execute(
            """
            INSERT INTO teachers (
                user_id, employee_code, full_name, gender, dob, email, phone,
                qualification, specialization, joining_date, salary, address, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        teacher_ids[row[1]] = cur.lastrowid

    # 5. Sections
    sections_seed = [
        (class_ids["Grade 6"], "A", 35, teacher_ids["BPS-T-001"], "Room 101"),
        (class_ids["Grade 6"], "B", 35, teacher_ids["BPS-T-002"], "Room 102"),
        (class_ids["Grade 7"], "A", 35, teacher_ids["BPS-T-003"], "Room 201"),
        (class_ids["Grade 8"], "A", 35, teacher_ids["BPS-T-004"], "Room 202"),
        (class_ids["Grade 9"], "A", 35, teacher_ids["BPS-T-005"], "Room 301"),
        (class_ids["Grade 10"], "A", 35, teacher_ids["BPS-T-001"], "Room 302"),
    ]
    section_ids = {}
    for cid, sname, cap, tid, room in sections_seed:
        cur = conn.execute(
            "INSERT INTO sections (class_id, name, capacity, class_teacher_id, room_number) VALUES (?, ?, ?, ?, ?)",
            (cid, sname, cap, tid, room),
        )
        section_ids[(cid, sname)] = cur.lastrowid

    # 6. Subjects
    subjects_seed = [
        ("MATH", "Mathematics", "Core Mathematics & Algebra"),
        ("ENG", "English", "English Language & Literature"),
        ("SCI", "Science", "General Science, Physics & Chemistry"),
        ("SST", "Social Studies", "History, Geography & Civics"),
        ("CS", "Computer Science", "Computing & Programming Fundamentals"),
        ("PE", "Physical Education", "Sports, Athletics & Health"),
    ]
    subject_ids = {}
    for code, name, desc in subjects_seed:
        cur = conn.execute(
            "INSERT INTO subjects (code, name, description) VALUES (?, ?, ?)",
            (code, name, desc),
        )
        subject_ids[code] = cur.lastrowid

    # 7. Class Subjects
    subject_teacher_map = {
        "MATH": teacher_ids["BPS-T-001"],
        "ENG": teacher_ids["BPS-T-002"],
        "SCI": teacher_ids["BPS-T-003"],
        "CS": teacher_ids["BPS-T-004"],
        "SST": teacher_ids["BPS-T-005"],
        "PE": teacher_ids["BPS-T-002"],
    }
    for cname, cid in class_ids.items():
        for scode, sid in subject_ids.items():
            conn.execute(
                "INSERT INTO class_subjects (class_id, section_id, subject_id, teacher_id) VALUES (?, NULL, ?, ?)",
                (cid, sid, subject_teacher_map[scode]),
            )

    # 8. Parents
    parents_seed = [
        (user_ids["parent1"], "Robert Carter", "Father", "+1 (555) 201-1101", "robert.carter@example.com", "Civil Engineer", "240 Elmwood Drive"),
        (None, "Fatima Al-Mansoor", "Mother", "+1 (555) 201-1102", "fatima.mansoor@example.com", "Pediatrician", "88 Lakeview Terrace"),
        (None, "Daniel Kim", "Father", "+1 (555) 201-1103", "daniel.kim@example.com", "Software Architect", "512 Highland Ave"),
        (None, "claire.patel", "Mother", "+1 (555) 201-1104", "claire.patel@example.com", "Pharmacist", "33 Birchwood Court"),
    ]
    # Fix proper display name for parent 4
    parents_seed[3] = (None, "Claire Patel", "Mother", "+1 (555) 201-1104", "claire.patel@example.com", "Pharmacist", "33 Birchwood Court")
    parent_ids = []
    for row in parents_seed:
        cur = conn.execute(
            """
            INSERT INTO parents (user_id, full_name, relation_type, phone, email, occupation, address)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        parent_ids.append(cur.lastrowid)

    # 9. Students (12 students across classes)
    g6a = section_ids[(class_ids["Grade 6"], "A")]
    g6b = section_ids[(class_ids["Grade 6"], "B")]
    g7a = section_ids[(class_ids["Grade 7"], "A")]
    g8a = section_ids[(class_ids["Grade 8"], "A")]
    g9a = section_ids[(class_ids["Grade 9"], "A")]
    g10a = section_ids[(class_ids["Grade 10"], "A")]

    students_seed = [
        (user_ids["student1"], parent_ids[0], "BPS-2026-001", "101", "Emily Carter", "Female", "2014-03-12", "O+", class_ids["Grade 6"], g6a, "2024-04-05", "Robert Carter", "Father", "+1 (555) 201-1101", "robert.carter@example.com", "240 Elmwood Drive", "Active"),
        (None, parent_ids[1], "BPS-2026-002", "102", "Zayd Al-Mansoor", "Male", "2014-07-21", "A+", class_ids["Grade 6"], g6a, "2024-04-05", "Fatima Al-Mansoor", "Mother", "+1 (555) 201-1102", "fatima.mansoor@example.com", "88 Lakeview Terrace", "Active"),
        (None, parent_ids[2], "BPS-2026-003", "103", "Sophia Kim", "Female", "2014-09-05", "B+", class_ids["Grade 6"], g6a, "2024-04-08", "Daniel Kim", "Father", "+1 (555) 201-1103", "daniel.kim@example.com", "512 Highland Ave", "Active"),
        (None, parent_ids[3], "BPS-2026-004", "104", "Aarav Patel", "Male", "2014-01-18", "AB+", class_ids["Grade 6"], g6b, "2024-04-10", "Claire Patel", "Mother", "+1 (555) 201-1104", "claire.patel@example.com", "33 Birchwood Court", "Active"),
        (None, parent_ids[0], "BPS-2026-005", "201", "Liam Carter", "Male", "2013-06-28", "O+", class_ids["Grade 7"], g7a, "2023-04-03", "Robert Carter", "Father", "+1 (555) 201-1101", "robert.carter@example.com", "240 Elmwood Drive", "Active"),
        (None, parent_ids[1], "BPS-2026-006", "202", "Nadia Al-Mansoor", "Female", "2013-11-11", "A-", class_ids["Grade 7"], g7a, "2023-04-04", "Fatima Al-Mansoor", "Mother", "+1 (555) 201-1102", "fatima.mansoor@example.com", "88 Lakeview Terrace", "Active"),
        (None, parent_ids[2], "BPS-2026-007", "203", "Ethan Kim", "Male", "2013-04-19", "B+", class_ids["Grade 7"], g7a, "2023-04-06", "Daniel Kim", "Father", "+1 (555) 201-1103", "daniel.kim@example.com", "512 Highland Ave", "Active"),
        (None, None, "BPS-2026-008", "301", "Maya Lin", "Female", "2012-08-02", "O-", class_ids["Grade 8"], g8a, "2022-04-02", "Steven Lin", "Father", "+1 (555) 201-1108", "steven.lin@example.com", "19 Summit Street", "Active"),
        (None, None, "BPS-2026-009", "302", "Noah Bennett", "Male", "2012-12-14", "A+", class_ids["Grade 8"], g8a, "2022-04-02", "Laura Bennett", "Mother", "+1 (555) 201-1109", "laura.bennett@example.com", "64 Parkside Ave", "Active"),
        (None, None, "BPS-2026-010", "401", "Chloe Rivera", "Female", "2011-05-23", "B-", class_ids["Grade 9"], g9a, "2021-04-05", "Carlos Rivera", "Father", "+1 (555) 201-1110", "carlos.rivera@example.com", "105 Meadowbrook Ln", "Active"),
        (None, None, "BPS-2026-011", "402", "Lucas Wright", "Male", "2011-02-09", "AB-", class_ids["Grade 9"], g9a, "2021-04-06", "Hannah Wright", "Mother", "+1 (555) 201-1111", "hannah.wright@example.com", "72 Willow Creek", "Active"),
        (None, None, "BPS-2026-012", "501", "Aisha Siddiqui", "Female", "2010-10-30", "O+", class_ids["Grade 10"], g10a, "2020-04-01", "Tariq Siddiqui", "Father", "+1 (555) 201-1112", "tariq.siddiqui@example.com", "310 Crescent Way", "Active"),
    ]
    student_rows = []
    for row in students_seed:
        cur = conn.execute(
            """
            INSERT INTO students (
                user_id, parent_id, admission_no, roll_number, full_name, gender, dob,
                blood_group, class_id, section_id, admission_date, guardian_name,
                guardian_relation, guardian_phone, guardian_email, address, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        student_rows.append((cur.lastrowid, row[8], row[9], row[4]))

    # 10. Student & Teacher Attendance (past 5 days including today)
    for offset in range(5):
        att_date = (today - timedelta(days=offset)).isoformat()
        for idx, (sid, cid, sec_id, _) in enumerate(student_rows):
            if (idx + offset) % 7 == 0:
                status = "Absent"
                remarks = "Family / Medical leave"
            elif (idx + offset) % 11 == 0:
                status = "Late"
                remarks = "Arrived 10 mins late"
            else:
                status = "Present"
                remarks = ""
            conn.execute(
                """
                INSERT INTO student_attendance (student_id, class_id, section_id, attendance_date, status, remarks, marked_by)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (sid, cid, sec_id, att_date, status, remarks, user_ids["teacher1"]),
            )
        for t_idx, (_, tid) in enumerate(teacher_ids.items()):
            t_status = "Leave" if (offset == 1 and t_idx == 4) else "Present"
            conn.execute(
                """
                INSERT INTO teacher_attendance (teacher_id, attendance_date, status, check_in_time, marked_by)
                VALUES (?, ?, ?, ?, ?)
                """,
                (tid, att_date, t_status, "07:50" if t_status == "Present" else "", user_ids["admin"]),
            )

    # 11. Fee Structures per Class
    base_tuitions = {
        "Grade 6": 220.0,
        "Grade 7": 240.0,
        "Grade 8": 260.0,
        "Grade 9": 290.0,
        "Grade 10": 320.0,
    }
    for cname, cid in class_ids.items():
        tuition = base_tuitions[cname]
        conn.execute(
            "INSERT INTO fee_structures (class_id, fee_type, amount, frequency) VALUES (?, 'Tuition Fee', ?, 'Monthly')",
            (cid, tuition),
        )
        conn.execute(
            "INSERT INTO fee_structures (class_id, fee_type, amount, frequency) VALUES (?, 'Lab & Library Fee', ?, 'Monthly')",
            (cid, 30.0),
        )
        conn.execute(
            "INSERT INTO fee_structures (class_id, fee_type, amount, frequency) VALUES (?, 'Sports & Activity Fee', ?, 'Monthly')",
            (cid, 20.0),
        )

    # 12. Fee Invoices & Payments (previous month paid, current month mix of Paid/Partial/Unpaid/Overdue)
    inv_seq = 1
    rcpt_seq = 1
    prev_due = (today.replace(day=1) - timedelta(days=15)).isoformat()
    curr_due_past = (today - timedelta(days=3)).isoformat()
    curr_due_future = (today + timedelta(days=10)).isoformat()

    for idx, (sid, cid, _, _) in enumerate(student_rows):
        class_fee = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM fee_structures WHERE class_id = ? AND frequency = 'Monthly'",
            (cid,),
        ).fetchone()[0]
        # Previous month invoice (all Paid)
        prev_inv_no = f"INV-{prev_month.replace('-', '')}-{inv_seq:04d}"
        inv_seq += 1
        cur = conn.execute(
            """
            INSERT INTO fee_invoices (
                invoice_no, student_id, class_id, billing_month, title,
                base_amount, discount_amount, net_amount, paid_amount, due_date, status, generated_by
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, 'Paid', ?)
            """,
            (
                prev_inv_no,
                sid,
                cid,
                prev_month,
                f"{prev_month_date.strftime('%B %Y')} Monthly Fee",
                class_fee,
                class_fee,
                class_fee,
                prev_due,
                user_ids["accountant"],
            ),
        )
        prev_inv_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO fee_payments (
                receipt_no, invoice_id, student_id, amount_paid, payment_method, payment_date, remarks, collected_by
            ) VALUES (?, ?, ?, ?, 'Bank Transfer', ?, 'Previous month cleared', ?)
            """,
            (f"RCPT-{rcpt_seq:05d}", prev_inv_id, sid, class_fee, prev_due, user_ids["accountant"]),
        )
        rcpt_seq += 1

        # Current month invoice
        curr_inv_no = f"INV-{current_month.replace('-', '')}-{inv_seq:04d}"
        inv_seq += 1
        discount = 30.0 if idx in (0, 4) else 0.0
        discount_reason = "Sibling Concession" if discount > 0 else ""
        net = class_fee - discount

        if idx < 6:
            status = "Paid"
            paid = net
            due = curr_due_future
        elif idx < 8:
            status = "Partial"
            paid = round(net / 2, 2)
            due = curr_due_future
        elif idx < 10:
            status = "Unpaid"
            paid = 0.0
            due = curr_due_future
        else:
            status = "Overdue"
            paid = 0.0
            due = curr_due_past

        cur = conn.execute(
            """
            INSERT INTO fee_invoices (
                invoice_no, student_id, class_id, billing_month, title,
                base_amount, discount_amount, discount_reason, net_amount, paid_amount, due_date, status, generated_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                curr_inv_no,
                sid,
                cid,
                current_month,
                f"{today.strftime('%B %Y')} Monthly Fee",
                class_fee,
                discount,
                discount_reason,
                net,
                paid,
                due,
                status,
                user_ids["accountant"],
            ),
        )
        curr_inv_id = cur.lastrowid
        if paid > 0:
            conn.execute(
                """
                INSERT INTO fee_payments (
                    receipt_no, invoice_id, student_id, amount_paid, payment_method, payment_date, remarks, collected_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"RCPT-{rcpt_seq:05d}",
                    curr_inv_id,
                    sid,
                    paid,
                    "Cash" if idx % 2 == 0 else "Card",
                    today_str,
                    "Monthly tuition receipt",
                    user_ids["accountant"],
                ),
            )
            rcpt_seq += 1

    # 13. Exams, Schedules & Marks
    mid_start = (today - timedelta(days=25)).isoformat()
    mid_end = (today - timedelta(days=18)).isoformat()
    final_start = (today + timedelta(days=12)).isoformat()
    final_end = (today + timedelta(days=22)).isoformat()

    cur_mid = conn.execute(
        """
        INSERT INTO exams (name, exam_type, academic_year, start_date, end_date, status, description)
        VALUES (?, 'Mid-Term', '2026-2027', ?, ?, 'Published', 'First Semester Mid-Term Assessment')
        """,
        ("Mid-Term Examination 2026", mid_start, mid_end),
    )
    mid_exam_id = cur_mid.lastrowid

    cur_fin = conn.execute(
        """
        INSERT INTO exams (name, exam_type, academic_year, start_date, end_date, status, description)
        VALUES (?, 'Final', '2026-2027', ?, ?, 'Upcoming', 'Annual Final Term Examination')
        """,
        ("Annual Final Examination 2026", final_start, final_end),
    )
    final_exam_id = cur_fin.lastrowid

    core_codes = ["MATH", "ENG", "SCI", "SST", "CS"]
    for cname, cid in class_ids.items():
        for s_idx, code in enumerate(core_codes):
            sid = subject_ids[code]
            conn.execute(
                """
                INSERT INTO exam_schedules (exam_id, class_id, subject_id, exam_date, max_marks, pass_marks, room_number)
                VALUES (?, ?, ?, ?, 100, 33, ?)
                """,
                (mid_exam_id, cid, sid, (today - timedelta(days=25 - s_idx)).isoformat(), f"Hall {cid}"),
            )
            conn.execute(
                """
                INSERT INTO exam_schedules (exam_id, class_id, subject_id, exam_date, max_marks, pass_marks, room_number)
                VALUES (?, ?, ?, ?, 100, 33, ?)
                """,
                (final_exam_id, cid, sid, (today + timedelta(days=12 + s_idx)).isoformat(), f"Hall {cid}"),
            )

    # Sample marks for Mid-Term Exam
    base_scores = [92, 86, 89, 84, 95]
    for st_idx, (st_id, _, _, _) in enumerate(student_rows):
        for s_idx, code in enumerate(core_codes):
            score = max(42, min(99, base_scores[s_idx] - (st_idx % 5) * 4 + (s_idx % 2) * 2))
            grade = calculate_grade(score)
            conn.execute(
                """
                INSERT INTO exam_marks (exam_id, student_id, subject_id, marks_obtained, max_marks, is_absent, grade, remarks, entered_by)
                VALUES (?, ?, ?, ?, 100, 0, ?, ?, ?)
                """,
                (
                    mid_exam_id,
                    st_id,
                    subject_ids[code],
                    float(score),
                    grade,
                    "Well done" if score >= 80 else "Keep improving",
                    user_ids["teacher1"],
                ),
            )

    # 14. Timetable Entries (Grade 6-A and Grade 7-A)
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    slots = [
        (1, "08:00", "08:45"),
        (2, "08:50", "09:35"),
        (3, "09:40", "10:25"),
        (4, "10:45", "11:30"),
        (5, "11:35", "12:20"),
    ]
    rotation = ["MATH", "ENG", "SCI", "SST", "CS"]
    for d_idx, day in enumerate(days):
        for p_idx, (p_num, st_t, en_t) in enumerate(slots):
            code6 = rotation[(d_idx + p_idx) % len(rotation)]
            conn.execute(
                """
                INSERT INTO timetable_entries (class_id, section_id, day_of_week, period_number, start_time, end_time, subject_id, teacher_id, room_number)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Room 101')
                """,
                (class_ids["Grade 6"], g6a, day, p_num, st_t, en_t, subject_ids[code6], subject_teacher_map[code6]),
            )
            code7 = rotation[(d_idx + p_idx + 2) % len(rotation)]
            conn.execute(
                """
                INSERT INTO timetable_entries (class_id, section_id, day_of_week, period_number, start_time, end_time, subject_id, teacher_id, room_number)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Room 201')
                """,
                (class_ids["Grade 7"], g7a, day, p_num, st_t, en_t, subject_ids[code7], subject_teacher_map[code7]),
            )

    # 15. Notices
    notices_seed = [
        (
            "Annual Final Examination Schedule Released",
            f"The Annual Final Examination 2026 will commence from {final_start}. Students are advised to collect their admit cards and clear any pending monthly dues beforehand.",
            "All",
            "Urgent",
            today_str,
            (today + timedelta(days=30)).isoformat(),
            1,
            user_ids["admin"],
        ),
        (
            "Parent-Teacher Consultation Day",
            "Parents of Grade 6 through Grade 10 students are invited to review Mid-Term Report Cards this Saturday from 9:00 AM to 1:00 PM in the main auditorium.",
            "Parents",
            "Important",
            (today - timedelta(days=1)).isoformat(),
            (today + timedelta(days=14)).isoformat(),
            1,
            user_ids["admin"],
        ),
        (
            "Faculty Curriculum Review Workshop",
            "All teaching staff must attend the STEM & Digital Assessment workshop on Friday at 2:00 PM in Conference Room B.",
            "Teachers",
            "Normal",
            (today - timedelta(days=2)).isoformat(),
            (today + timedelta(days=10)).isoformat(),
            0,
            user_ids["superadmin"],
        ),
        (
            "Inter-House Science & Robotics Fair",
            "Registrations are now open for the Brilliant Public School Science & Robotics Fair. Submit team names to Ms. Priya Nair by next Wednesday.",
            "Students",
            "Important",
            today_str,
            (today + timedelta(days=20)).isoformat(),
            0,
            user_ids["teacher1"],
        ),
    ]
    for row in notices_seed:
        conn.execute(
            """
            INSERT INTO notices (title, content, target_audience, priority, publish_date, expiry_date, is_pinned, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )

    # Initial audit log
    conn.execute(
        """
        INSERT INTO audit_logs (user_id, username, action, entity, entity_id, details)
        VALUES (?, 'superadmin', 'SEED', 'system', 'init', 'Initialized Brilliant Public School database with demo data')
        """,
        (user_ids["superadmin"],),
    )
