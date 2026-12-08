# Face Attendance System (Đã ngừng phát triển)

Hệ thống điểm danh sinh viên bằng nhận diện khuôn mặt.

**Tech stack:** FastAPI · ChromaDB · MySQL · HTML/CSS/JS · RetinaFace/YOLO + ArcFace

---

## 1. Cấu trúc thư mục

```
face-attendance-system/
├── backend/                  # Mã nguồn Backend FastAPI & AI
│   ├── api/endpoints/       # students.py, attendance.py, webcams.py   [TV3]
│   ├── ai/                  # detector.py [TV1], recognizer.py + vector_store.py [TV2]
│   ├── core/                # config.py, database.py                  [Leader]
│   ├── db/                  # models.py, crud.py                      [TV3]
│   └── main.py               # entrypoint FastAPI                     [Leader]
├── chroma_db_data/          # dữ liệu ChromaDB (tự sinh, KHÔNG commit lên Git)
├── frontend/                 # Frontend (HTML/CSS/JS)                  [TV4]
│   ├── css/style.css
│   ├── js/camera.js
│   ├── js/app.js
│   └── index.html
├── schema.sql                # SQL thuần, backup cho ai không dùng ORM
├── requirements.txt
├── .env.example
└── README.md
```

> **Lưu ý:** thư mục AI (`ai/`) nằm bên trong `backend/` chứ không tách
> riêng cấp cao nhất, vì detector/recognizer/vector_store được import và
> gọi trực tiếp từ các API endpoint (`backend/api/endpoints/attendance.py`) —
> đặt chung dưới `backend/` giúp import path ngắn gọn (`from backend.ai...`)
> và tránh phải cấu hình thêm package path riêng.

## 2. Yêu cầu hệ thống

| Thành phần | Version khuyến nghị | Ghi chú |
|---|---|---|
| Python | 3.10 hoặc 3.11 | **Không dùng 3.12+** — `insightface`/`onnxruntime` hay chưa có wheel sẵn, phải build từ source rất phiền |
| MySQL | 8.0+ | MySQL 5.7 vẫn chạy được nhưng nên tránh |
| pip | ≥ 23.x | `pip install --upgrade pip` trước khi cài requirements |
| RAM | ≥ 8GB | insightface load model ArcFace + detector cùng lúc khá tốn RAM |
| (Windows) | Visual C++ Build Tools | xem mục 3.3 bên dưới, hay là nguyên nhân lỗi cài đặt số 1 |

## 3. Cài đặt môi trường Python

```bash
# 1. Tạo virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 2. Nâng cấp pip trước (tránh lỗi resolve dependency)
pip install --upgrade pip

# 3. Cài dependencies
pip install -r requirements.txt

# 4. Tạo file .env từ mẫu
cp .env.example .env
# -> sửa MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB theo máy của bạn
```

### 3.1. Cài `insightface` trên Windows — các lỗi thường gặp

`insightface` build một số phần bằng Cython/C++, nên trên Windows máy chưa
từng cài compiler sẽ báo lỗi kiểu `error: Microsoft Visual C++ 14.0 or
greater is required`. Cách xử lý theo thứ tự ưu tiên:

1. **Cài Visual C++ Build Tools** (giải pháp gốc, nên làm trước):
   Tải tại https://visualstudio.microsoft.com/visual-cpp-build-tools/,
   khi cài chọn workload **"Desktop development with C++"**. Sau khi cài
   xong, mở lại terminal mới rồi `pip install -r requirements.txt` lại.

2. **Nếu vẫn lỗi, cài `insightface` qua wheel dựng sẵn** (không cần compiler):
   ```bash
   pip install insightface --prefer-binary
   ```
   Nếu vẫn không có wheel cho version Python đang dùng, hạ xuống Python 3.10.

3. **Lỗi `onnxruntime` không tìm thấy DLL / import error trên Windows**:
   Cài lại bản CPU thuần, gỡ hết bản GPU nếu có:
   ```bash
   pip uninstall onnxruntime onnxruntime-gpu -y
   pip install onnxruntime==1.20.1
   ```

