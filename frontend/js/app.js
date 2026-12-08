// [Thành viên 4] Hệ thống Điểm danh Realtime & Quản lý Lịch sử

(function checkAuth() {
    const token = localStorage.getItem("access_token");
    const isLoginPage = window.location.pathname.includes("login");

    if (!token && !isLoginPage) {
        window.location.replace("/login");
    }
})();

const API_BASE = "http://127.0.0.1:8000/api/v1"; 

// Elements UI
const startBtn = document.getElementById("startBtn");
const checkinBtn = document.getElementById("checkinBtn"); 
const statusText = document.getElementById("statusText");
const attendanceList = document.getElementById("attendanceList");
const classSelect = document.getElementById("classSelect");

// Elements Video & Canvas
const videoElement = document.getElementById("webcam");
const canvas = document.getElementById("overlayCanvas");
const ctx = canvas ? canvas.getContext("2d") : null;

let isCameraRunning = false;
let isAutoScanning = false;
let autoScanInterval = null;
let attendanceTimer = null; // Quản lý bộ đếm ngược 15 phút
let clearCanvasTimeout = null;
let mediaStream = null;

function getAuthHeader() {
    const token = localStorage.getItem("access_token");
    return token ? { "Authorization": `Bearer ${token}` } : {};
}
// if (timerElement) {
    //     // Hiển thị trạng thái mở vô thời hạn thay vì đếm ngược
    //     timerElement.innerHTML = "🟢 <b>Hệ thống đang mở điểm danh (Không giới hạn thời gian)</b>";
    //     timerElement.style.color = "#27ae60";
    // }
// ---------------------------------------------------------
// ⏱️ BỘ ĐẾM THỜI GIAN ĐIỂM DANH (MẶC ĐỊNH 15 PHÚT = 900 GIÂY)
// ---------------------------------------------------------

function startAttendanceTimer(durationInSeconds = 900) {
    let timeLeft = durationInSeconds;
    const timerElement = document.getElementById("timerDisplay");

    if (attendanceTimer) clearInterval(attendanceTimer);
    

    attendanceTimer = setInterval(() => {
        let minutes = Math.floor(timeLeft / 60);
        let seconds = timeLeft % 60;
        
        let formattedMinutes = minutes < 10 ? "0" + minutes : minutes;
        let formattedSeconds = seconds < 10 ? "0" + seconds : seconds;
        
        if (timerElement) {
            timerElement.innerHTML = `⏱️ Thời gian còn lại: <b>${formattedMinutes}:${formattedSeconds}</b>`;
            timerElement.style.color = timeLeft <= 60 ? "red" : "#333";
        }

        if (timeLeft <= 0) {
            clearInterval(attendanceTimer);
            attendanceTimer = null;
            if (timerElement) {
                timerElement.innerHTML = "⛔ <b>Đã hết giờ điểm danh (15 phút)!</b>";
            }
            
            stopAutoScan();
            stopCamera();
            isCameraRunning = false;
            
            if (startBtn) {
                startBtn.textContent = "Bật Camera";
                startBtn.style.background = "#3498db";
            }
            if (checkinBtn) {
                checkinBtn.disabled = true;
            }

            alert("⏰ Đã hết thời gian điểm danh 15 phút. Hệ thống đã tự động khóa!");
        }

        timeLeft--;
    }, 1000);
}

function stopAttendanceTimer() {
    if (attendanceTimer) {
        clearInterval(attendanceTimer);
        attendanceTimer = null;
    }
    const timerElement = document.getElementById("timerDisplay");
    if (timerElement) {
        timerElement.innerHTML = "";
    }
}

// ---------------------------------------------------------
// 🎥 DỊCH VỤ DÙNG CHUNG CỦA CAMERA (Webcam Stream & Capture)
// ---------------------------------------------------------

async function startCamera() {
    if (!videoElement) return false;
    try {
        mediaStream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" }
        });
        videoElement.srcObject = mediaStream;
        await videoElement.play();
        return true;
    } catch (err) {
        console.error("Lỗi mở camera:", err);
        setStatus("❌ Không thể truy cập Camera. Kiểm tra quyền trình duyệt!", "error");
        return false;
    }
}

