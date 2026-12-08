from sqlalchemy import (
    Column, Integer, String, DateTime, Date, ForeignKey, Enum,
    UniqueConstraint, Float, Text, Boolean
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from backend.core.database import Base


class AttendanceStatus(str, enum.Enum):
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"


class Class(Base):
    """Lớp học / Buổi học"""
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    class_code = Column(String(20), unique=True, nullable=False, index=True)  # vd: SE1801
    class_name = Column(String(100), nullable=False)
    subject_name = Column(String(100), nullable=True)
    teacher_name = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    students = relationship("StudentClass", back_populates="class_")
    sessions = relationship("AttendanceSession", back_populates="class_")


class Student(Base):
    """Sinh viên"""
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_code = Column(String(20), unique=True, nullable=False, index=True)  # MSSV -> dùng làm ID trong ChromaDB
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=True)
    phone = Column(String(15), nullable=True)
    avatar_path = Column(String(255), nullable=True)  # đường dẫn ảnh đại diện đã đăng ký
    is_face_registered = Column(Integer, default=0)   # 0 = chưa có vector trong ChromaDB, 1 = đã có
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    classes = relationship("StudentClass", back_populates="student")
    attendance_logs = relationship("AttendanceLog", back_populates="student")


class StudentClass(Base):
    """Bảng trung gian N-N: Sinh viên <-> Lớp học"""
    __tablename__ = "student_classes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)

    student = relationship("Student", back_populates="classes")
    class_ = relationship("Class", back_populates="students")

    __table_args__ = (UniqueConstraint("student_id", "class_id", name="uq_student_class"),)


class AttendanceSession(Base):
    """Một buổi điểm danh cụ thể của một lớp (vd: buổi học ngày 18/08/2026)"""
    __tablename__ = "attendance_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    session_date = Column(Date, nullable=False)
    start_time = Column(DateTime(timezone=True), nullable=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    class_ = relationship("Class", back_populates="sessions")
    logs = relationship("AttendanceLog", back_populates="session")

    __table_args__ = (UniqueConstraint("class_id", "session_date", name="uq_class_session_date"),)


class AttendanceLog(Base):
    """Lịch sử điểm danh - mỗi lần 1 sinh viên được nhận diện thành công trong 1 session"""
    __tablename__ = "attendance_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    checkin_time = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(Enum(AttendanceStatus), default=AttendanceStatus.PRESENT)
    confidence_score = Column(Float, nullable=True)  # độ tương đồng cosine trả về từ ChromaDB
    snapshot_path = Column(String(255), nullable=True)  # lưu ảnh chụp lúc điểm danh (audit/trace)

    session = relationship("AttendanceSession", back_populates="logs")
    student = relationship("Student", back_populates="attendance_logs")

    # 1 sinh viên chỉ điểm danh 1 lần / session -> chống check-in trùng
    __table_args__ = (UniqueConstraint("session_id", "student_id", name="uq_session_student"),)


# Phân quyền GiaoVien và HocSinh
class UserRole(str, enum.Enum):
    TEACHER = "teacher"
    STUDENT = "student"


class User(Base):
    """Bảng tài khoản người dùng"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.TEACHER, nullable=False)
    
    # Nếu là sinh viên, liên kết trực tiếp với bảng Student để lọc dữ liệu
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"), nullable=True)
    student = relationship("Student")
