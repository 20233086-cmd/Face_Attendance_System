"""[Thành viên 3 + TV4] API phụ trợ cho webcam / test nhanh model detection"""

from fastapi import APIRouter, UploadFile, File, HTTPException
import numpy as np
import cv2

from backend.ai.detector import FaceDetector

router = APIRouter(prefix="/webcam", tags=["Webcam"])

detector = FaceDetector()


@router.post("/detect-only")
async def detect_only(file: UploadFile = File(...)):
    """
    Endpoint debug: chỉ chạy detection, trả về bbox để TV4 vẽ khung
    lên preview webcam (không chạy recognition, không ghi DB).
    Hữu ích khi test model detection độc lập trước khi ghép luồng đầy đủ.
    """
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="Ảnh không hợp lệ")

    _, bboxes = detector.detect_and_crop(img)
    return {"face_count": len(bboxes), "bboxes": bboxes}