function stopCamera() {
    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
        mediaStream = null;
    }
    if (videoElement) {
        videoElement.srcObject = null;
    }
}

function captureFrame() {
    return new Promise((resolve) => {
        if (!videoElement || !videoElement.videoWidth) {
            resolve(null);
            return;
        }

        const tempCanvas = document.createElement("canvas");
        tempCanvas.width = videoElement.videoWidth;
        tempCanvas.height = videoElement.videoHeight;
        
        const tempCtx = tempCanvas.getContext("2d");
        tempCtx.drawImage(videoElement, 0, 0, tempCanvas.width, tempCanvas.height);

        tempCanvas.toBlob((blob) => {
            resolve(blob);
        }, "image/jpeg", 0.85);
    });
}

// ---------------------------------------------------------
// 🖌️ LOGIC VẼ KHUNG MẶT (BOUNDING BOX REALTIME)
// ---------------------------------------------------------

function clearCanvas() {
    if (!ctx || !canvas) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
}

function drawBoundingBoxes(results) {
    if (!ctx || !canvas || !videoElement) return;

    const displayWidth = videoElement.clientWidth;
    const displayHeight = videoElement.clientHeight;

    canvas.width = displayWidth;
    canvas.height = displayHeight;

    if (clearCanvasTimeout) clearTimeout(clearCanvasTimeout);
    clearCanvas();

    if (!results || results.length === 0) return;

    const videoWidth = videoElement.videoWidth || 640;
    const videoHeight = videoElement.videoHeight || 480;

    const videoAspect = videoWidth / videoHeight;
    const displayAspect = displayWidth / displayHeight;

    let renderWidth, renderHeight, offsetX, offsetY;

    if (displayAspect > videoAspect) {
        renderWidth = displayWidth;
        renderHeight = displayWidth / videoAspect;
        offsetX = 0;
        offsetY = (displayHeight - renderHeight) / 2;
    } else {
        renderWidth = displayHeight * videoAspect;
        renderHeight = displayHeight;
        offsetX = (displayWidth - renderWidth) / 2;
        offsetY = 0;
    }

    const scaleX = renderWidth / videoWidth;
    const scaleY = renderHeight / videoHeight;

    results.forEach(res => {
        if (!res.bbox || res.bbox.length < 4) return;

        let [p1, p2, p3, p4] = res.bbox;
        let x, y, w, h;

        if (p3 > p1 && p4 > p2 && p3 > (p3 - p1)) {
            x = p1; y = p2; w = p3 - p1; h = p4 - p2;
        } else {
            x = p1; y = p2; w = p3; h = p4;
        }

        const rectX = x * scaleX + offsetX;
        const rectY = y * scaleY + offsetY;
        const rectW = w * scaleX;
        const rectH = h * scaleY;

        let color = "#3498db"; 
        let label = "🔍 Đang quét...";

        // 🟢 Điểm danh thành công
        if (res.status === "success") {
            color = "#2ecc71";
            label = `✅ ${res.name || res.student_code}`;
        } 
        // 🟡 Đã điểm danh trước đó trong buổi
        else if (res.status === "already_checked_in") {
            color = "#f1c40f";
            label = `⚠️ ${res.name || res.student_code}`;
        } 
        // 🟠 Sinh viên thuộc lớp khác
        else if (res.status === "not_in_class") {
            color = "#e67e22";
            label = `⛔ SV ${res.student_code} (Khác lớp)`;
        }
        // 🔴 Người lạ / Chưa đăng ký / Không có dữ liệu
        else {
            color = "#e74c3c";
            label = "❌ Người lạ / Chưa ĐK";
        }

        ctx.strokeStyle = color;
        ctx.lineWidth = 3;
        
        ctx.beginPath();
        if (ctx.roundRect) {
            ctx.roundRect(rectX, rectY, rectW, rectH, 6);
        } else {
            ctx.rect(rectX, rectY, rectW, rectH);
        }
        ctx.stroke();

        ctx.font = "bold 13px Arial";
        const textWidth = ctx.measureText(label).width;
        const badgeWidth = textWidth + 12;
        const badgeHeight = 22;
        const labelY = rectY - badgeHeight > 0 ? rectY - badgeHeight : rectY;

        ctx.fillStyle = color;
        ctx.fillRect(rectX, labelY, badgeWidth, badgeHeight);

        ctx.fillStyle = "#ffffff";
        ctx.fillText(label, rectX + 6, labelY + 16);
    });

    clearCanvasTimeout = setTimeout(() => {
        clearCanvas();
    }, 1200);
}

