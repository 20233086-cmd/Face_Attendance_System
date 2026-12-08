from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from backend.core.database import get_db
from backend.db.models import Class

router = APIRouter(prefix="/classes", tags=["Classes"])


# --- Schemas ---
class ClassCreateSchema(BaseModel):
    class_code: str
    class_name: str

class ClassUpdateSchema(BaseModel):
    class_code: Optional[str] = None
    class_name: Optional[str] = None


# --- Endpoints ---

@router.get("")
def get_classes(db: Session = Depends(get_db)):
    """Lấy danh sách tất cả các lớp học"""
    try:
        classes = db.query(Class).all()
        return [
            {
                "id": c.id,
                "class_code": c.class_code,
                "class_name": c.class_name,
                "display_name": f"{c.class_name} ({c.class_code})"
            }
            for c in classes
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi cơ sở dữ liệu: {str(e)}")


@router.post("", status_code=status.HTTP_201_CREATED)
def create_class(payload: ClassCreateSchema, db: Session = Depends(get_db)):
    """Thêm lớp học mới"""
    try:
        # Kiểm tra trùng mã lớp
        existing_class = db.query(Class).filter(Class.class_code == payload.class_code).first()
        if existing_class:
            raise HTTPException(
                status_code=400, 
                detail=f"Mã lớp '{payload.class_code}' đã tồn tại trong hệ thống!"
            )

        new_class = Class(
            class_code=payload.class_code.strip(),
            class_name=payload.class_name.strip()
        )
        db.add(new_class)
        db.commit()
        db.refresh(new_class)

        return {
            "message": "Thêm lớp học thành công!",
            "data": {
                "id": new_class.id,
                "class_code": new_class.class_code,
                "class_name": new_class.class_name
            }
        }
    except HTTPException as http_ex:
        raise http_ex
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Không thể lưu lớp học: {str(e)}")


@router.put("/{class_id}")
def update_class(class_id: int, payload: ClassUpdateSchema, db: Session = Depends(get_db)):
    """Cập nhật thông tin lớp học"""
    try:
        db_class = db.query(Class).filter(Class.id == class_id).first()
        if not db_class:
            raise HTTPException(status_code=404, detail="Không tìm thấy lớp học!")

        if payload.class_code:
            db_class.class_code = payload.class_code.strip()
        if payload.class_name:
            db_class.class_name = payload.class_name.strip()

        db.commit()
        db.refresh(db_class)
        return {"message": "Cập nhật lớp học thành công!", "data": {"id": db_class.id}}
    except HTTPException as http_ex:
        raise http_ex
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Lỗi cập nhật: {str(e)}")


@router.delete("/{class_id}")
def delete_class(class_id: int, db: Session = Depends(get_db)):
    """Xóa lớp học"""
    try:
        db_class = db.query(Class).filter(Class.id == class_id).first()
        if not db_class:
            raise HTTPException(status_code=404, detail="Không tìm thấy lớp học!")

        db.delete(db_class)
        db.commit()
        return {"message": "Đã xóa lớp học thành công!"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Không thể xóa lớp (Có thể do đã chứa sinh viên/buổi học): {str(e)}")