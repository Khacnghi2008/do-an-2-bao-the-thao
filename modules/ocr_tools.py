import os
import math
import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageOps
import easyocr

if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

_easyocr_reader = None

def get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None:
        _easyocr_reader = easyocr.Reader(['vi', 'en'], gpu=False)
    return _easyocr_reader

def _rotate_bound(img: np.ndarray, angle: float, border_value=None) -> np.ndarray:
    """Xoay ảnh theo góc (độ) và mở rộng khung hình để không bị cắt mất chữ ở góc."""
    h, w = img.shape[:2]
    center = (w / 2.0, h / 2.0)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos = abs(M[0, 0])
    sin = abs(M[0, 1])
    new_w = int((h * sin) + (w * cos))
    new_h = int((h * cos) + (w * sin))
    M[0, 2] += (new_w / 2.0) - center[0]
    M[1, 2] += (new_h / 2.0) - center[1]

    if border_value is None:
        if len(img.shape) == 3:
            border_value = tuple(map(int, np.median(img.reshape(-1, 3), axis=0)))
        else:
            border_value = 0

    return cv2.warpAffine(
        img, M, (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border_value
    )

def _build_text_mask(gray: np.ndarray) -> np.ndarray:
    """Tạo mặt nạ chỉ giữ lại nét chữ, loại bỏ nền bàn phím tối và vùng ảnh lớn."""
    h, w = gray.shape
    scale = min(1.0, 700.0 / max(h, w))
    small = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    # Adaptive threshold miễn nhiễm với vùng tối (bàn phím, bóng râm)
    thresh = cv2.adaptiveThreshold(
        small, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 25, 15
    )

    # Lọc bỏ các mảng nhiễu quá lớn (khung ảnh, bàn phím) và chấm bụi quá nhỏ
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(thresh, connectivity=8)
    clean_mask = np.zeros_like(thresh)
    max_comp_h = max(45, int(small.shape[0] * 0.09))
    max_comp_w = max(55, int(small.shape[1] * 0.12))

    for i in range(1, num_labels):
        cw = stats[i, cv2.CC_STAT_WIDTH]
        ch = stats[i, cv2.CC_STAT_HEIGHT]
        area = stats[i, cv2.CC_STAT_AREA]
        if 8 <= area <= 1200 and 3 <= cw <= max_comp_w and 5 <= ch <= max_comp_h:
            clean_mask[labels == i] = 255

    return clean_mask

def _detect_skew_angle(gray: np.ndarray) -> float:
    """Quét góc nghiêng toàn dải (-88° đến +88°) bằng phương sai chiếu ngang."""
    mask = _build_text_mask(gray)
    if np.count_nonzero(mask) < 100:
        return 0.0

    # Thu nhỏ và đặt vào khung vuông để xoay mọi góc không bị cắt dữ liệu
    mh, mw = mask.shape
    scale = min(1.0, 320.0 / max(mh, mw))
    m_small = cv2.resize(mask, (int(mw * scale), int(mh * scale)), interpolation=cv2.INTER_NEAREST)

    diag = int(math.hypot(m_small.shape[0], m_small.shape[1])) + 4
    canvas = np.zeros((diag, diag), dtype=np.uint8)
    y0 = (diag - m_small.shape[0]) // 2
    x0 = (diag - m_small.shape[1]) // 2
    canvas[y0:y0 + m_small.shape[0], x0:x0 + m_small.shape[1]] = m_small
    center = (diag / 2.0, diag / 2.0)

    def score_angle(ang: float) -> float:
        M = cv2.getRotationMatrix2D(center, ang, 1.0)
        rot = cv2.warpAffine(canvas, M, (diag, diag), flags=cv2.INTER_NEAREST)
        row_sums = rot.sum(axis=1, dtype=np.float64)
        return float(np.sum(row_sums * row_sums))

    # Quét thô mỗi 2 độ từ -88° đến +88°
    coarse_angles = range(-88, 90, 2)
    best_angle = max(coarse_angles, key=score_angle)

    # Quét tinh mỗi 0.5 độ quanh góc tốt nhất
    fine_angles = np.arange(best_angle - 2.0, best_angle + 2.1, 0.5)
    best_angle = float(max(fine_angles, key=score_angle))
    return best_angle

def _fix_upside_down_osd(img: np.ndarray) -> np.ndarray:
    """Dùng Tesseract OSD kiểm tra xem ảnh sau khi căn ngang có bị lộn ngược 180° không."""
    try:
        pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        osd = pytesseract.image_to_osd(pil_img)
        rot_match = None
        conf_match = 0.0
        for line in osd.splitlines():
            if line.startswith("Rotate:"):
                rot_match = int(line.split(":")[1].strip())
            elif line.startswith("Orientation confidence:"):
                conf_match = float(line.split(":")[1].strip())
        if rot_match == 180 and conf_match >= 1.2:
            return cv2.rotate(img, cv2.ROTATE_180)
    except Exception:
        pass
    return img

def auto_deskew_image(image_path: str) -> tuple[np.ndarray, float]:
    """Căn thẳng mọi ảnh nghiêng/xoay dọc và tăng nhẹ độ rõ nét của chữ."""
    pil_img = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    # Thu nhỏ nhẹ nếu ảnh điện thoại quá lớn (> 2200px) để tăng tốc và ổn định OCR
    h, w = img.shape[:2]
    if max(h, w) > 2200:
        s = 2200.0 / max(h, w)
        img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    angle = _detect_skew_angle(gray)

    if abs(angle) >= 1.2:
        img = _rotate_bound(img, angle)
        img = _fix_upside_down_osd(img)

    # Tăng tương phản nhẹ trên kênh sáng để chữ in đen trắng nổi rõ hơn
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    enhanced = cv2.cvtColor(cv2.merge((clahe.apply(l_ch), a_ch, b_ch)), cv2.COLOR_LAB2BGR)

    return enhanced, angle

def _reconstruct_lines(ocr_results: list) -> tuple[str, float]:
    """Sắp xếp các khung chữ theo từng dòng ngang (trên -> dưới, trái -> phải) để giữ đúng định dạng."""
    items = []
    confs = []
    for bbox, text, conf in ocr_results:
        t = str(text).strip()
        if not t or conf < 0.15:
            continue
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        items.append({
            "text": t,
            "conf": float(conf),
            "x_min": min(xs),
            "y_center": sum(ys) / 4.0,
            "height": max(1.0, max(ys) - min(ys))
        })
        confs.append(float(conf))

    if not items:
        return "", 0.0

    items.sort(key=lambda x: x["y_center"])
    lines = []
    for item in items:
        placed = False
        for line in reversed(lines[-3:]):
            tol = max(item["height"], line["h_mean"]) * 0.55
            if abs(item["y_center"] - line["y_mean"]) <= tol:
                line["items"].append(item)
                n = len(line["items"])
                line["y_mean"] = sum(i["y_center"] for i in line["items"]) / n
                line["h_mean"] = sum(i["height"] for i in line["items"]) / n
                placed = True
                break
        if not placed:
            lines.append({
                "y_mean": item["y_center"],
                "h_mean": item["height"],
                "items": [item]
            })

    lines.sort(key=lambda l: l["y_mean"])
    formatted_lines = []
    for line in lines:
        line["items"].sort(key=lambda i: i["x_min"])
        formatted_lines.append(" ".join(i["text"] for i in line["items"]))

    avg_conf = sum(confs) / len(confs)
    return "\n".join(formatted_lines), avg_conf

def ocr_tesseract(image_path: str) -> str:
    """Trích xuất văn bản bằng Tesseract OCR sau khi tự động xoay thẳng."""
    deskewed, _ = auto_deskew_image(image_path)
    pil_img = Image.fromarray(cv2.cvtColor(deskewed, cv2.COLOR_BGR2RGB))
    text = pytesseract.image_to_string(pil_img, lang='vie+eng', config='--psm 6')
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return "\n".join(lines)

def ocr_easyocr(image_path: str) -> str:
    """Trích xuất văn bản bằng EasyOCR sau khi tự động xoay thẳng và gom dòng chuẩn."""
    deskewed, angle = auto_deskew_image(image_path)
    reader = get_easyocr_reader()

    res_0 = reader.readtext(deskewed, detail=1)
    text_0, conf_0 = _reconstruct_lines(res_0)

    # Nếu ảnh ban đầu xoay gắt (> 45°) hoặc độ tự tin thấp, thử thêm góc đảo ngược 180°
    if abs(angle) > 45 or conf_0 < 0.48:
        flipped = cv2.rotate(deskewed, cv2.ROTATE_180)
        res_180 = reader.readtext(flipped, detail=1)
        text_180, conf_180 = _reconstruct_lines(res_180)
        score_0 = conf_0 * len(text_0)
        score_180 = conf_180 * len(text_180)
        if score_180 > score_0 * 1.08:
            return text_180

    return text_0