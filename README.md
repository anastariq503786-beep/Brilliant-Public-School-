# Brilliant Public School — School Management Software

A complete, responsive, blue-and-white web-based School Management System built for **Brilliant Public School** with 6 role-based portals, 11 integrated modules, genuine PDF & Excel (`.xlsx`) reporting, and SQLite backup/restore safety.

## Features & Modules
1. **Role-Based Access Control (6 Roles)**: `Super Admin`, `School Admin`, `Teacher`, `Student`, `Parent`, `Accountant`.
2. **Dashboard**: Total students, teachers, classes, present/absent today, fee collection summary, upcoming exams, notices, and interactive SVG charts.
3. **Student Management**: Add, edit, delete, search, filter, admission form with photo upload, student profile, and printable Student ID Card.
4. **Teacher Management**: Teacher profiles, subject/class assignments, and daily teacher attendance.
5. **Class Management**: Classes, sections, class teacher & subject assignments, and bulk Student Promotion with promotion history.
6. **Attendance System**: Daily student attendance by class/section, teacher attendance, absent student list with guardian phone, and monthly attendance reports.
7. **Fee Management**: Per-class fee structures, bulk monthly fee generation, Paid/Partial/Unpaid/Overdue tracking, discounts/concessions, and printable payment receipts.
8. **Exam & Result System**: Exam & subject scheduling, marks entry with auto-calculated grades & percentages, class-wise ranked result sheets, and printable Report Cards.
9. **Timetable**: Class-wise weekly timetable and teacher-wise timetable view with conflict detection.
10. **Notices & Announcements**: Audience-targeted (`All`, `Students`, `Teachers`, `Parents`, `Staff`) notice board.
11. **Parent & Student Portal**: Child switcher, attendance summary, fees & receipts, exam results, timetable, and notices.
12. **Reports & Exports**: Student, Fee, Attendance, and Result reports exported in **PDF**, **Excel (.xlsx)**, and **CSV**.
13. **Security & Data Safety**: Salted PBKDF2-SHA256 password hashing, HMAC-SHA256 `HttpOnly` session cookies, audit logs, and hot `.db` backup & restore.

## Demo Login Details (All 6 Roles)

| Role | Username | Password |
|---|---|---|
| **Super Admin** | `superadmin` | `SuperAdmin@123` |
| **School Admin** | `admin` | `Admin@123` |
| **Teacher** | `teacher1` | `Teacher@123` |
| **Accountant** | `accountant` | `Account@123` |
| **Parent** | `parent1` | `Parent@123` |
| **Student** | `student1` | `Student@123` |

## Step-by-Step Setup Instructions

1. **Prerequisites**: Python 3.10+ (zero external pip packages required — runs purely on Python's built-in standard library).
2. **Initialize & Start Server**:
   ```powershell
   python run.py --port 8080
   ```
   Or on Windows, double-click **`start_school_erp.bat`**.
3. **Open in Browser**:
   Navigate to `http://127.0.0.1:8080`.
4. **Database & Backups**:
   - The SQLite database is automatically created and seeded on first run at `data/brilliant_school.db`.
   - Snapshots created from **Users & Backups** are stored in `backups/`.

## Project Documentation
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — Relational database design & entity relationships.
- [USER_GUIDE.md](USER_GUIDE.md) — Step-by-step usage guide for Admin, Teacher, and Parent.