4. **Lỗi `ModuleNotFoundError: No module named 'cv2'`**:
   Đảm bảo cài `opencv-python` (không phải `opencv-python-headless`
   nếu cần hiển thị ảnh cục bộ để debug), đúng file `requirements.txt` đã có sẵn.

5. **Máy có GPU NVIDIA + muốn tăng tốc**: đổi dòng trong `requirements.txt`:
   ```
   # onnxruntime==1.20.1          <- comment dòng này lại
   onnxruntime-gpu==1.20.1        <- bỏ comment dòng này
   ```
   cần cài sẵn CUDA Toolkit + cuDNN tương thích với `onnxruntime-gpu` 1.20.1
   (xem bảng compatibility tại trang GitHub của onnxruntime). Nếu không chắc,
   cứ dùng bản CPU — với vài chục sinh viên/lớp, tốc độ CPU vẫn đủ dùng.

### 3.2. Cài trên macOS / Linux

Thường không gặp vấn đề gì, chỉ cần:
```bash
pip install -r requirements.txt
```
Nếu dùng **macOS chip M1/M2/M3 (Apple Silicon)**, đảm bảo dùng Python bản
arm64 (không phải Rosetta), nếu không `onnxruntime` có thể cài nhầm bản x86
chạy rất chậm hoặc lỗi.

### 3.3. Model sẽ tự tải lần đầu chạy

`insightface` tự động tải model ArcFace/RetinaFace (khoảng ~300-500MB) từ
internet vào `~/.insightface/models/` trong lần chạy đầu tiên gọi
`FaceAnalysis().prepare()`. Nếu máy không có mạng ổn định lúc demo,
**hãy chạy thử 1 lần ở nhà trước** để model tải sẵn vào cache.

## 4. Cài đặt & tạo database MySQL

### 4.1. Cài MySQL Server (nếu máy chưa có)

**Windows:** tải MySQL Installer tại https://dev.mysql.com/downloads/installer/,
chọn "Server only" hoặc "Developer Default", nhớ đặt password cho user `root`
lúc cài — đây là password sẽ điền vào `.env`.

**macOS:**
```bash
brew install mysql
brew services start mysql
mysql_secure_installation   # đặt password cho root
```

**Ubuntu/Debian (Linux):**
```bash
sudo apt update
sudo apt install mysql-server
sudo mysql_secure_installation
```

### 4.2. Tạo user & database

Đăng nhập MySQL với quyền root:
```bash
mysql -u root -p
```

Sau đó chạy (khuyến nghị dùng user riêng thay vì `root` cho ứng dụng):
```sql
CREATE DATABASE face_attendance CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'face_app'@'localhost' IDENTIFIED BY 'your_strong_password';
GRANT ALL PRIVILEGES ON face_attendance.* TO 'face_app'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

Rồi cập nhật `.env`:
```
MYSQL_URL=mysql+pymysql://face_app:your_strong_password@localhost:3306/face_attendance
```

### 4.3. Tạo bảng — chọn 1 trong 2 cách

**Cách A - để SQLAlchemy tự tạo bảng (mặc định, đơn giản nhất):**
Không cần làm gì thêm, `backend/main.py` đã gọi `Base.metadata.create_all()`
khi khởi động server — chỉ cần database `face_attendance` đã tồn tại (rỗng).

**Cách B - chạy schema.sql thủ công (nếu muốn kiểm soát chi tiết):**

```bash
mysql -u root -p < schema.sql
```

### 4.4. Lỗi MySQL thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `Access denied for user 'root'@'localhost'` | Sai password trong `.env` | Kiểm tra lại `MYSQL_URL`, thử đăng nhập `mysql -u root -p` trực tiếp trước |
| `Can't connect to MySQL server on 'localhost'` | MySQL service chưa chạy | Windows: mở Services → start "MySQL80". macOS: `brew services start mysql`. Linux: `sudo systemctl start mysql` |
| `cryptography package is required for sha256_password` | Thiếu package `cryptography` | Đã có sẵn trong `requirements.txt`, chạy lại `pip install -r requirements.txt` |
| `1049 Unknown database 'face_attendance'` | Chưa tạo DB trước khi chạy app | Chạy lại bước 4.2 để `CREATE DATABASE` trước |

