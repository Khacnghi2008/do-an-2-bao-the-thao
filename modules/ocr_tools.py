import os
import re
import unicodedata
import cv2
import numpy as np
import pytesseract
from PIL import Image

if os.name == "nt":
    _default_tess = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(_default_tess):
        pytesseract.pytesseract.tesseract_cmd = _default_tess

_easyocr_reader = None

# Tập từ tiếng Việt & thể thao phổ biến dùng để nhận diện đúng chiều chữ (chống lật gương & xoay ngược)
_ORIENTATION_VOCAB = {
    "va", "cua", "la", "co", "trong", "cho", "voi", "duoc", "cac", "nhung",
    "mot", "nguoi", "nay", "do", "da", "dang", "se", "tai", "khi", "tu",
    "tren", "duoi", "ve", "sau", "truoc", "cung", "nhu", "nhung", "khong",
    "viet", "nam", "tran", "dau", "giai", "bong", "chuyen", "boi", "loi",
    "vo", "dich", "thang", "thua", "ty", "ti", "so", "hcv", "hcb", "hcd",
    "hlv", "doi", "tuyen", "chung", "ket", "ban", "vong", "bang", "hang",
    "the", "thao", "dan", "tri", "ngay", "thang", "quoc", "chau", "para",
    "games", "cup", "league", "pool", "asean", "avc", "ronaldo", "hoang",
    "hoa", "nhu", "kiet", "thuy", "gianh", "chien", "that", "bai", "tay",
    "kinh", "ngu", "co", "vua", "chop", "cam", "thi", "phat", "nam", "nu",
    "van", "dong", "vien", "dat", "lap", "tong", "cong", "dien", "ra",
}


def get_easyocr_reader():
    """Chỉ nạp EasyOCR khi người dùng chọn để tiết kiệm RAM trên Streamlit Cloud."""
    global _easyocr_reader
    if _easyocr_reader is None:
        import easyocr
        _easyocr_reader = easyocr.Reader(["vi", "en"], gpu=False)
    return _easyocr_reader


def _strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text)).replace("đ", "d").replace("Đ", "D").lower()
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _read_image_bgr(image_path: str) -> np.ndarray:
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


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]  # top-left
    rect[2] = pts[np.argmax(s)]  # bottom-right
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]  # top-right
    rect[3] = pts[np.argmax(diff)]  # bottom-left
    return rect


