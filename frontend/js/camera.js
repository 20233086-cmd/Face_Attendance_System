// [Thành viên 4] Điều khiển webcam bằng HTML5 MediaDevices API

let currentStream = null;

async function startCamera() {
    const video = document.getElementById("webcam");
    try {
        currentStream = await navigator.mediaDevices.getUserMedia({
            video: { width: 640, height: 480 },
            audio: false,
        });
        video.srcObject = currentStream;
        return true;
    } catch (err) {
        console.error("Không thể truy cập camera:", err);
        alert("Không thể truy cập camera. Vui lòng cấp quyền truy cập.");
        return false;
    }
}

function stopCamera() {
    if (currentStream) {
        currentStream.getTracks().forEach((track) => track.stop());
        currentStream = null;
    }
}

/**
 * Chụp 1 khung hình hiện tại từ video -> trả về Blob ảnh JPEG.
 * Dùng Promise để dễ `await` khi gọi ở app.js.
 */
function captureFrame() {
    return new Promise((resolve) => {
        const video = document.getElementById("webcam");
        const canvas = document.createElement("canvas");
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;

        const context = canvas.getContext("2d");
        context.drawImage(video, 0, 0, canvas.width, canvas.height);

        canvas.toBlob((blob) => resolve(blob), "image/jpeg", 0.92);
    });
}
