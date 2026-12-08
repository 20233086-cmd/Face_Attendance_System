from pydantic_settings import BaseSettings, SettingsConfigDict
import os

class Settings(BaseSettings):
    """
    Đọc cấu hình từ file .env (xem .env.example).
    Không hardcode mật khẩu / secret trực tiếp trong code.
    """

    PROJECT_NAME: str = "Face Attendance System"
    API_V1_PREFIX: str = "/api/v1"

    # ----- MySQL -----
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = ""
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_DB: str = "face_attendance"

    # ----- Uploads -----
    UPLOAD_DIR: str = "uploads"
    STUDENT_IMAGES_DIR: str = os.path.join(UPLOAD_DIR, "students")
    ATTENDANCE_IMAGES_DIR: str = os.path.join(UPLOAD_DIR, "attendance")

    @property
    def MYSQL_URL(self) -> str:
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DB}"
        )

    # ----- ChromaDB -----
    CHROMA_PERSIST_DIR: str = "./chroma_db_data"
    CHROMA_COLLECTION_NAME: str = "student_faces"

    # ----- AI -----
    RECOGNITION_THRESHOLD: float = 0.6  # cosine distance, càng thấp càng giống
    DETECTION_MODEL: str = "retinaface"  # "retinaface" | "yolov8"
    EMBEDDING_DIM: int = 512  # ArcFace output size

    # ----- CORS -----
    CORS_ORIGINS: str = "http://localhost:5500,http://127.0.0.1:5500"

    # ✅ Cho phép tự động bỏ qua các biến thừa trong .env mà không quăng lỗi
    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()