// ---------------------------------------------------------
// 🛠️ ĐIỀU KHIỂN ĐIỂM DANH TỰ ĐỘNG
// ---------------------------------------------------------

if (startBtn) {
    startBtn.addEventListener("click", async () => {
        if (!isCameraRunning) {
            const ok = await startCamera();
            if (ok) {
                isCameraRunning = true;
                if (checkinBtn) {
                    checkinBtn.disabled = false;
                    checkinBtn.textContent = "Bắt đầu Quét Tự Động";
                }
                startBtn.textContent = "Tắt Camera";
                startBtn.style.background = "#e74c3c";
                setStatus("Camera đã bật. Hãy chọn lớp và bấm Bắt đầu Quét Tự Động!", "ok");
            }
        } else {
            stopCamera();
            stopAutoScan();
            clearCanvas();
            isCameraRunning = false;
            if (checkinBtn) {
                checkinBtn.disabled = true;
                checkinBtn.textContent = "Bắt đầu Quét Tự Động";
            }
            startBtn.textContent = "Bật Camera";
            startBtn.style.background = "#3498db";
            setStatus("Camera đã tắt.", "");
        }
    });
}

if (checkinBtn) {
    checkinBtn.addEventListener("click", () => {
        if (!isCameraRunning) {
            setStatus("Vui lòng bật camera trước!", "error");
            return;
        }
        if (!classSelect || !classSelect.value) {
            setStatus("Vui lòng chọn lớp học trước khi quét!", "error");
            return;
        }

        if (!isAutoScanning) {
            startAutoScan();
        } else {
            stopAutoScan();
        }
    });
}

function startAutoScan() {
    isAutoScanning = true;
    if (checkinBtn) {
        checkinBtn.textContent = "Dừng Quét Tự Động";
        checkinBtn.style.background = "#f39c12";
    }
    if (classSelect) classSelect.disabled = true; 
    setStatus("🔍 Đang tự động quét & điểm danh realtime...", "ok");

    startAttendanceTimer(900);

    autoScanInterval = setInterval(async () => {
        if (!isCameraRunning || !isAutoScanning) return;

        try {
            const blob = await captureFrame();
            if (!blob) return;

            const formData = new FormData();
            formData.append("file", blob, "auto_frame.jpg");
            formData.append("class_id", classSelect.value);

            const response = await fetch(`${API_BASE}/attendance/auto-check-in-batch`, {
                method: "POST",
                headers: getAuthHeader(),
                body: formData,
            });

            if (response.status === 401 || response.status === 403) {
                stopAutoScan();
                setStatus("❌ Phiên đăng nhập hết hạn!", "error");
                localStorage.removeItem("access_token");
                setTimeout(() => window.location.replace("/login"), 1500);
                return;
            }

            if (response.status === 400) {
                const errData = await response.json();
                stopAutoScan();
                setStatus(`⛔ ${errData.detail || "Đã hết thời gian điểm danh!"}`, "error");
                alert(errData.detail || "⏰ Đã hết thời gian điểm danh!");
                return;
            }

            const result = await response.json();
            handleBatchResult(result);

        } catch (err) {
            console.error("Lỗi gửi dữ liệu quét:", err);
            setStatus("Không kết nối được đến server điểm danh!", "error");
        }
    }, 1200);
}

function stopAutoScan() {
    isAutoScanning = false;
    
    if (autoScanInterval) {
        clearInterval(autoScanInterval);
        autoScanInterval = null;
    }

    stopAttendanceTimer();

    if (checkinBtn) {
        checkinBtn.textContent = "Bắt đầu Quét Tự Động";
        checkinBtn.style.background = "#2ecc71";
    }
    if (classSelect) classSelect.disabled = false;
    clearCanvas();
    setStatus("Đã dừng tự động quét.", "");
}

