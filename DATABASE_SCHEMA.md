# Brilliant Public School — Relational Database Structure

The system uses **SQLite 3** (`data/brilliant_school.db`) with foreign-key enforcement (`PRAGMA foreign_keys = ON`) and indexed lookup paths defined in `backend/schema.sql`.

## Entity-Relationship Overview

```
users (1) ──────< (0..1) teachers ──< sections (class_teacher_id)
  │                          │
  ├── (0..1) parents ──< students >── classes ──< sections
  │                          │           │
  └── (0..1) students        │           ├──< class_subjects >── subjects
                             │           ├──< fee_structures
                             │           └──< timetable_entries
                             │
                             ├──< student_attendance
                             ├──< student_promotions
                             ├──< fee_invoices ──< fee_payments
                             └──< exam_marks >── exams
```

## Core Tables & Relationships

| Table | Purpose | Key Relationships & Constraints |
|---|---|---|
| `users` | Authentication & RBAC accounts | `role IN ('super_admin','school_admin','teacher','student','parent','accountant')`, salted PBKDF2 password hashes |
| `academic_years` | Active school session metadata | `name UNIQUE`, `is_current` |
| `classes` | Grade levels (e.g., Grade 6–10) | `numeric_order` for ordered sorting & promotion |
| `sections` | Class divisions (A, B, etc.) | `class_id -> classes(id)`, `class_teacher_id -> teachers(id)`, `UNIQUE(class_id, name)` |
| `teachers` | Faculty directory & salaries | `user_id -> users(id)`, `employee_code UNIQUE` |
| `subjects` | School subject catalog | `code UNIQUE`, `name` |
| `class_subjects` | Subject & teacher assignments | `class_id -> classes(id)`, `subject_id -> subjects(id)`, `teacher_id -> teachers(id)` |
| `parents` | Guardian accounts & contact info | `user_id -> users(id)` |
| `students` | Student admissions & profiles | `user_id -> users(id)`, `parent_id -> parents(id)`, `class_id -> classes(id)`, `section_id -> sections(id)`, `admission_no UNIQUE` |
| `student_promotions` | Historical promotion log | `student_id -> students(id)`, `from_class_id`, `to_class_id` |
| `student_attendance` | Daily student attendance | `student_id -> students(id)`, `UNIQUE(student_id, attendance_date)` |
| `teacher_attendance` | Daily faculty attendance | `teacher_id -> teachers(id)`, `UNIQUE(teacher_id, attendance_date)` |
| `fee_structures` | Per-class fee heads & amounts | `class_id -> classes(id)`, `UNIQUE(class_id, fee_type)` |
| `fee_invoices` | Monthly/term student fee bills | `student_id -> students(id)`, `class_id -> classes(id)`, `invoice_no UNIQUE` |
| `fee_payments` | Collected payments & receipts | `invoice_id -> fee_invoices(id)`, `student_id -> students(id)`, `receipt_no UNIQUE` |
| `exams` | Examination definitions | `exam_type`, `status ('Upcoming','Ongoing','Completed','Published')` |
| `exam_schedules` | Subject dates, max & pass marks | `exam_id -> exams(id)`, `class_id -> classes(id)`, `subject_id -> subjects(id)` |
| `exam_marks` | Student marks & auto-grades | `exam_id -> exams(id)`, `student_id -> students(id)`, `subject_id -> subjects(id)`, `UNIQUE(exam_id, student_id, subject_id)` |
| `timetable_entries` | Weekly class & teacher periods | `class_id`, `section_id`, `subject_id`, `teacher_id`, `UNIQUE(class_id, section_id, day_of_week, period_number)` |
| `notices` | Audience-targeted announcements | `target_audience IN ('All','Students','Teachers','Parents','Staff')`, `priority` |
| `audit_logs` | Security & activity trail | `user_id -> users(id)`, `action`, `entity`, `details` |
| `backup_history` | Snapshot metadata | `filename`, `size_bytes`, `backup_type`, `created_by -> users(id)` |