## 5. Chạy server

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs (Swagger UI tự động): http://localhost:8000/docs
- Health check: http://localhost:8000/health

## 6. Chạy Frontend

Frontend nằm ở `frontend/`, được FastAPI serve tại `/frontend/index.html`, hoặc
mở trực tiếp bằng Live Server (VSCode) tại `http://127.0.0.1:5500` (nhớ thêm
origin đó vào `CORS_ORIGINS` trong `.env`).

## 7. Quy trình làm việc nhóm (Git)

```bash
git clone <repo-url>
git checkout -b feature/ten-thanh-vien-module    # vd: feature/tv1-detector
# code trong nhánh riêng, KHÔNG code trực tiếp trên main
git add . && git commit -m "feat: implement RetinaFace detection"
git push origin feature/tv1-detector
# tạo Pull Request -> Leader review -> merge vào main
```

**Quy ước nhánh:**
| Thành viên | Nhánh làm việc | File chính phụ trách |
|---|---|---|
| TV1 | `feature/tv1-detector` | `backend/ai/detector.py` |
| TV2 | `feature/tv2-recognizer` | `backend/ai/recognizer.py`, `backend/ai/vector_store.py` |
| TV3 | `feature/tv3-backend` | `backend/api/endpoints/*`, `backend/db/*` |
| TV4 | `feature/tv4-frontend` | `frontend/*` |

## 8. Checklist tích hợp (Leader)

- [ ] TV1 hoàn thành `detect_and_crop()` trả về ảnh 112x112 đã align
- [ ] TV2 hoàn thành `get_embedding()` trả về vector 512 chiều, đã normalize
- [ ] TV2 test `ChromaManager.add_student_face()` / `identify()` chạy đúng
- [ ] TV3 test đầy đủ CRUD sinh viên/lớp qua Swagger UI (`/docs`)
- [ ] Nối API `/students/{code}/register-face` với AI pipeline (enrollment)
- [ ] Nối API `/attendance/check-in` end-to-end (đã có sẵn khung trong `attendance.py`)
- [ ] TV4 test webcam + gọi API thật (không còn mock data)
- [ ] Kiểm tra đồng bộ xóa dữ liệu giữa MySQL và ChromaDB
- [ ] Kiểm tra chống điểm danh trùng trong 1 buổi học

## 9. Ghi chú kỹ thuật quan trọng

- **`student_code` (MSSV)** được dùng làm khóa chính (`id`) trong ChromaDB
  để tra cứu chéo giữa MySQL và ChromaDB — không đổi định danh này giữa chừng.
- **`RECOGNITION_THRESHOLD`** trong `.env` là ngưỡng cosine **distance**
  tối đa cho phép (càng nhỏ càng giống). Mặc định `0.6`, cần tinh chỉnh
  thực nghiệm theo model ArcFace thực tế dùng.
- **Không commit** `chroma_db_data/`, `venv/`, `.env` lên Git — đã liệt kê
  trong `.gitignore`.

## 10. Troubleshooting nhanh (checklist khi báo lỗi cho Leader)

Trước khi nhắn "em lỗi rồi" vào group, tự kiểm tra theo thứ tự sau:

1. **Đang ở đúng virtual environment chưa?** — prompt terminal phải có
   `(venv)` ở đầu dòng. Nếu chưa, chạy `source venv/bin/activate`
   (Windows: `venv\Scripts\activate`).
2. **`pip list` có đủ package trong `requirements.txt` không?** Nếu thiếu,
   cài lại: `pip install -r requirements.txt`.
3. **MySQL server có đang chạy không?** — thử `mysql -u root -p` xem có
   đăng nhập được không, trước khi nghi ngờ code.
4. **File `.env` đã tạo và điền đúng thông tin chưa?** — `.env.example`
   chỉ là mẫu, không được dùng trực tiếp.
5. **Copy nguyên văn traceback lỗi** (không chụp ảnh, không tóm tắt lại)
   khi báo lỗi cho Leader — 90% lỗi đoán được ngay từ dòng cuối traceback.
6. **Đang chạy đúng thư mục gốc project chưa?** — lệnh `uvicorn backend.main:app`
   phải chạy từ thư mục `face-attendance-system/`, không phải từ trong `backend/`.