function handleBatchResult(result) {
    if (result.status !== "success") {
        setStatus("❌ " + (result.detail || "Có lỗi xảy ra"), "error");
        clearCanvas();
        return;
    }

    const detected = result.detected_count || 0;
    const results = result.results || [];

    if (detected === 0) {
        setStatus("🔍 Đang quét... Đưa khuôn mặt vào khung hình camera", "ok");
        clearCanvas();
        return;
    }

    drawBoundingBoxes(results);

    results.forEach(res => {
        if (res.status === "success") {
            const percent = (res.similarity * 100).toFixed(1);
            setStatus(`🎉 ✅ Điểm danh THÀNH CÔNG: ${res.name} (${res.student_code})`, "ok");
            addLogItem(`✅ [${res.checkin_time}] ${res.name} (${res.student_code}) - Khớp ${percent}%`, false);
        } else if (res.status === "already_checked_in") {
            setStatus(`⚠️ ${res.name} (${res.student_code}) - ĐÃ ĐIỂM DANH RỒI!`, "warn");
        } else if (res.status === "not_in_mysql") {
            setStatus(`❌ Mã ${res.student_code} chưa có thông tin trong MySQL`, "error");
        } else if (res.status === "unknown") {
            setStatus("👤 Phát hiện người lạ (Khuôn mặt chưa được đăng ký)", "error");
        }
    });
}

function setStatus(text, type) {
    if (!statusText) return;
    statusText.textContent = text;
}

function addLogItem(text, isError) {
    if (!attendanceList) return;
    const li = document.createElement("li");
    li.textContent = text;
    if (isError) li.classList.add("error");
    attendanceList.prepend(li);
}

// ---------------------------------------------------------
// 🏫 QUẢN LÝ LỚP HỌC (CRUD, SEARCH & REFRESH)
// ---------------------------------------------------------

let globalClassesList = [];

async function loadClassManagementList() {
    const tbody = document.getElementById("classTableBody");
    if (!tbody) return;

    tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; padding: 20px;">⌛ Đang nạp danh sách lớp học...</td></tr>';

    try {
        const response = await fetch(`${API_BASE}/classes`, { headers: getAuthHeader() });
        if (!response.ok) throw new Error("Lỗi tải lớp học");

        globalClassesList = await response.json();
        renderClassTable(globalClassesList);
    } catch (err) {
        console.error("Lỗi nạp danh sách lớp:", err);
        tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; padding: 20px; color: red;">❌ Không thể kết nối đến máy chủ!</td></tr>';
    }
}

