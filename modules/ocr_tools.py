import os
import re
import cv2
import numpy as np
import pytesseract
from PIL import Image

if os.name == "nt":
    _default_tess = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(_default_tess):
        pytesseract.pytesseract.tesseract_cmd = _default_tess

_easyocr_reader = None


def get_easyocr_reader():
    """Chỉ nạp EasyOCR khi người dùng thực sự chọn để tiết kiệm RAM trên Streamlit Cloud."""
    global _easyocr_reader
    if _easyocr_reader is None:
        import easyocr
        _easyocr_reader = easyocr.Reader(["vi", "en"], gpu=False)
    return _easyocr_reader


def _read_image_bgr(image_path: str) -> np.ndarray:
    """Đọc ảnh an toàn kể cả đường dẫn có dấu tiếng Việt hoặc khoảng trắng."""
    data = np.fromfile(image_path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        pil_img = Image.open(image_path).convert("RGB")
        img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    return img


def _resize_if_large(img: np.ndarray, max_dim: int = 1800) -> np.ndarray:
    h, w = img.shape[:2]
    longest = max(h, w)
    if longest > max_dim:
        scale = max_dim / float(longest)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def _rotate_image_bound(image: np.ndarray, angle: float) -> np.ndarray:
    """Xoay ảnh không bị cắt mất góc chữ."""
    if abs(angle) < 0.5:
        return image
    h, w = image.shape[:2]
    center = (w / 2.0, h / 2.0)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos_v = abs(M[0, 0])
    sin_v = abs(M[0, 1])
    new_w = int((h * sin_v) + (w * cos_v))
    new_h = int((h * cos_v) + (w * sin_v))
    M[0, 2] += (new_w / 2.0) - center[0]
    M[1, 2] += (new_h / 2.0) - center[1]
    return cv2.warpAffine(
        image, M, (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )


def _estimate_skew_angle(img_bgr: np.ndarray) -> float:
    """Ước lượng góc nghiêng dòng chữ trong khoảng (-88° đến +88°)."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if max(h, w) > 1200:
        scale = 1200.0 / max(h, w)
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 15
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    dilated = cv2.dilate(thresh, kernel, iterations=1)

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    angles = []
    weights = []

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < 150:
            continue
        rect = cv2.minAreaRect(cnt)
        (_, _), (rw, rh), _ = rect
        if min(rw, rh) < 5:
            continue
        aspect = max(rw, rh) / max(min(rw, rh), 1.0)
        if aspect < 2.0:
            continue

        box = cv2.boxPoints(rect)
        edge1 = box[1] - box[0]
        edge2 = box[2] - box[1]
        len1 = float(np.linalg.norm(edge1))
        len2 = float(np.linalg.norm(edge2))
        long_edge = edge1 if len1 >= len2 else edge2
        ang = float(np.degrees(np.arctan2(long_edge[1], long_edge[0])))
        if ang > 90.0:
            ang -= 180.0
        elif ang <= -90.0:
            ang += 180.0

        angles.append(ang)
        weights.append(max(len1, len2))

    if not angles:
        return 0.0

    rad2 = np.radians(np.array(angles) * 2.0)
    w_arr = np.array(weights, dtype=np.float64)
    mean_ang = 0.5 * float(
        np.degrees(np.arctan2(np.sum(w_arr * np.sin(rad2)), np.sum(w_arr * np.cos(rad2))))
    )
    return max(-88.0, min(88.0, mean_ang))


def _check_osd_orientation(img_bgr: np.ndarray) -> int:
    """Kiểm tra ảnh bị ngược 180° hoặc xoay ngang 90°/270° bằng Tesseract OSD."""
    try:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        osd = pytesseract.image_to_osd(gray)
        rot_m = re.search(r"Rotate:\s*(\d+)", osd)
        conf_m = re.search(r"Orientation confidence:\s*([\d.]+)", osd)
        if rot_m and conf_m and float(conf_m.group(1)) >= 1.5:
            return int(rot_m.group(1))
    except Exception:
        pass
    return 0


def auto_deskew_image(image_path: str) -> tuple[np.ndarray, float]:
    """Tự động căn thẳng ảnh mọi góc nghiêng và kiểm tra xoay ngược."""
    img_bgr = _resize_if_large(_read_image_bgr(image_path))
    total_angle = 0.0

    coarse_rot = _check_osd_orientation(img_bgr)
    if coarse_rot == 90:
        img_bgr = cv2.rotate(img_bgr, cv2.ROTATE_90_CLOCKWISE)
        total_angle -= 90.0
    elif coarse_rot == 180:
        img_bgr = cv2.rotate(img_bgr, cv2.ROTATE_180)
        total_angle += 180.0
    elif coarse_rot == 270:
        img_bgr = cv2.rotate(img_bgr, cv2.ROTATE_90_COUNTERCLOCKWISE)
        total_angle += 90.0

    fine_angle = _estimate_skew_angle(img_bgr)
    if abs(fine_angle) >= 1.2:
        img_bgr = _rotate_image_bound(img_bgr, fine_angle)
        total_angle += fine_angle

    if _check_osd_orientation(img_bgr) == 180:
        img_bgr = cv2.rotate(img_bgr, cv2.ROTATE_180)
        total_angle += 180.0

    return img_bgr, total_angle


def _enhance_for_tesseract(img_bgr: np.ndarray) -> np.ndarray:
    """Làm trắng nền giấy dịu nhẹ để giữ nguyên nét chữ in nghiêng và dấu tiếng Việt."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if max(h, w) < 2000:
        scale = 2000.0 / float(max(h, w))
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    # Khử bóng đổ nền giấy xám nhưng không cắt gắt nét chữ in nghiêng mảnh
    dilated_bg = cv2.dilate(gray, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    bg = cv2.GaussianBlur(dilated_bg, (55, 55), 0)
    norm = cv2.divide(gray, np.maximum(bg, 1), scale=255)

    # Kéo tương phản dịu để nét chữ đậm vừa phải, giữ đủ dấu hỏi/ngã/nặng
    norm = np.clip((norm.astype(np.float32) - 18.0) * (255.0 / 230.0), 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(norm, (0, 0), 0.8)
    sharp = cv2.addWeighted(norm, 1.18, blur, -0.18, 0)
    return sharp


def ocr_tesseract(image_path: str) -> str:
    """Trích xuất văn bản theo từng dòng thẳng hàng bằng Tesseract OCR (--psm 6)."""
    deskewed_bgr, _ = auto_deskew_image(image_path)
    enhanced = _enhance_for_tesseract(deskewed_bgr)
    pil_img = Image.fromarray(enhanced)
    # Dùng --psm 6 để đọc tuần tự từng dòng từ trên xuống, tránh bị xáo trộn cột như --psm 3
    text = pytesseract.image_to_string(pil_img, lang="vie+eng", config="--oem 1 --psm 6")
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def ocr_easyocr(image_path: str) -> str:
    """Trích xuất văn bản bằng EasyOCR và gom dòng theo tọa độ chuẩn."""
    deskewed_bgr, _ = auto_deskew_image(image_path)
    reader = get_easyocr_reader()
    results = reader.readtext(deskewed_bgr, detail=1)
    if not results:
        return ""

    items = []
    for bbox, txt, _ in results:
        txt_clean = " ".join(str(txt).split())
        if not txt_clean:
            continue
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        items.append({
            "text": txt_clean,
            "x_min": min(xs),
            "y_mid": (min(ys) + max(ys)) / 2.0,
            "h": max(ys) - min(ys),
        })

    items.sort(key=lambda d: (d["y_mid"], d["x_min"]))

    lines = []
    for item in items:
        placed = False
        for line in lines:
            avg_y = sum(x["y_mid"] for x in line) / len(line)
            avg_h = sum(x["h"] for x in line) / len(line)
            if abs(item["y_mid"] - avg_y) <= max(avg_h * 0.6, 12):
                line.append(item)
                placed = True
                break
        if not placed:
            lines.append([item])

    output_lines = []
    for line in lines:
        line.sort(key=lambda d: d["x_min"])
        output_lines.append(" ".join(d["text"] for d in line))

    return "\n".join(output_lines)