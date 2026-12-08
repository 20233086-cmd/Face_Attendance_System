from datetime import date, datetime, timedelta
from typing import List, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.db import models
from backend.db.models import Class, Student, StudentClass, AttendanceSession, AttendanceLog


# ============ STUDENT ============
def get_students(db: Session, class_id: Optional[int] = None):
    """Lấy danh sách sinh viên kèm thông tin lớp học từ bảng classes."""
    query = db.query(
        Student.id,
        Student.student_code,
        Student.full_name,
        Student.email,
        Student.phone,
        Student.is_face_registered,
        Class.class_name,
        Class.class_code
    ).outerjoin(StudentClass, Student.id == StudentClass.student_id)\
     .outerjoin(Class, StudentClass.class_id == Class.id)

    if class_id:
        query = query.filter(Class.id == class_id)

    results = query.all()
    
    students_list = []
    for row in results:
        # Tự sinh đường dẫn tĩnh dựa theo student_code
        photo_url = f"uploads/students/{row.student_code}.jpg"
        
        students_list.append({
            "id": row.id,
            "student_code": row.student_code,
            "full_name": row.full_name,
            "email": row.email,
            "phone": row.phone,
            "is_face_registered": row.is_face_registered,
            "class_name": row.class_name,
            "class_code": row.class_code,
            "photo_url": photo_url
        })
        
    return students_list

def create_student(db: Session, student_code: str, full_name: str, email: Optional[str] = None, phone: Optional[str] = None, class_id: Optional[int] = None):
    db_student = Student(
        student_code=student_code,
        full_name=full_name,
        email=email,
        phone=phone
    )
    db.add(db_student)
    db.commit()
    db.refresh(db_student)
    
    if class_id:
        student_class = StudentClass(student_id=db_student.id, class_id=class_id)
        db.add(student_class)
        db.commit()

    return db_student

def get_student_by_code(db: Session, student_code: str) -> Student | None:
    return db.query(Student).filter(Student.student_code == student_code).first()


def mark_face_registered(db: Session, student_code: str):
    student = get_student_by_code(db, student_code)
    if student:
        student.is_face_registered = 1
        db.commit()
    return student


def delete_student(db: Session, student_identifier: str):
    # 1. Tìm sinh viên theo ID hoặc Mã sinh viên
    if student_identifier.isdigit():
        student = db.query(Student).filter(Student.id == int(student_identifier)).first()
    else:
        student = get_student_by_code(db, student_identifier)

    if student:
        # 2. Xóa tất cả lịch sử điểm danh của sinh viên này trong AttendanceLog trước
        db.query(AttendanceLog).filter(AttendanceLog.student_id == student.id).delete()

        # 3. Xóa liên kết lớp học trong StudentClass
        db.query(StudentClass).filter(StudentClass.student_id == student.id).delete()

        # 4. Xóa sinh viên khỏi bảng Student
        db.delete(student)
        
        # 5. Commit tất cả thay đổi vào Database
        db.commit()
        return student
        
    return None


# ============ CLASS ============

def create_class(db: Session, class_code: str, class_name: str,
                 subject_name: str | None = None, teacher_name: str | None = None) -> Class:
    class_obj = Class(
        class_code=class_code, class_name=class_name,
        subject_name=subject_name, teacher_name=teacher_name
    )
    db.add(class_obj)
    db.commit()
    db.refresh(class_obj)
    return class_obj


def get_all_classes_with_student_count(db: Session):
    """Lấy danh sách các lớp học kèm TỔNG SỐ SINH VIÊN của mỗi lớp."""
    results = db.query(
        Class.id,
        Class.class_code,
        Class.class_name,
        Class.subject_name,
        Class.teacher_name,
        func.count(StudentClass.student_id).label("total_students")
    ).outerjoin(StudentClass, Class.id == StudentClass.class_id)\
     .group_by(Class.id).all()

    classes_list = []
    for row in results:
        classes_list.append({
            "id": row.id,
            "class_code": row.class_code,
            "class_name": row.class_name,
            "subject_name": row.subject_name,
            "teacher_name": row.teacher_name,
            "total_students": row.total_students
        })
    return classes_list


def enroll_student_to_class(db: Session, student_id: int, class_id: int):
    link = StudentClass(student_id=student_id, class_id=class_id)
    db.add(link)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return link


def get_class_by_id(db: Session, class_id: int):
    return db.query(Class).filter(Class.id == class_id).first()


# ============ ATTENDANCE SESSION ============

def get_or_create_session(db: Session, class_id: int, session_date: date) -> AttendanceSession:
    """Tạo mới hoặc lấy phiên điểm danh trong ngày (có gắn cờ is_active = True)."""
    session_obj = db.query(AttendanceSession).filter(
        AttendanceSession.class_id == class_id,
        AttendanceSession.session_date == session_date,
    ).first()
    
    if not session_obj:
        session_obj = AttendanceSession(class_id=class_id, session_date=session_date)
        db.add(session_obj)
        db.commit()
        db.refresh(session_obj)
    return session_obj