function renderClassTable(classes) {
    const tbody = document.getElementById("classTableBody");
    if (!tbody) return;

    if (!classes || classes.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; padding: 20px; color: #777;">Chưa có lớp học nào.</td></tr>';
        return;
    }

    tbody.innerHTML = "";
    classes.forEach((cls, index) => {
        const tr = document.createElement("tr");
        tr.style.borderBottom = "1px solid #eee";
        tr.innerHTML = `
            <td style="padding: 12px;">${index + 1}</td>
            <td style="padding: 12px;"><b>${cls.class_code || '---'}</b></td>
            <td style="padding: 12px;">${cls.class_name || cls.name || '---'}</td>
            <td style="padding: 12px; text-align: center;">
                <button onclick="editClass(${cls.id}, '${cls.class_code}', '${cls.class_name || cls.name}')" style="background: #f39c12; color: white; border: none; padding: 5px 10px; border-radius: 4px; cursor: pointer; margin-right: 5px;">✏️ Sửa</button>
                <button onclick="deleteClass(${cls.id})" style="background: #e74c3c; color: white; border: none; padding: 5px 10px; border-radius: 4px; cursor: pointer;">🗑️ Xóa</button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}
async function loadAllClassDropdowns() {
    try {
        // Tải lại danh sách lớp cho các select: classSelect (Tab camera), studentClassSelect (Tab SV), 
        // filterStudentClassSelect (Tab Lọc SV), reportClassSelect (Tab Báo cáo)
        if (typeof window.loadClasses === 'function') {
            await window.loadClasses();
        }
    } catch (err) {
        console.error("Lỗi đồng bộ danh sách lớp:", err);
    }
}
window.loadAllClassDropdowns = loadAllClassDropdowns;

async function handleSaveClass(event) {
    if (event) event.preventDefault();

    const classId = document.getElementById("classIdInput").value;
    const classCode = document.getElementById("classCodeInput").value.trim();
    const className = document.getElementById("classNameInput").value.trim();
    const statusText = document.getElementById("classFormStatus");

    if (!classCode || !className) {
        alert("Vui lòng nhập đầy đủ Mã lớp và Tên lớp!");
        return;
    }

    const payload = {
        class_code: classCode,
        class_name: className
    };

    const token = localStorage.getItem("access_token");
    
    // 💥 NẾU CÓ classId THÌ DÙNG METHOD 'PUT' (SỬA), NGUYÊN BẢN CHƯA CÓ THÌ DÙNG 'POST' (THÊM MỚI)
    const method = classId ? "PUT" : "POST";
    const url = classId ? `${API_BASE}/classes/${classId}` : `${API_BASE}/classes`;

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify(payload)
        });

        const contentType = response.headers.get("content-type");
        let result;
        if (contentType && contentType.includes("application/json")) {
            result = await response.json();
        } else {
            const rawText = await response.text();
            result = { detail: rawText };
        }

        if (response.ok) {
            statusText.style.color = "green";
            statusText.innerText = classId ? "Cập nhật lớp học thành công!" : "Thêm mới lớp học thành công!";
            
            resetClassForm();
            loadClassManagementList();
            
            // 💥 ĐỒNG BỘ LẠI TẤT CẢ DROPDOWN Ở CÁC TAB KHÁC NGAY LẬP TỨC
            if (typeof loadAllClassDropdowns === 'function') {
                await loadAllClassDropdowns();
            }
        } else {
            statusText.style.color = "red";
            if (response.status === 400 || response.status === 500) {
                statusText.innerText = "❌ Lỗi: Mã lớp này đã tồn tại trong hệ thống!";
            } else {
                statusText.innerText = "❌ " + (result.detail || "Có lỗi xảy ra khi lưu!");
            }
        }
    } catch (error) {
        console.error("Lỗi kết nối:", error);
        statusText.style.color = "red";
        statusText.innerText = "Lỗi kết nối máy chủ!";
    }
}

function editClass(id, code, name) {
    document.getElementById("classIdInput").value = id; // Gán ID để chuyển sang chế độ Sửa (PUT)
    document.getElementById("classCodeInput").value = code;
    document.getElementById("classNameInput").value = name;

    document.getElementById("classFormTitle").textContent = "✏️ Chỉnh sửa Lớp học";
    document.getElementById("saveClassBtn").textContent = "💾 Cập nhật Lớp";
    document.getElementById("cancelEditClassBtn").style.display = "inline-block";
}

function resetClassForm() {
    document.getElementById("classIdInput").value = "";
    document.getElementById("classForm").reset();
    document.getElementById("classFormTitle").textContent = "➕ Thêm Lớp học Mới";
    document.getElementById("saveClassBtn").textContent = "💾 Lưu Lớp học";
    document.getElementById("cancelEditClassBtn").style.display = "none";
}

async function deleteClass(classId) {
    if (!confirm("Bạn có chắc chắn muốn xóa lớp học này?")) return;

    try {
        const response = await fetch(`${API_BASE}/classes/${classId}`, {
            method: "DELETE",
            headers: getAuthHeader()
        });

        if (response.ok) {
            alert("Đã xóa lớp học thành công!");
            loadClassManagementList();
            if (typeof loadClasses === 'function') loadClasses();
        } else {
            const err = await response.json();
            alert("❌ Không thể xóa: " + (err.detail || "Lớp đang chứa dữ liệu liên quan."));
        }
    } catch (err) {
        console.error("Lỗi xóa lớp:", err);
        alert("❌ Lỗi kết nối máy chủ!");
    }
}

function filterClassTable() {
    const keyword = document.getElementById("searchClassInput").value.toLowerCase();
    const filtered = globalClassesList.filter(cls => {
        const code = (cls.class_code || '').toLowerCase();
        const name = (cls.class_name || cls.name || '').toLowerCase();
        return code.includes(keyword) || name.includes(keyword);
    });
    renderClassTable(filtered);
}

// ---------------------------------------------------------
// 📊 TẢI DANH SÁCH LỚP & LỊCH SỬ BÁO CÁO
// ---------------------------------------------------------

async function loadClasses() {
    try {
        const response = await fetch(`${API_BASE}/classes`, { headers: getAuthHeader() });
        if (!response.ok) throw new Error("Không lấy được danh sách lớp");
        
        const classes = await response.json();
        
        if (classSelect) {
            classSelect.innerHTML = '<option value="">-- Chọn lớp học --</option>';
            classes.forEach(cls => {
                const opt = document.createElement("option");
                opt.value = cls.id;
                opt.textContent = cls.class_name || cls.name || `Lớp ${cls.class_code}`;
                classSelect.appendChild(opt);
            });
        }

        const reportClassSelect = document.getElementById("reportClassSelect");
        if (reportClassSelect) {
            reportClassSelect.innerHTML = '<option value="">-- Chọn lớp để xem lịch sử --</option>';
            classes.forEach(cls => {
                const opt = document.createElement("option");
                opt.value = cls.id;
                opt.textContent = cls.class_name || cls.name || `Lớp ${cls.class_code}`;
                reportClassSelect.appendChild(opt);
            });
        }
    } catch (error) {
        console.error("Lỗi khi nạp danh sách lớp:", error);
    }
}

async function loadAttendanceHistory() {
    const reportClassSelect = document.getElementById("reportClassSelect");
    const tbody = document.getElementById("historyTableBody");
    
    if (!tbody) return;

    const classId = reportClassSelect ? reportClassSelect.value : "";

    if (!classId) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px; color: #888;">Vui lòng chọn lớp học để xem lịch sử.</td></tr>';
        return;
    }

    tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px;">⌛ Đang nạp dữ liệu lịch sử điểm danh...</td></tr>';

    try {
        const response = await fetch(`${API_BASE}/attendance/history?class_id=${classId}`, {
            headers: getAuthHeader()
        });

        if (!response.ok) throw new Error("Lỗi tải lịch sử");

        const history = await response.json();

        if (!history || history.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px; color: #777;">Chưa có dữ liệu điểm danh nào cho lớp này trong hôm nay.</td></tr>';
            return;
        }

        tbody.innerHTML = "";
        history.forEach((item, index) => {
            const tr = document.createElement("tr");
            tr.style.borderBottom = "1px solid #eee";
            tr.innerHTML = `
                <td style="padding: 12px 15px;">${index + 1}</td>
                <td style="padding: 12px 15px;"><b>${item.student_code || item.student_id}</b></td>
                <td style="padding: 12px 15px;">${item.full_name || item.name}</td>
                <td style="padding: 12px 15px;">${item.checkin_time || item.created_at}</td>
                <td style="padding: 12px 15px;">${item.similarity ? (item.similarity * 100).toFixed(1) + '%' : '100%'}</td>
                <td style="padding: 12px 15px;"><span style="color: #27ae60; font-weight: bold; background: #e8f8f5; padding: 4px 8px; border-radius: 4px;">✅ Có mặt</span></td>
            `;
            tbody.appendChild(tr);
        });

    } catch (err) {
        console.error("Lỗi lấy lịch sử:", err);
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px; color: red;">❌ Lỗi kết nối tới máy chủ!</td></tr>';
    }
}

// ---------------------------------------------------------
// 🌐 GLOBAL EXPORTS
// ---------------------------------------------------------

window.loadClasses = loadClasses;
window.loadReportClasses = loadClasses;
window.loadAttendanceHistory = loadAttendanceHistory;
window.stopAutoScan = stopAutoScan;
window.startAutoScan = startAutoScan;
window.loadClassManagementList = loadClassManagementList;
window.handleSaveClass = handleSaveClass;
window.editClass = editClass;
window.resetClassForm = resetClassForm;
window.deleteClass = deleteClass;
window.filterClassTable = filterClassTable;

document.addEventListener("DOMContentLoaded", () => {
    const token = localStorage.getItem("access_token");
    if (token) {
        loadClasses();
        loadClassManagementList();
    }

    // Đăng ký sự kiện nộp Form lớp học
    const classForm = document.getElementById("classForm");
    if (classForm) {
        classForm.addEventListener("submit", handleSaveClass);
    }

    // Đăng ký xem trước ảnh sinh viên
    const imageInput = document.getElementById("studentImageInput");
    const previewImg = document.getElementById("studentImagePreview");

    if (imageInput && previewImg) {
        imageInput.addEventListener("change", function (event) {
            const file = event.target.files[0];
            if (file) {
                previewImg.src = URL.createObjectURL(file);
            }
        });
    }
});

// ---------------------------------------------------------
// 👨‍🎓 QUẢN LÝ SINH VIÊN
// ---------------------------------------------------------

async function loadStudentsList() {
    const tbody = document.getElementById("studentTableBody");
    const filterSelect = document.getElementById("filterStudentClassSelect");
    if (!tbody) return;

    const DEFAULT_AVATAR = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40' viewBox='0 0 24 24'><circle cx='12' cy='8' r='4' fill='%23ccc'/><path d='M12 14c-6.1 0-8 4-8 4v2h16v-2s-1.9-4-8-4z' fill='%23ccc'/></svg>";

    const classId = filterSelect ? filterSelect.value : "";
    tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px;">⌛ Đang nạp danh sách sinh viên...</td></tr>';

    try {
        const url = classId ? `${API_BASE}/students?class_id=${classId}` : `${API_BASE}/students`;
        const response = await fetch(url, { headers: getAuthHeader() });

        if (!response.ok) throw new Error(`Mã lỗi ${response.status}`);

        const students = await response.json();

        if (!students || students.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px; color: #777;">Chưa có sinh viên nào trong danh sách.</td></tr>';
            return;
        }

        tbody.innerHTML = "";
        students.forEach((std, index) => {
            const tr = document.createElement("tr");
            tr.style.borderBottom = "1px solid #eee";
            
            let photoUrl = std.image_path || std.photo_url || std.avatar;
            if (!photoUrl) {
                photoUrl = DEFAULT_AVATAR;
            } else if (!photoUrl.startsWith('http') && !photoUrl.startsWith('data:')) {
                photoUrl = `${API_BASE.replace('/api/v1', '')}/${photoUrl.replace(/^\//, '')}`;
            }

            const img = document.createElement("img");
            img.src = photoUrl;
            img.alt = "Face";
            img.style.width = "40px";
            img.style.height = "40px";
            img.style.borderRadius = "50%";
            img.style.objectFit = "cover";
            img.style.border = "1px solid #ccc";
            img.onerror = function() {
                this.onerror = null;
                this.src = DEFAULT_AVATAR;
            };

            const classNameDisplay = std.class_name 
                ? (std.class_code ? `${std.class_name} (${std.class_code})` : std.class_name) 
                : 'Chưa xếp lớp';

            tr.innerHTML = `
                <td style="padding: 10px 12px;">${index + 1}</td>
                <td style="padding: 10px 12px;"><b>${std.student_code}</b></td>
                <td style="padding: 10px 12px;">${std.full_name || std.name}</td>
                <td style="padding: 10px 12px;">${classNameDisplay}</td>
                <td style="padding: 10px 12px;" class="img-container"></td>
                <td style="padding: 10px 12px;">
                    <button onclick="deleteStudent('${std.student_code || std.id}')" style="background: #e74c3c; color: white; border: none; padding: 5px 10px; border-radius: 4px; cursor: pointer;">🗑️ Xóa</button>
                </td>
            `;

            tr.querySelector(".img-container").appendChild(img);
            tbody.appendChild(tr);
        });

    } catch (err) {
        console.error("Lỗi nạp danh sách sinh viên:", err);
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px; color: red;">❌ Lỗi kết nối tới máy chủ!</td></tr>';
    }
}