def _try_perspective_unwrap(img_bgr: np.ndarray) -> tuple[np.ndarray, bool]:
    """
    Kéo phẳng tờ báo khi chụp góc máy xéo mạnh tạo hình thang (chỉ áp dụng khi phát hiện rõ 4 góc giấy).
    """
    h, w = img_bgr.shape[:2]
    img_area = float(h * w)
    scale = 1.0
    work = img_bgr
    if max(h, w) > 900:
        scale = 900.0 / float(max(h, w))
        work = cv2.resize(img_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    closed = cv2.morphologyEx(otsu, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return img_bgr, False

    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    work_area = float(work.shape[0] * work.shape[1])

    for cnt in contours[:3]:
        area = cv2.contourArea(cnt)
        ratio = area / work_area
        if not (0.28 <= ratio <= 0.93):
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.025 * peri, True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue

        pts = approx.reshape(4, 2).astype(np.float32) / scale
        rect = _order_quad_points(pts)
        tl, tr, br, bl = rect

        w_top = float(np.linalg.norm(tr - tl))
        w_bot = float(np.linalg.norm(br - bl))
        h_left = float(np.linalg.norm(bl - tl))
        h_right = float(np.linalg.norm(br - tr))

        max_w = int(max(w_top, w_bot))
        max_h = int(max(h_left, h_right))
        if min(max_w, max_h) < 250 or (max_w * max_h) < img_area * 0.25:
            continue

        # Chỉ kéo phối cảnh nếu thực sự bị méo hình thang rõ rệt
        w_skew = max(w_top, w_bot) / max(min(w_top, w_bot), 1.0)
        h_skew = max(h_left, h_right) / max(min(h_left, h_right), 1.0)
        if w_skew < 1.07 and h_skew < 1.07:
            return img_bgr, False

        dst = np.array(
            [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
            dtype=np.float32,
        )
        M = cv2.getPerspectiveTransform(rect, dst)
        warped = cv2.warpPerspective(
            img_bgr, M, (max_w, max_h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(255, 255, 255),
        )
        return warped, True

    return img_bgr, False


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


def _enhance_for_tesseract(img_bgr: np.ndarray, target_max: int = 2000) -> np.ndarray:
    """Làm trắng nền giấy dịu nhẹ để giữ nguyên nét chữ in nghiêng và dấu tiếng Việt."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if max(h, w) < target_max:
        scale = target_max / float(max(h, w))
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    elif max(h, w) > target_max:
        scale = target_max / float(max(h, w))
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    dilated_bg = cv2.dilate(gray, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    bg = cv2.GaussianBlur(dilated_bg, (55, 55), 0)
    norm = cv2.divide(gray, np.maximum(bg, 1), scale=255)

    norm = np.clip((norm.astype(np.float32) - 18.0) * (255.0 / 230.0), 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(norm, (0, 0), 0.8)
    sharp = cv2.addWeighted(norm, 1.18, blur, -0.18, 0)
    return sharp


def _score_readability(gray_img: np.ndarray) -> tuple[float, int, float]:
    """
    Chấm điểm khả năng đọc hiểu văn bản ở một hướng ảnh để phân biệt chính xác:
    ảnh xuôi (0°), xoay ngược (180°), lật gương ngang (mirror), hay lật gương + 180°.
    """
    try:
        data = pytesseract.image_to_data(
            Image.fromarray(gray_img),
            lang="vie+eng",
            config="--oem 1 --psm 6",
            output_type=pytesseract.Output.DICT,
        )
    except Exception:
        return 0.0, 0, 0.0

    confs = []
    valid_words = 0
    known_hits = 0
    garbage = 0

    for txt, conf_raw in zip(data.get("text", []), data.get("conf", [])):
        word = str(txt).strip()
        if not word:
            continue
        try:
            conf = float(conf_raw)
        except Exception:
            conf = -1.0
        if conf < 0:
            continue

        clean = re.sub(r"^[^\wÀ-ỹ]+|[^\wÀ-ỹ]+$", "", word)
        if len(clean) < 2:
            continue

        confs.append(conf)
        alnum_ratio = sum(ch.isalnum() for ch in clean) / max(len(clean), 1)
        if conf >= 45 and alnum_ratio >= 0.85:
            valid_words += 1
            norm_w = _strip_accents(clean)
            if norm_w in _ORIENTATION_VOCAB:
                known_hits += 1
        elif conf < 30 or alnum_ratio < 0.6:
            garbage += 1

    avg_conf = (sum(confs) / len(confs)) if confs else 0.0
    score = (known_hits * 28.0) + (valid_words * 3.5) + (avg_conf * 0.6) - (garbage * 1.5)
    return score, known_hits, avg_conf


def _detect_and_fix_flip_and_rotation(img_bgr: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """
    Tự động phát hiện và hiệu chỉnh ảnh bị lật ngược qua gương, xoay 180°, hoặc xoay ngang 90°/270°.
    """
    probe = _enhance_for_tesseract(img_bgr, target_max=950)

    # 1. Kiểm tra nhanh hướng hiện tại trước (nếu đã đọc chuẩn thì trả về ngay để tiết kiệm thời gian)
    s0, k0, c0 = _score_readability(probe)
    if k0 >= 5 and c0 >= 62.0 and s0 >= 180.0:
        return img_bgr, []

    # 2. Thử 3 hướng đối xứng còn lại: xoay 180°, lật gương ngang, lật gương + 180° (lật dọc)
    candidates = [
        ("normal", s0, k0, c0),
        ("rot180", *_score_readability(cv2.rotate(probe, cv2.ROTATE_180))),
        ("mirror_h", *_score_readability(cv2.flip(probe, 1))),
        ("mirror_v", *_score_readability(cv2.flip(probe, 0))),
    ]
    best = max(candidates, key=lambda x: x[1])

    # 3. Nếu cả 4 hướng ngang đều đọc rất kém (ảnh vẫn đang xoay dọc 90°/270°), kiểm tra thêm hướng dọc
    if best[2] < 3 and best[1] < 90.0:
        p90 = cv2.rotate(probe, cv2.ROTATE_90_CLOCKWISE)
        p270 = cv2.rotate(probe, cv2.ROTATE_90_COUNTERCLOCKWISE)
        extra = [
            ("rot90", *_score_readability(p90)),
            ("rot270", *_score_readability(p270)),
            ("mirror_rot90", *_score_readability(cv2.flip(p90, 1))),
            ("mirror_rot270", *_score_readability(cv2.flip(p270, 1))),
        ]
        best = max(candidates + extra, key=lambda x: x[1])

    mode = best[0]
    # Chỉ biến đổi khi hướng mới vượt trội rõ rệt so với hướng gốc
    if mode == "normal" or best[1] < s0 + 18.0:
        return img_bgr, []

    if mode == "rot180":
        return cv2.rotate(img_bgr, cv2.ROTATE_180), ["Xoay ngược 180°"]
    if mode == "mirror_h":
        return cv2.flip(img_bgr, 1), ["Lật lại ảnh ngược qua gương"]
    if mode == "mirror_v":
        return cv2.flip(img_bgr, 0), ["Lật lại ảnh gương & xoay 180°"]
    if mode == "rot90":
        return cv2.rotate(img_bgr, cv2.ROTATE_90_CLOCKWISE), ["Xoay 90° thuận chiều kim đồng hồ"]
    if mode == "rot270":
        return cv2.rotate(img_bgr, cv2.ROTATE_90_COUNTERCLOCKWISE), ["Xoay 90° ngược chiều kim đồng hồ"]
    if mode == "mirror_rot90":
        return cv2.flip(cv2.rotate(img_bgr, cv2.ROTATE_90_CLOCKWISE), 1), ["Xoay 90° & lật lại ảnh gương"]
    if mode == "mirror_rot270":
        return cv2.flip(cv2.rotate(img_bgr, cv2.ROTATE_90_COUNTERCLOCKWISE), 1), ["Xoay 270° & lật lại ảnh gương"]

    return img_bgr, []


def auto_correct_image(image_path: str) -> tuple[np.ndarray, float, list[str]]:
    """
    Pipeline hiệu chỉnh hình học toàn diện:
    1) Kéo phẳng góc chụp xéo phối cảnh -> 2) Căn thẳng dòng chữ -> 3) Chống lật gương & xoay 180°/90°.
    """
    img_bgr = _resize_if_large(_read_image_bgr(image_path))
    notes = []
    total_angle = 0.0

    # Bước 1: Kéo phẳng phối cảnh nếu chụp tờ báo bị xéo hình thang
    img_bgr, did_unwrap = _try_perspective_unwrap(img_bgr)
    if did_unwrap:
        notes.append("Kéo phẳng góc máy xéo")

    # Bước 2: Căn thẳng dòng chữ bị nghiêng
    fine_angle = _estimate_skew_angle(img_bgr)
    if abs(fine_angle) >= 1.2:
        img_bgr = _rotate_image_bound(img_bgr, fine_angle)
        total_angle += fine_angle
        notes.append(f"Căn thẳng góc nghiêng ({fine_angle:+.1f}°)")

    # Bước 3: Kiểm tra & xử lý lật ngược qua gương, xoay 180° hoặc xoay dọc
    img_bgr, flip_notes = _detect_and_fix_flip_and_rotation(img_bgr)
    notes.extend(flip_notes)

    # Bước 4: Căn tinh lại lần cuối nếu vừa lật/xoay làm lệch nhẹ
    if flip_notes:
        re_angle = _estimate_skew_angle(img_bgr)
        if abs(re_angle) >= 1.5:
            img_bgr = _rotate_image_bound(img_bgr, re_angle)
            total_angle += re_angle

    return img_bgr, total_angle, notes


def auto_deskew_image(image_path: str) -> tuple[np.ndarray, float]:
    """Giữ tương thích ngược với các script đánh giá cũ."""
    img_bgr, angle, _ = auto_correct_image(image_path)
    return img_bgr, angle


def ocr_tesseract(image_path: str, precorrected_bgr: np.ndarray = None) -> str:
    """Trích xuất văn bản theo từng dòng thẳng hàng bằng Tesseract OCR."""
    deskewed_bgr = precorrected_bgr if precorrected_bgr is not None else auto_correct_image(image_path)[0]
    enhanced = _enhance_for_tesseract(deskewed_bgr, target_max=2000)
    pil_img = Image.fromarray(enhanced)
    text = pytesseract.image_to_string(pil_img, lang="vie+eng", config="--oem 1 --psm 6")
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def ocr_easyocr(image_path: str, precorrected_bgr: np.ndarray = None) -> str:
    """Trích xuất văn bản bằng EasyOCR và gom dòng theo tọa độ chuẩn."""
    deskewed_bgr = precorrected_bgr if precorrected_bgr is not None else auto_correct_image(image_path)[0]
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