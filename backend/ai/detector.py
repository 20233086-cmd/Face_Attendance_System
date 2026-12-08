from typing import List, Tuple
import numpy as np
import cv2
from insightface.app import FaceAnalysis
from insightface.utils import face_align


class FaceDetector:
    _instance = None  # Luu tru Singleton Instance

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(FaceDetector, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, model_name: str = "buffalo_l", conf_threshold: float = 0.5, use_gpu: bool = True):
        # Tránh khởi tạo lại nếu đã tạo trước đó
        if getattr(self, '_initialized', False):
            return
            
        self.model_name = model_name
        self.conf_threshold = conf_threshold
        self.use_gpu = use_gpu
        self.app = self._load_model()
        self._initialized = True

    def _load_model(self) -> FaceAnalysis:
        """
        Khởi tạo InsightFace App (RetinaFace/SCRFD Detector)
        """
        ctx_id = 0 if self.use_gpu else -1
        try:
            app = FaceAnalysis(name=self.model_name, allowed_modules=['detection'])
            app.prepare(ctx_id=ctx_id, det_size=(640, 640))
            print(f"[AI DETECTOR] Loaded InsightFace ({self.model_name}) on {'GPU' if self.use_gpu else 'CPU'}!")
            return app
        except Exception as e:
            print(f"[AI DETECTOR] Error loading GPU, fallback to CPU: {e}")
            app = FaceAnalysis(name=self.model_name, allowed_modules=['detection'])
            app.prepare(ctx_id=-1, det_size=(640, 640))
            return app

    def detect(self, image_np: np.ndarray) -> List[dict]:
        if image_np is None or self.app is None:
            return []

        faces = self.app.get(image_np)
        results = []

        for face in faces:
            score = float(face.det_score)
            if score < self.conf_threshold:
                continue

            results.append({
                "bbox": face.bbox.astype(int).tolist(),
                "landmarks": face.kps.tolist() if hasattr(face, 'kps') else [],
                "confidence": score,
                "_raw_face": face
            })

        return results

    def align_face(self, image_np: np.ndarray, landmarks: List[List[float]],
                   output_size: Tuple[int, int] = (112, 112)) -> np.ndarray:
        kps = np.array(landmarks, dtype=np.float32)
        aligned_img = face_align.norm_crop(image_np, landmark=kps, image_size=output_size[0])
        return aligned_img

    def detect_and_crop(self, image_np: np.ndarray) -> Tuple[List[np.ndarray], List[List[int]]]:
        detections = self.detect(image_np)

        cropped_faces = []
        bboxes = []
        for det in detections:
            if det["confidence"] < self.conf_threshold:
                continue

            if len(det["landmarks"]) == 5:
                aligned = self.align_face(image_np, det["landmarks"])
            else:
                x1, y1, x2, y2 = det["bbox"]
                h, w, _ = image_np.shape
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                crop = image_np[y1:y2, x1:x2]
                aligned = cv2.resize(crop, (112, 112)) if crop.size > 0 else np.zeros((112, 112, 3), dtype=np.uint8)

            cropped_faces.append(aligned)
            bboxes.append(det["bbox"])

        return cropped_faces, bboxes