def get_active_session(db: Session, class_id: int):
    """Lấy phiên điểm danh hiện tại và kiểm tra thời hạn 15 phút."""
    session = db.query(AttendanceSession)\
                .filter(AttendanceSession.class_id == class_id)\
                .order_by(AttendanceSession.created_at.desc()).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Chưa có phiên điểm danh nào cho lớp này.")
        
    # # Tính thời điểm hết hạn (15 phút kể từ lúc khởi tạo phiên)
    # created_time = session.created_at or datetime.now()
    # expire_time = created_time + timedelta(minutes=15)
    
    # # Kiểm tra quá 15 phút hoặc session đã bị tắt
    # if datetime.now() > expire_time or (hasattr(session, 'is_active') and not session.is_active):
    #     if hasattr(session, 'is_active'):
    #         session.is_active = False
    #         db.commit()
    #     raise HTTPException(status_code=400, detail="⏱️ Đã hết thời gian điểm danh tự động (15 phút)!")
        
    return session


# ============ ATTENDANCE LOG ============
def get_or_create_today_session(db: Session, class_id: int) -> AttendanceSession:
    """
    Tự động lấy hoặc tạo phiên điểm danh cho LỚP HỌC trong NGÀY HÔM NAY.
    Mỗi ngày mới sẽ sinh ra 1 session_id mới!
    """
    today = date.today()
    
    # 1. Tìm phiên điểm danh của lớp trong đúng ngày hôm nay
    session_obj = db.query(AttendanceSession).filter(
        AttendanceSession.class_id == class_id,
        AttendanceSession.session_date == today
    ).order_by(AttendanceSession.id.desc()).first()
    
    # 2. Nếu hôm nay chưa có phiên nào -> Tạo phiên mới hoàn toàn
    if not session_obj:
        session_obj = AttendanceSession(
            class_id=class_id, 
            session_date=today,
            created_at=datetime.now(),
            is_active=True
        )
        db.add(session_obj)
        db.commit()
        db.refresh(session_obj)
        return session_obj

    # 3. Kiểm tra nếu phiên đã bị tắt thủ công
    if hasattr(session_obj, 'is_active') and not session_obj.is_active:
        raise HTTPException(status_code=400, detail="⏱️ Phiên điểm danh này đã bị đóng!")

    # 4. Kiểm tra thời hạn 15 phút của phiên hôm nay
    created_time = session_obj.created_at or datetime.now()
    expire_time = created_time + timedelta(minutes=15)
    
    if datetime.now() > expire_time:
        if hasattr(session_obj, 'is_active'):
            session_obj.is_active = False
            db.commit()
        raise HTTPException(status_code=400, detail="⏱️ Đã hết thời gian điểm danh tự động (15 phút)!")

    return session_obj

def get_class_student_codes(db: Session, class_id: int) -> list[str]:
    """Lấy danh sách mã sinh viên (student_code) đăng ký trong lớp học"""
    results = db.query(Student.student_code)\
                .join(StudentClass, Student.id == StudentClass.student_id)\
                .filter(StudentClass.class_id == class_id).all()
    return [r.student_code for r in results]

def check_already_attended(db: Session, session_id: int, student_id: int) -> bool:
    existing = db.query(AttendanceLog).filter(
        AttendanceLog.session_id == session_id,
        AttendanceLog.student_id == student_id,
    ).first()
    return existing is not None


def create_attendance_log(db: Session, session_id: int, student_id: int,
                          confidence_score: float, snapshot_path: str | None = None):
    if check_already_attended(db, session_id, student_id):
        return None

    log = AttendanceLog(
        session_id=session_id,
        student_id=student_id,
        confidence_score=confidence_score,
        snapshot_path=snapshot_path,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_session_attendance_report(db: Session, session_id: int):
    """
    Lấy danh sách TOÀN BỘ sinh viên trong lớp theo phiên điểm danh.
    Trả về đầy đủ thông tin phục vụ hiển thị lịch sử và xuất file Excel.
    """
    session = db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
    if not session:
        return None, []

    # Outer join để lấy cả sinh viên chưa điểm danh (Vắng)
    results = db.query(
        Student.student_code,
        Student.full_name,
        Student.email,
        AttendanceLog.created_at.label("checkin_time"),
        AttendanceLog.confidence_score
    ).select_from(StudentClass)\
     .join(Student, StudentClass.student_id == Student.id)\
     .outerjoin(AttendanceLog, (AttendanceLog.student_id == Student.id) & (AttendanceLog.session_id == session_id))\
     .filter(StudentClass.class_id == session.class_id).all()

    report_list = []
    for row in results:
        is_present = row.checkin_time is not None
        report_list.append({
            "student_code": row.student_code,
            "full_name": row.full_name,
            "email": row.email,
            "status": "x" if is_present else "0",  # 'x' = Có mặt, '0' = Vắng
            "status_text": "Có mặt" if is_present else "Vắng",
            "checkin_time": row.checkin_time.strftime("%H:%M:%S") if is_present else None,
            "confidence_score": row.confidence_score if is_present else 0.0
        })

    return session, report_list