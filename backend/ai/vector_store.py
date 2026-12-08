"""
[Thành viên 2] Vector Store - Kết nối & Truy vấn ChromaDB
------------------------------------------------------------
Lưu trữ và so sánh vector đặc trưng khuôn mặt (Embedding) dùng Cosine Distance.
"""

from typing import List, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.core.config import settings


class ChromaManager:
    _instance = None

    def __new__(cls):
        # Singleton: Tránh khởi tạo nhiều kết nối PersistentClient
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_client()
        return cls._instance

    def _init_client(self):
        # ✅ Tắt hoàn toàn Telemetry ngay trong Client config
        self.client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIR,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},  # So sánh bằng Cosine Similarity
        )

    def add_student_face(
        self, 
        student_code: str, 
        embedding_vector: List[float], 
        student_name: Optional[str] = None
    ):
        """Thêm/Ghi đè vector khuôn mặt của sinh viên (Upsert)."""
        self.collection.upsert(
            embeddings=[embedding_vector],
            ids=[student_code],
            metadatas=[{"student_name": student_name or ""}],
        )

    def search_face(self, embedding_vector: List[float], top_k: int = 1) -> dict:
        """Truy vấn vector gần nhất trong ChromaDB."""
        if self.collection.count() == 0:
            return {"ids": [[]], "distances": [[]], "metadatas": [[]]}

        return self.collection.query(
            query_embeddings=[embedding_vector],
            n_results=min(top_k, self.collection.count()),
        )

    def identify(self, embedding_vector: List[float]) -> Optional[dict]:
        """Nhận diện sinh viên dựa trên Threshold Cosine Distance."""
        total_items = self.collection.count()
        
        print(f"[DEBUG CHROMADB] Độ dài vector đầu vào: {len(embedding_vector)} chiều")
        print(f"\n[DEBUG CHROMADB] Tổng số vector trong DB: {total_items}")

        if total_items == 0:
            print("[DEBUG CHROMADB] CẢNH BÁO: Database hiện đang trống!")
            return None

        results = self.search_face(embedding_vector, top_k=1)
        ids = results.get("ids", [[]])[0]
        distances = results.get("distances", [[]])[0]

        if not ids:
            return None

        student_code = ids[0]
        distance = distances[0]
        similarity = 1.0 - distance

        print(
            f"[DEBUG CHROMADB] Khớp: {student_code} | "
            f"Distance: {distance:.4f} | Threshold: {settings.RECOGNITION_THRESHOLD}"
        )

        if distance > settings.RECOGNITION_THRESHOLD:
            print(f"[DEBUG CHROMADB] Bị loại do Distance ({distance:.4f}) > Threshold ({settings.RECOGNITION_THRESHOLD})")
            return None

        return {
            "student_code": student_code, 
            "distance": distance, 
            "similarity": similarity
        }

    def delete_student_face(self, student_code: str):
        """Xóa vector sinh viên khỏi ChromaDB."""
        self.collection.delete(ids=[student_code])


# Singleton Instance dùng chung cho toàn bộ App
chroma_manager = ChromaManager()