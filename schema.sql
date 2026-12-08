-- ============================================
-- Face Attendance System - MySQL Schema
-- Chạy file này nếu muốn tạo DB thủ công thay vì
-- để SQLAlchemy tự sinh bảng qua Base.metadata.create_all()
-- ============================================

CREATE DATABASE IF NOT EXISTS face_attendance
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE face_attendance;

-- ---------- Bảng Lớp học ----------
CREATE TABLE classes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    class_code VARCHAR(20) NOT NULL UNIQUE,
    class_name VARCHAR(100) NOT NULL,
    subject_name VARCHAR(100),
    teacher_name VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------- Bảng Sinh viên ----------
CREATE TABLE students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_code VARCHAR(20) NOT NULL UNIQUE,   -- dùng làm ID trong ChromaDB
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(15),
    avatar_path VARCHAR(255),
    is_face_registered TINYINT DEFAULT 0,        -- 0/1: đã có vector trong ChromaDB chưa
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------- Bảng trung gian Sinh viên <-> Lớp ----------
CREATE TABLE student_classes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    class_id INT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE CASCADE,
    UNIQUE KEY uq_student_class (student_id, class_id)
) ENGINE=InnoDB;

-- ---------- Bảng Buổi điểm danh ----------
CREATE TABLE attendance_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    class_id INT NOT NULL,
    session_date DATE NOT NULL,
    start_time DATETIME,
    end_time DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE CASCADE,
    UNIQUE KEY uq_class_session_date (class_id, session_date)
) ENGINE=InnoDB;

-- ---------- Bảng Lịch sử điểm danh ----------
CREATE TABLE attendance_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    student_id INT NOT NULL,
    checkin_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    status ENUM('present', 'late', 'absent') DEFAULT 'present',
    confidence_score FLOAT,           -- độ tương đồng cosine từ ChromaDB
    snapshot_path VARCHAR(255),       -- ảnh chụp lúc điểm danh (phục vụ audit)
    FOREIGN KEY (session_id) REFERENCES attendance_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    UNIQUE KEY uq_session_student (session_id, student_id)  -- chống điểm danh trùng
) ENGINE=InnoDB;

-- ---------- Index phục vụ tra cứu nhanh ----------
CREATE INDEX idx_attendance_logs_checkin ON attendance_logs(checkin_time);
CREATE INDEX idx_student_full_name ON students(full_name);
