"""[Thành viên 3 & Leader] API quản lý Sinh viên (CRUD) & Tích hợp AI Enrollment"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import numpy as np
import cv2
import os
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.security import require_teacher, get_current_user
from backend.db import crud
from backend.ai.detector import FaceDetector
from backend.ai.recognizer import FaceRecognizer
from backend.ai.vector_store import chroma_manager

router = APIRouter(prefix="/students", tags=["Students"])


# 1. API LẤY DANH SÁCH SINH VIÊN (Bổ sung để sửa lỗi 405/307)
@router.get("", status_code=200)
@router.get("/", status_code=200, include_in_schema=False)
def get_all_students(
    class_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """Lấy danh sách tất cả sinh viên (Có hỗ trợ lọc theo class_id)."""
    students = crud.get_students(db, class_id=class_id) if hasattr(crud, 'get_students') else crud.get_all_students(db)
    return students


# 2. API THÊM SINH VIÊN HOÀN CHỈNH (Tích hợp vừa tạo SV vừa Enroll Face)
# Sửa lại hàm create_student_with_face trong file API
@router.post("")
@router.post("/", include_in_schema=False)
async def create_student_with_face(
    student_code: str = Form(...),
    full_name: str = Form(...),
    class_id: Optional[int] = Form(None),
    email: Optional[str] = Form(None),
    phone: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    user: dict = Depends(require_teacher),
):
    existing = crud.get_student_by_code(db, student_code)
    if existing:
        raise HTTPException(status_code=400, detail="Mã sinh viên đã tồn tại")

    photo_path = None
    
    # 1. Lưu file ảnh thực tế vào thư mục uploads
    if file:
        contents = await file.read()
        
        # Đảm bảo thư mục tồn tại
        os.makedirs(settings.STUDENT_IMAGES_DIR, exist_ok=True)
        
        # Lưu file ảnh theo tên Mã Sinh Viên
        file_name = f"{student_code}.jpg"
        save_path = os.path.join(settings.STUDENT_IMAGES_DIR, file_name)
        
        with open(save_path, "wb") as f:
            f.write(contents)
            
        # Đường dẫn tĩnh để trả về client
        photo_path = f"uploads/students/{file_name}"

        # 2. Xử lý AI Vector Embedding
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is not None:
            detector = FaceDetector()
            recognizer = FaceRecognizer()

            cropped_faces, _ = detector.detect_and_crop(img)
            if cropped_faces:
                main_face = cropped_faces[0]
                embedding = recognizer.get_embedding(main_face)
                if embedding:
                    chroma_manager.add_student_face(
                        student_code=student_code,
                        embedding_vector=embedding,
                        student_name=full_name
                    )

    # 3. Tạo sinh viên trong Database kèm photo_path (hoặc image_path)
    # Tạo sinh viên trong MySQL (bỏ image_path=photo_path)
    student = crud.create_student(
        db, 
        student_code=student_code, 
        full_name=full_name, 
        email=email, 
        phone=phone, 
        class_id=class_id
    ) if hasattr(crud, 'create_student') else None

    if photo_path:
        crud.mark_face_registered(db, student_code)

    return {"status": "success", "message": "Đã thêm sinh viên thành công", "student_code": student_code}

# 3. API LẤY CHI TIẾT 1 SINH VIÊN
@router.get("/{student_code}")
def get_student(student_code: str, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    student = crud.get_student_by_code(db, student_code)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên")
    return {
        "student_code": student.student_code,
        "full_name": student.full_name,
        "email": student.email,
        "is_face_registered": bool(student.is_face_registered),
    }


# 4. API ĐĂNG KÝ/CẬP NHẬT ẢNH KHUÔN MẶT BỔ SUNG
@router.post("/{student_code}/register-face")
async def register_face(
    student_code: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: dict = Depends(require_teacher),
):
    student = crud.get_student_by_code(db, student_code)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên")

    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="File ảnh không hợp lệ")

    detector = FaceDetector()
    recognizer = FaceRecognizer()

    cropped_faces, bboxes = detector.detect_and_crop(img)
    if not cropped_faces:
        raise HTTPException(status_code=400, detail="Không tìm thấy khuôn mặt trong ảnh")

    main_face = cropped_faces[0]
    embedding = recognizer.get_embedding(main_face)
    if not embedding:
        raise HTTPException(status_code=500, detail="Lỗi trích xuất vector khuôn mặt")

    chroma_manager.add_student_face(
        student_code=student.student_code,
        embedding_vector=embedding,
        student_name=student.full_name
    )

    crud.mark_face_registered(db, student_code)

    return {
        "status": "success",
        "message": f"Đã đăng ký khuôn mặt thành công cho {student_code}",
        "vector_dim": len(embedding)
    }


# 5. API XÓA SINH VIÊN (Hỗ trợ xóa theo ID hoặc Student Code)
@router.delete("/{student_identifier}")
def delete_student(student_identifier: str, db: Session = Depends(get_db), user: dict = Depends(require_teacher)):
    student = crud.delete_student(db, student_identifier)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên")

    try:
        chroma_manager.delete_student_face(student_identifier)
    except Exception as e:
        print(f"[WARNING] Xóa vector ChromaDB thất bại: {e}")

    return {"status": "success", "message": f"Đã xóa sinh viên {student_identifier}"}