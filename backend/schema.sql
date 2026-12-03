PRAGMA foreign_keys = ON;

-- 1. Users & Authentication
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('super_admin', 'school_admin', 'teacher', 'student', 'parent', 'accountant')),
    full_name TEXT NOT NULL,
    phone TEXT,
    avatar_url TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    last_login TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 2. Academic Years
CREATE TABLE IF NOT EXISTS academic_years (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    is_current INTEGER NOT NULL DEFAULT 0
);

-- 3. Classes
CREATE TABLE IF NOT EXISTS classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    numeric_order INTEGER NOT NULL DEFAULT 1,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 4. Teachers
CREATE TABLE IF NOT EXISTS teachers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    employee_code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    gender TEXT NOT NULL DEFAULT 'Male' CHECK(gender IN ('Male', 'Female', 'Other')),
    dob TEXT,
    email TEXT,
    phone TEXT NOT NULL,
    qualification TEXT,
    specialization TEXT,
    joining_date TEXT NOT NULL,
    salary REAL NOT NULL DEFAULT 0,
    address TEXT,
    photo_url TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active', 'On Leave', 'Inactive')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 5. Sections
CREATE TABLE IF NOT EXISTS sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    capacity INTEGER NOT NULL DEFAULT 40,
    class_teacher_id INTEGER REFERENCES teachers(id) ON DELETE SET NULL,
    room_number TEXT,
    UNIQUE(class_id, name)
);

-- 6. Subjects
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT
);

-- 7. Class-Subject-Teacher Mapping
CREATE TABLE IF NOT EXISTS class_subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    section_id INTEGER REFERENCES sections(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    teacher_id INTEGER REFERENCES teachers(id) ON DELETE SET NULL,
    UNIQUE(class_id, section_id, subject_id)
);

-- 8. Parents / Guardians
CREATE TABLE IF NOT EXISTS parents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    full_name TEXT NOT NULL,
    relation_type TEXT NOT NULL DEFAULT 'Father',
    phone TEXT NOT NULL,
    email TEXT,
    occupation TEXT,
    address TEXT,
    national_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 9. Students
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    parent_id INTEGER REFERENCES parents(id) ON DELETE SET NULL,
    admission_no TEXT UNIQUE NOT NULL,
    roll_number TEXT NOT NULL,
    full_name TEXT NOT NULL,
    gender TEXT NOT NULL CHECK(gender IN ('Male', 'Female', 'Other')),
    dob TEXT NOT NULL,
    blood_group TEXT,
    class_id INTEGER NOT NULL REFERENCES classes(id),
    section_id INTEGER NOT NULL REFERENCES sections(id),
    admission_date TEXT NOT NULL,
    guardian_name TEXT NOT NULL,
    guardian_relation TEXT NOT NULL DEFAULT 'Father',
    guardian_phone TEXT NOT NULL,
    guardian_email TEXT,
    address TEXT NOT NULL,
    emergency_contact TEXT,
    medical_notes TEXT,
    previous_school TEXT,
    photo_url TEXT,
    status TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active', 'Promoted', 'Graduated', 'Inactive', 'Transferred')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 10. Student Promotions History
CREATE TABLE IF NOT EXISTS student_promotions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    from_class_id INTEGER NOT NULL REFERENCES classes(id),
    from_section_id INTEGER NOT NULL REFERENCES sections(id),
    to_class_id INTEGER NOT NULL REFERENCES classes(id),
    to_section_id INTEGER NOT NULL REFERENCES sections(id),
    academic_year TEXT NOT NULL,
    promoted_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    remarks TEXT,
    promoted_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 11. Student Attendance
CREATE TABLE IF NOT EXISTS student_attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    class_id INTEGER NOT NULL REFERENCES classes(id),
    section_id INTEGER NOT NULL REFERENCES sections(id),
    attendance_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Present', 'Absent', 'Late', 'Excused')),
    remarks TEXT,
    marked_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(student_id, attendance_date)
);

-- 12. Teacher Attendance
CREATE TABLE IF NOT EXISTS teacher_attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    teacher_id INTEGER NOT NULL REFERENCES teachers(id) ON DELETE CASCADE,
    attendance_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Present', 'Absent', 'Late', 'Leave')),
    check_in_time TEXT,
    remarks TEXT,
    marked_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(teacher_id, attendance_date)
);

-- 13. Fee Structures
CREATE TABLE IF NOT EXISTS fee_structures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    fee_type TEXT NOT NULL,
    amount REAL NOT NULL CHECK(amount >= 0),
    frequency TEXT NOT NULL DEFAULT 'Monthly' CHECK(frequency IN ('Monthly', 'Quarterly', 'Annual', 'One-Time')),
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(class_id, fee_type)
);