async function handleAddStudent(e) {
    e.preventDefault();
    
    const codeInput = document.getElementById("studentCodeInput");
    const nameInput = document.getElementById("studentNameInput");
    const classSelect = document.getElementById("studentClassSelect");
    const imageInput = document.getElementById("studentImageInput");
    const statusSpan = document.getElementById("studentFormStatus");
    const saveBtn = document.getElementById("saveStudentBtn");

    if (!imageInput.files || imageInput.files.length === 0) {
        statusSpan.style.color = "red";
        statusSpan.textContent = "❌ Vui lòng chọn ảnh khuôn mặt mẫu!";
        return;
    }

    const formData = new FormData();
    formData.append("student_code", codeInput.value.trim());
    formData.append("full_name", nameInput.value.trim());
    formData.append("class_id", classSelect.value);
    formData.append("file", imageInput.files[0]);

    try {
        saveBtn.disabled = true;
        saveBtn.textContent = "⏳ Đang đăng ký...";
        statusSpan.style.color = "#333";
        statusSpan.textContent = "Đang trích xuất đặc trưng khuôn mặt...";

        const response = await fetch(`${API_BASE}/students/`, {
            method: "POST",
            headers: getAuthHeader(),
            body: formData
        });

        const result = await response.json();

        if (response.ok) {
            statusSpan.style.color = "green";
            statusSpan.textContent = "🎉 Thêm sinh viên thành công!";
            
            codeInput.value = "";
            nameInput.value = "";
            imageInput.value = "";
            
            loadStudentsList();
        } else {
            statusSpan.style.color = "red";
            statusSpan.textContent = "❌ " + (result.detail || "Đăng ký thất bại!");
        }
    } catch (err) {
        console.error("Lỗi đăng ký sinh viên:", err);
        statusSpan.style.color = "red";
        statusSpan.textContent = "❌ Lỗi kết nối máy chủ!";
    } finally {
        saveBtn.disabled = false;
        saveBtn.textContent = "💾 Đăng ký Sinh viên";
    }
}

