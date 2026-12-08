import os
import logging

# ✅ 1. Cấu hình biến môi trường và log level
os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["ORT_LOGGING_LEVEL"] = "3"  # Ẩn log ONNXRuntime chỉ hiện lỗi nghiêm trọng
logging.getLogger("insightface").setLevel(logging.ERROR)
logging.getLogger("chromadb").setLevel(logging.ERROR)

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, Response

from backend.core.config import settings
from backend.core.database import Base, engine
from backend.api.api_router import api_router

# Import các AI Singleton Classes
from backend.ai.detector import FaceDetector
from backend.ai.recognizer import FaceRecognizer


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- STARTUP EVENT ---
    os.makedirs(settings.STUDENT_IMAGES_DIR, exist_ok=True)
    os.makedirs(settings.ATTENDANCE_IMAGES_DIR, exist_ok=True)
    
    print("--- Đang khởi tạo Database... ---")
    Base.metadata.create_all(bind=engine)
    
    print("--- Đang nạp các AI Model lên GPU... ---")
    FaceDetector()
    FaceRecognizer()
    
    print("--- Tất cả AI Models và Hệ thống đã sẵn sàng! ---")
    
    yield
    
    # --- SHUTDOWN EVENT ---
    print("--- Đang dừng ứng dụng... ---")


app = FastAPI(
    title=settings.PROJECT_NAME, 
    lifespan=lifespan
)

# ----- CORS -----
origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----- API Routes -----
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# ----- Static Files & Frontend -----
if os.path.exists("frontend"):
    app.mount("/css", StaticFiles(directory="frontend/css"), name="css")
    app.mount("/js", StaticFiles(directory="frontend/js"), name="js")
    
    if os.path.exists("frontend/images"):
        app.mount("/images", StaticFiles(directory="frontend/images"), name="images")

# Mount thư mục uploads để xem trực tiếp ảnh chụp điểm danh
if os.path.exists(settings.UPLOAD_DIR):
    app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")


@app.get("/health")
def health_check():
    return {"status": "ok", "project": settings.PROJECT_NAME}


# ✅ Route trang Đăng nhập
@app.get("/login")
def serve_login():
    login_path = "frontend/login.html"
    if os.path.exists(login_path):
        return FileResponse(login_path)
    return JSONResponse(content={"error": "Trang login.html không tồn tại trong thư mục frontend"}, status_code=404)

@app.get("/login")
def serve_login():
    login_path = "frontend/login.html"
    if os.path.exists(login_path):
        return FileResponse(login_path)
    return JSONResponse(content={"error": "Trang login.html không tồn tại trong thư mục frontend"}, status_code=404)

# ✅ Route trang chính (Trang Điểm danh/Dashboard)
@app.get("/")
@app.get("/index.html")
def read_root():
    index_path = "frontend/index.html"
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse(
        content={"message": f"Welcome to {settings.PROJECT_NAME} API. Visit /docs for Swagger UI."},
        status_code=200
    )

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    favicon_path = "frontend/favicon.ico"
    if os.path.exists(favicon_path):
        return FileResponse(favicon_path)
    return Response(status_code=204)