-- 14. Fee Invoices
CREATE TABLE IF NOT EXISTS fee_invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    class_id INTEGER NOT NULL REFERENCES classes(id),
    billing_month TEXT NOT NULL,
    title TEXT NOT NULL,
    base_amount REAL NOT NULL CHECK(base_amount >= 0),
    discount_amount REAL NOT NULL DEFAULT 0 CHECK(discount_amount >= 0),
    discount_reason TEXT,
    late_fine REAL NOT NULL DEFAULT 0 CHECK(late_fine >= 0),
    net_amount REAL NOT NULL CHECK(net_amount >= 0),
    paid_amount REAL NOT NULL DEFAULT 0 CHECK(paid_amount >= 0),
    due_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Unpaid' CHECK(status IN ('Paid', 'Partial', 'Unpaid', 'Overdue')),
    generated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(student_id, billing_month, title)
);

-- 15. Fee Payments & Receipts
CREATE TABLE IF NOT EXISTS fee_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_no TEXT UNIQUE NOT NULL,
    invoice_id INTEGER NOT NULL REFERENCES fee_invoices(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    amount_paid REAL NOT NULL CHECK(amount_paid > 0),
    payment_method TEXT NOT NULL CHECK(payment_method IN ('Cash', 'Bank Transfer', 'Card', 'Cheque', 'Online')),
    reference_no TEXT,
    payment_date TEXT NOT NULL,
    remarks TEXT,
    collected_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 16. Exams
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    exam_type TEXT NOT NULL DEFAULT 'Term' CHECK(exam_type IN ('Unit Test', 'Mid-Term', 'Final', 'Practical', 'Term')),
    academic_year TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Upcoming' CHECK(status IN ('Upcoming', 'Ongoing', 'Completed', 'Published')),
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 17. Exam Schedules / Subjects
CREATE TABLE IF NOT EXISTS exam_schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    exam_date TEXT NOT NULL,
    max_marks REAL NOT NULL DEFAULT 100 CHECK(max_marks > 0),
    pass_marks REAL NOT NULL DEFAULT 33 CHECK(pass_marks >= 0),
    room_number TEXT,
    UNIQUE(exam_id, class_id, subject_id)
);

-- 18. Exam Marks
CREATE TABLE IF NOT EXISTS exam_marks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    marks_obtained REAL NOT NULL DEFAULT 0 CHECK(marks_obtained >= 0),
    max_marks REAL NOT NULL DEFAULT 100 CHECK(max_marks > 0),
    is_absent INTEGER NOT NULL DEFAULT 0,
    grade TEXT NOT NULL,
    remarks TEXT,
    entered_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(exam_id, student_id, subject_id)
);

-- 19. Timetable Entries
CREATE TABLE IF NOT EXISTS timetable_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    section_id INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    day_of_week TEXT NOT NULL CHECK(day_of_week IN ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday')),
    period_number INTEGER NOT NULL CHECK(period_number >= 1),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    teacher_id INTEGER REFERENCES teachers(id) ON DELETE SET NULL,
    room_number TEXT,
    UNIQUE(class_id, section_id, day_of_week, period_number)
);

-- 20. Notices & Announcements
CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    target_audience TEXT NOT NULL DEFAULT 'All' CHECK(target_audience IN ('All', 'Students', 'Teachers', 'Parents', 'Staff')),
    priority TEXT NOT NULL DEFAULT 'Normal' CHECK(priority IN ('Normal', 'Important', 'Urgent')),
    publish_date TEXT NOT NULL,
    expiry_date TEXT,
    is_pinned INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 21. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    username TEXT,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    entity_id TEXT,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 22. Backup History
CREATE TABLE IF NOT EXISTS backup_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    backup_type TEXT NOT NULL DEFAULT 'Manual',
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Performance Indexes
CREATE INDEX IF NOT EXISTS idx_students_class_sec ON students(class_id, section_id);
CREATE INDEX IF NOT EXISTS idx_students_parent ON students(parent_id);
CREATE INDEX IF NOT EXISTS idx_stu_att_date ON student_attendance(attendance_date, class_id, section_id);
CREATE INDEX IF NOT EXISTS idx_tch_att_date ON teacher_attendance(attendance_date);
CREATE INDEX IF NOT EXISTS idx_fee_inv_student ON fee_invoices(student_id, billing_month, status);
CREATE INDEX IF NOT EXISTS idx_exam_marks_lookup ON exam_marks(exam_id, student_id);
CREATE INDEX IF NOT EXISTS idx_timetable_class ON timetable_entries(class_id, section_id, day_of_week);
CREATE INDEX IF NOT EXISTS idx_timetable_teacher ON timetable_entries(teacher_id, day_of_week);
CREATE INDEX IF NOT EXISTS idx_notices_audience ON notices(target_audience, publish_date);
