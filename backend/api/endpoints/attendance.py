"""[Leader tích hợp + TV3] API Điểm danh & Lớp học"""

from datetime import date
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Form, status
from sqlalchemy.orm import Session
import numpy as np
import cv2

from backend.core.database import get_db
from backend.core.security import get_current_user  # ✅ Xác thực JWT Token
from backend.db import crud
from backend.db.models import Class, User
from backend.ai.detector import FaceDetector
from backend.ai.recognizer import FaceRecognizer
from backend.ai.vector_store import chroma_manager

router = APIRouter(tags=["Attendance & Classes"])

# 🛑 Khởi tạo AI Model 1 lần duy nhất khi Server khởi động
detector = FaceDetector()
recognizer = FaceRecognizer()


@router.post("/attendance/check-in")
async def check_in(
    class_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="Ảnh không hợp lệ")

    cropped_faces, bboxes = detector.detect_and_crop(img)
    if not cropped_faces:
        return {"status": "no_face", "message": "Không phát hiện khuôn mặt nào trong ảnh"}

    main_face = cropped_faces[0]
    main_bbox = bboxes[0] if len(bboxes) > 0 else [0, 0, 0, 0]

    embedding = recognizer.get_embedding(main_face)
    identified = chroma_manager.identify(embedding)

    if identified is None:
        return {"status": "unknown", "bbox": main_bbox, "message": "Không nhận diện được sinh viên"}

    student_code = identified["student_code"]
    student = crud.get_student_by_code(db, student_code)
    
    if not student:
        raise HTTPException(
            status_code=409, 
            detail="Dữ liệu không đồng bộ: sinh viên không tồn tại trong MySQL"
        )

    cls = crud.get_class_by_id(db, class_id)
    if not cls:
        raise HTTPException(
            status_code=404, 
            detail=f"Lớp học id={class_id} không tồn tại!"
        )

    session_obj = crud.get_or_create_session(db, class_id=class_id, session_date=date.today())

    log = crud.create_attendance_log(
        db,
        session_id=session_obj.id,
        student_id=student.id,
        confidence_score=identified["similarity"],
    )

    if log is None:
        return {
            "status": "already_checked_in",
            "student_code": student.student_code,
            "name": student.full_name,
            "bbox": main_bbox,
            "message": "Sinh viên đã điểm danh trước đó",
        }

    checkin_time_str = log.checkin_time.strftime("%H:%M:%S %d/%m/%Y") if hasattr(log.checkin_time, 'strftime') else str(log.checkin_time)

    return {
        "status": "success",
        "student_code": student.student_code,
        "name": student.full_name,
        "bbox": main_bbox,
        "similarity": round(float(identified["similarity"]), 4),
        "checkin_time": checkin_time_str,
    }


@router.get("/classes")
def get_classes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    classes = db.query(Class).all()
    return [
        {
            "id": c.id,
            "class_code": c.class_code,
            "class_name": getattr(c, "class_name", f"Lớp {c.class_code}")
        }
        for c in classes
    ]


@router.post("/attendance/auto-check-in-batch")
async def auto_check_in_batch(
    class_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    # current_user: User = Depends(get_current_user)
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="Ảnh không hợp lệ")

    cropped_faces, bboxes = detector.detect_and_crop(img)
    if not cropped_faces:
        return {"status": "success", "detected_count": 0, "results": []}

    # 1. LẤY DANH SÁCH MSSV THUỘC LỚP NÀY
    valid_student_codes = crud.get_class_student_codes(db, class_id=class_id)

    # 2. Tạo hoặc lấy phiên điểm danh của ngày hôm nay
    session_obj = crud.get_or_create_today_session(db, class_id=class_id)

    results = []

    # Duyệt qua từng mặt kèm tọa độ bbox tương ứng
    for idx, face in enumerate(cropped_faces):
        raw_bbox = bboxes[idx] if idx < len(bboxes) else [0, 0, 0, 0]
        bbox = [int(v) for v in raw_bbox]

        try:
            embedding = recognizer.get_embedding(face)
            identified = chroma_manager.identify(embedding)

            # --- TRƯỜNG HỢP 1: Người lạ / Distance > Threshold ---
            if not identified or not identified.get("student_code"):
                results.append({
                    "status": "unknown", 
                    "bbox": bbox,
                    "message": "Người lạ / Chưa đăng ký"
                })
                continue

            student_code = identified["student_code"]

            # --- TRƯỜNG HỢP 2: Sinh viên thuộc lớp khác (KHÔNG thuộc class_id này) ---
            if student_code not in valid_student_codes:
                results.append({
                    "status": "not_in_class",
                    "student_code": student_code,
                    "bbox": bbox,
                    "message": f"Sinh viên {student_code} không thuộc lớp này!"
                })
                continue

            student = crud.get_student_by_code(db, student_code)

            # --- TRƯỜNG HỢP 3: Chưa tạo thông tin trong MySQL ---
            if not student:
                results.append({
                    "status": "not_in_mysql", 
                    "student_code": student_code, 
                    "bbox": bbox,
                    "message": f"Mã {student_code} chưa tạo trong MySQL"
                })
                continue

            # --- TRƯỜNG HỢP 4: Ghi log điểm danh vào DB ---
            log = crud.create_attendance_log(
                db,
                session_id=session_obj.id,
                student_id=student.id,
                confidence_score=identified["similarity"],
            )

            # Đã điểm danh trước đó trong session này
            if log is None:
                results.append({
                    "status": "already_checked_in",
                    "student_code": student.student_code,
                    "name": student.full_name,
                    "bbox": bbox,
                    "message": "Đã điểm danh trước đó trong buổi học này"
                })
            # Điểm danh thành công
            else:
                checkin_time_str = log.checkin_time.strftime("%H:%M:%S") if hasattr(log.checkin_time, 'strftime') else str(log.checkin_time)
                results.append({
                    "status": "success",
                    "student_code": student.student_code,
                    "name": student.full_name,
                    "bbox": bbox,
                    "similarity": round(float(identified["similarity"]), 4),
                    "checkin_time": checkin_time_str,
                    "message": "Điểm danh thành công"
                })

        except Exception as e:
            continue

    return {
        "status": "success",
        "detected_count": len(cropped_faces),
        "results": results
    }

@router.get("/attendance/history")
def get_attendance_history(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    session_obj = crud.get_or_create_session(db, class_id=class_id, session_date=date.today())
    
    logs = (
        db.query(crud.models.AttendanceLog, crud.models.Student)
        .join(crud.models.Student, crud.models.AttendanceLog.student_id == crud.models.Student.id)
        .filter(crud.models.AttendanceLog.session_id == session_obj.id)
        .order_by(crud.models.AttendanceLog.checkin_time.desc())
        .all()
    )

    history = []
    for log, student in logs:
        time_str = log.checkin_time.strftime("%H:%M:%S %d/%m/%Y") if hasattr(log.checkin_time, 'strftime') else str(log.checkin_time)
        history.append({
            "student_code": student.student_code,
            "full_name": student.full_name,
            "checkin_time": time_str,
            "confidence": f"{round(float(log.confidence_score) * 100, 1)}%" if log.confidence_score else "N/A",
            "status": "Có mặt"
        })

    return history