async function deleteStudent(studentId) {
    if (!confirm("Bạn có chắc chắn muốn xóa sinh viên này khỏi hệ thống?")) return;

    try {
        const response = await fetch(`${API_BASE}/students/${studentId}`, {
            method: "DELETE",
            headers: getAuthHeader()
        });

        if (response.ok) {
            alert("Đã xóa sinh viên thành công!");
            loadStudentsList();
        } else {
            const result = await response.json();
            alert("❌ Không thể xóa: " + (result.detail || "Có lỗi xảy ra"));
        }
    } catch (err) {
        console.error("Lỗi xóa sinh viên:", err);
        alert("❌ Lỗi kết nối máy chủ!");
    }
}

const originalLoadClasses = window.loadClasses;
window.loadClasses = async function() {
    if (originalLoadClasses) await originalLoadClasses();

    try {
        const response = await fetch(`${API_BASE}/classes`, { headers: getAuthHeader() });
        if (response.ok) {
            const classes = await response.json();
            
            const studentClassSelect = document.getElementById("studentClassSelect");
            const filterClassSelect = document.getElementById("filterStudentClassSelect");

            if (studentClassSelect) {
                studentClassSelect.innerHTML = '<option value="">-- Chọn Lớp --</option>';
                classes.forEach(cls => {
                    const opt = document.createElement("option");
                    opt.value = cls.id;
                    opt.textContent = cls.class_name || cls.name || `Lớp ${cls.class_code}`;
                    studentClassSelect.appendChild(opt);
                });
            }

            if (filterClassSelect) {
                filterClassSelect.innerHTML = '<option value="">-- Tất cả các lớp --</option>';
                classes.forEach(cls => {
                    const opt = cls.class_name || cls.name || `Lớp ${cls.class_code}`;
                    const option = document.createElement("option");
                    option.value = cls.id;
                    option.textContent = opt;
                    filterClassSelect.appendChild(option);
                });
            }
        }
    } catch (e) {
        console.error("Lỗi nạp danh sách lớp cho Tab Sinh viên:", e);
    }
};


window.loadStudentsList = loadStudentsList;
window.handleAddStudent = handleAddStudent;
window.deleteStudent = deleteStudent;