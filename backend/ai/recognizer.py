from typing import List
import numpy as np
from insightface.app import FaceAnalysis


class FaceRecognizer:
    _instance = None  # Singleton Instance

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(FaceRecognizer, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, model_name: str = "buffalo_l", use_gpu: bool = True):
        if getattr(self, '_initialized', False):
            return

        self.model_name = model_name
        self.use_gpu = use_gpu
        self.app = self._load_model()
        self._initialized = True

    def _load_model(self) -> FaceAnalysis:
        ctx_id = 0 if self.use_gpu else -1
        # BẮT BUỘC phải có cả 'detection' để tránh AssertionError của InsightFace
        modules = ['detection', 'recognition']
        try:
            app = FaceAnalysis(name=self.model_name, allowed_modules=modules)
            app.prepare(ctx_id=ctx_id, det_size=(640, 640))
            print(f"[AI RECOGNIZER] Loaded ArcFace model ({self.model_name}) on {'GPU' if self.use_gpu else 'CPU'}!")
            return app
        except Exception as e:
            print(f"[AI RECOGNIZER] Error loading GPU, fallback to CPU: {e}")
            app = FaceAnalysis(name=self.model_name, allowed_modules=modules)
            app.prepare(ctx_id=-1, det_size=(640, 640))
            return app

    def get_embedding(self, aligned_face: np.ndarray) -> List[float]:
        """
        Nhận ảnh crop (112x112) và trích xuất trực tiếp vector embedding 512 chiều.
        """
        if aligned_face is None or self.app is None:
            return []

        # Lấy trực tiếp model ArcFace, bỏ qua bước detect lặp lại
        rec_model = self.app.models.get('recognition')
        if rec_model is not None:
            embedding = rec_model.get_feat(aligned_face)
            norm = np.linalg.norm(embedding)
            if norm > 0:
                embedding = embedding / norm
            return embedding.flatten().tolist()

        return []

    def get_embeddings_batch(self, aligned_faces: List[np.ndarray]) -> List[List[float]]:
        return [self.get_embedding(face) for face in aligned_faces]