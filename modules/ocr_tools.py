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

VN_UPPER = "A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
VN_LOWER = "a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
VN_WORD_CHARS = VN_UPPER + VN_LOWER + "0-9"

_TRIM_PUNCT_RE = re.compile(rf"^[^{VN_WORD_CHARS}]+|[^{VN_WORD_CHARS}]+$")
_MIXED_CASE_RE = re.compile(rf"[{VN_LOWER}][{VN_UPPER}]")
_VN_ACCENT_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]"
)

_VALID_VN_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,;:!?()\"'/-–%+"
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)

_ORIENTATION_VOCAB = {
    "va", "cua", "la", "co", "trong", "cho", "voi", "duoc", "cac", "nhung",
    "mot", "nguoi", "nay", "do", "da", "dang", "se", "tai", "khi", "tu",
    "tren", "duoi", "ve", "sau", "truoc", "cung", "nhu", "khong", "viet",
    "nam", "tran", "dau", "giai", "bong", "chuyen", "boi", "loi", "vo",
    "dich", "thang", "thua", "ty", "ti", "so", "hcv", "hcb", "hcd", "hlv",
    "doi", "tuyen", "chung", "ket", "ban", "vong", "bang", "hang", "the",
    "thao", "dan", "tri", "ngay", "quoc", "chau", "para", "games", "cup",
    "league", "pool", "asean", "avc", "ronaldo", "hoang", "hoa", "kiet",
    "thuy", "gianh", "chien", "that", "bai", "tay", "kinh", "ngu", "vua",
    "chop", "cam", "thi", "phat", "nu", "van", "dong", "vien", "dat", "lap",
    "tong", "cong", "dien", "ra", "cuoc", "lich", "su", "thuong", "ech", "buom",
}

_KNOWN_UPPER_ACRONYMS = {
    "HCV", "HCB", "HCĐ", "HCD", "HLV", "AVC", "ASEAN", "SEA", "BTC", "USD",
    "FPF", "RDFPF", "VĐV", "VDV", "CR7", "UEFA", "FIFA", "AFC", "NBA", "ATP",
    "WTA", "VTV", "VOV", "VN", "TP", "HCM", "CLB", "ASIAD", "AM", "PM",
    "S4", "S6", "SB3", "SB5", "SM6", "B1", "B2B3", "U23", "U19", "U20", "F1",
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


def _resize_if_large(img: np.ndarray, max_dim: int = 2200) -> np.ndarray:
    h, w = img.shape[:2]
    longest = max(h, w)
    if longest > max_dim:
        scale = max_dim / float(longest)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def _try_perspective_unwrap(img_bgr: np.ndarray) -> tuple[np.ndarray, bool]:
    """Kéo phẳng tờ báo khi chụp góc máy xéo mạnh tạo hình thang."""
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


def _rotate_image_bound_with_mask(image: np.ndarray, angle: float) -> tuple[np.ndarray, np.ndarray]:
    """Xoay ảnh không bị cắt góc, đồng thời trả về mặt nạ phân biệt điểm ảnh thật với viền trắng padding."""
    h, w = image.shape[:2]
    orig_mask = np.full((h, w), 255, dtype=np.uint8)
    if abs(angle) < 0.5:
        return image, orig_mask

    center = (w / 2.0, h / 2.0)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos_v = abs(M[0, 0])
    sin_v = abs(M[0, 1])
    new_w = int((h * sin_v) + (w * cos_v))
    new_h = int((h * cos_v) + (w * sin_v))
    M[0, 2] += (new_w / 2.0) - center[0]
    M[1, 2] += (new_h / 2.0) - center[1]

    rot_img = cv2.warpAffine(
        image, M, (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )
    rot_mask = cv2.warpAffine(
        orig_mask, M, (new_w, new_h),
        flags=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    return rot_img, rot_mask


def _crop_to_paper_region(img_bgr: np.ndarray, valid_mask: np.ndarray = None) -> np.ndarray:
    """
    Cắt bỏ vùng nền bàn phím/bàn gỗ tối màu và tam giác trắng dư sau khi xoay ảnh
    để phóng to tối đa vùng trang báo thật trước khi OCR.
    """
    h, w = img_bgr.shape[:2]
    if valid_mask is None:
        valid_mask = np.full((h, w), 255, dtype=np.uint8)

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    valid_pixels = gray[valid_mask > 0]
    if valid_pixels.size < 2000:
        return img_bgr

    p85 = float(np.percentile(valid_pixels, 85))
    p15 = float(np.percentile(valid_pixels, 15))

    # Nếu ảnh không có nền tối bao quanh (vd: ảnh chụp màn hình nền trắng), chỉ giữ nguyên
    if p85 < 115.0 or (p85 - p15) < 42.0:
        return img_bgr

    scale = 1.0
    work_g = gray
    work_m = valid_mask
    if max(h, w) > 900:
        scale = 900.0 / float(max(h, w))
        nw, nh = int(w * scale), int(h * scale)
        work_g = cv2.resize(gray, (nw, nh), interpolation=cv2.INTER_AREA)
        work_m = cv2.resize(valid_mask, (nw, nh), interpolation=cv2.INTER_NEAREST)

    wh, ww = work_g.shape[:2]
    valid_area = float(np.count_nonzero(work_m > 0))
    if valid_area < 500:
        return img_bgr

    # Dùng Closing xóa nét chữ mảnh để lộ nguyên vùng giấy sáng, tách biệt khỏi bàn phím/mặt bàn tối
    bg_only = cv2.morphologyEx(work_g, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    paper_thresh = max(92.0, p85 * 0.64)
    paper_mask = ((bg_only >= paper_thresh) & (work_m > 0)).astype(np.uint8) * 255

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(paper_mask, connectivity=8)
    xs1, ys1, xs2, ys2 = [], [], [], []
    for lbl in range(1, num_labels):
        area = float(stats[lbl, cv2.CC_STAT_AREA])
        if area >= valid_area * 0.025:
            x = int(stats[lbl, cv2.CC_STAT_LEFT])
            y = int(stats[lbl, cv2.CC_STAT_TOP])
            bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
            bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
            xs1.append(x)
            ys1.append(y)
            xs2.append(x + bw)
            ys2.append(y + bh)

    if not xs1:
        return img_bgr

    x1 = int(min(xs1) / scale)
    y1 = int(min(ys1) / scale)
    x2 = int(max(xs2) / scale)
    y2 = int(max(ys2) / scale)

    # Thêm lề an toàn 2% để không bao giờ cắt phạm chữ ở mép giấy
    pad_x = int(w * 0.02)
    pad_y = int(h * 0.02)
    x1 = max(0, x1 - pad_x)
    y1 = max(0, y1 - pad_y)
    x2 = min(w, x2 + pad_x)
    y2 = min(h, y2 + pad_y)

    crop_area = float((x2 - x1) * (y2 - y1))
    total_area = float(w * h)
    if crop_area < total_area * 0.18 or crop_area > total_area * 0.93:
        return img_bgr

    return img_bgr[y1:y2, x1:x2]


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


def _mask_dark_photo_regions(gray: np.ndarray) -> np.ndarray:
    """
    Chỉ che khối hình ảnh minh họa / bàn phím thực sự tối đặc bằng Morphological Closing
    (bảo toàn 100% văn bản trên giấy dù bị bóng đổ).
    """
    h, w = gray.shape[:2]
    non_pad = gray[gray < 250]
    if non_pad.size < 1000:
        return gray

    paper_val = float(np.percentile(non_pad, 85))
    if paper_val < 115.0:
        return gray

    work = gray
    if max(h, w) > 900:
        scale = 900.0 / float(max(h, w))
        work = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    wh, ww = work.shape[:2]
    valid_area = float(np.count_nonzero(work < 250))
    if valid_area < 500:
        return gray

    close_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    bg_only = cv2.morphologyEx(work, cv2.MORPH_CLOSE, close_k)
    bg_smooth = cv2.blur(bg_only, (21, 21))

    thresh_dark = min(108.0, paper_val * 0.56)
    dark_mask = ((bg_smooth < thresh_dark) & (work < 250)).astype(np.uint8) * 255

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(dark_mask, connectivity=8)
    keep_mask = np.zeros_like(dark_mask)
    masked_area = 0.0

    for lbl in range(1, num_labels):
        area = float(stats[lbl, cv2.CC_STAT_AREA])
        bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        if area >= valid_area * 0.04 and bw >= int(ww * 0.15) and bh >= int(wh * 0.12):
            comp = labels == lbl
            bright_ratio = float(np.count_nonzero(work[comp] > paper_val * 0.76)) / max(area, 1.0)
            if bright_ratio > 0.25:
                continue
            keep_mask[comp] = 255
            masked_area += area

    if masked_area <= 0.0 or masked_area > valid_area * 0.72:
        return gray

    keep_mask = cv2.erode(keep_mask, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)))
    full_mask = cv2.resize(keep_mask, (w, h), interpolation=cv2.INTER_NEAREST)

    out = gray.copy()
    out[full_mask > 0] = int(min(255, paper_val))
    return out


def _enhance_for_tesseract(img_bgr: np.ndarray, target_max: int = 2400, mask_photos: bool = True) -> np.ndarray:
    """
    Làm trắng nền giấy sạch mượt không khuếch đại hạt nhiễu,
    giữ nguyên nét anti-aliased và dấu tiếng Việt cho bộ máy LSTM của Tesseract.
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    if mask_photos:
        gray = _mask_dark_photo_regions(gray)

    h, w = gray.shape[:2]
    if max(h, w) < target_max:
        scale = target_max / float(max(h, w))
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    elif max(h, w) > target_max:
        scale = target_max / float(max(h, w))
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    # Khử nhiễu hạt camera cực nhẹ trước khi chuẩn hóa nền
    denoised = cv2.GaussianBlur(gray, (3, 3), 0.5)

    # Ước lượng nền sáng mượt để khử bóng đổ mà không sinh viền giả
    dilated_bg = cv2.dilate(denoised, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
    bg = cv2.GaussianBlur(dilated_bg, (61, 61), 0)
    norm = cv2.divide(denoised, np.maximum(bg, 1), scale=255)

    # Kéo tương phản mượt để giấy trắng tinh và mực chữ đen rõ, giữ đủ dấu hỏi/ngã/nặng
    norm = np.clip((norm.astype(np.float32) - 22.0) * (255.0 / 222.0), 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(norm, (0, 0), 0.8)
    sharp = cv2.addWeighted(norm, 1.15, blur, -0.15, 0)
    return sharp


def _is_garbage_ocr_token(tok: str) -> bool:
    """Phát hiện từ rác thực sự do nhiễu ảnh (hỗ trợ đầy đủ Unicode tiếng Việt)."""
    t = unicodedata.normalize("NFC", str(tok)).strip()
    if not t:
        return True
    if any(ch not in _VALID_VN_CHARS for ch in t):
        return True

    core = _TRIM_PUNCT_RE.sub("", t)
    if not core:
        return True
    if core.upper() in _KNOWN_UPPER_ACRONYMS:
        return False
    if re.fullmatch(r"\d+(?:[.,:/-]\d+)*", core):
        return False
    if len(core) == 1:
        return core.lower() not in {"ở", "ý", "á", "à", "ô", "a", "b", "c"}

    if _MIXED_CASE_RE.search(core):
        if core[0].islower() or len(core) <= 5:
            return True

    if core.isupper() and len(core) >= 2:
        return True

    if re.search(rf"[{VN_UPPER}{VN_LOWER}]", core) and re.search(r"\d", core):
        if not re.fullmatch(r"(?:\d+m|\d+x\d+m|s\d+|sb\d+|sm\d+|b\d+(?:b\d+)?|u\d{2}|cr7|f1)", core, re.IGNORECASE):
            return True

    if _VN_ACCENT_RE.search(core):
        no_acc = _strip_accents(core)
        if len(core) > 8 or len(re.findall(r"[aeiouy]+", no_acc)) != 1:
            return True
    return False


def _score_readability(gray_img: np.ndarray) -> tuple[float, int, float]:
    """Chấm điểm khả năng đọc hiểu văn bản để nhận diện đúng chiều chữ (0°, 180°, lật gương, 90°)."""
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

        clean = _TRIM_PUNCT_RE.sub("", word)
        if len(clean) < 2:
            continue

        confs.append(conf)
        if conf >= 40 and not _is_garbage_ocr_token(word):
            valid_words += 1
            if _strip_accents(clean) in _ORIENTATION_VOCAB:
                known_hits += 1
        elif conf < 28 or _is_garbage_ocr_token(word):
            garbage += 1

    avg_conf = (sum(confs) / len(confs)) if confs else 0.0
    score = (known_hits * 28.0) + (valid_words * 3.5) + (avg_conf * 0.6) - (garbage * 2.0)
    return score, known_hits, avg_conf


def _detect_and_fix_flip_and_rotation(img_bgr: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Tự động phát hiện và hiệu chỉnh ảnh lật ngược qua gương, xoay 180°, hoặc xoay ngang 90°/270°."""
    probe = _enhance_for_tesseract(img_bgr, target_max=950, mask_photos=True)

    s0, k0, c0 = _score_readability(probe)
    if k0 >= 5 and c0 >= 58.0 and s0 >= 170.0:
        return img_bgr, []

    candidates = [
        ("normal", s0, k0, c0),
        ("rot180", *_score_readability(cv2.rotate(probe, cv2.ROTATE_180))),
        ("mirror_h", *_score_readability(cv2.flip(probe, 1))),
        ("mirror_v", *_score_readability(cv2.flip(probe, 0))),
    ]
    best = max(candidates, key=lambda x: x[1])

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
    if mode == "normal" or best[1] < s0 + 18.0 or best[2] < 3 or best[2] < k0 + 2:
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
    Pipeline hiệu chỉnh hình học:
    1) Kéo phẳng góc xéo -> 2) Căn thẳng góc nghiêng -> 3) Cắt gọn vùng giấy báo khỏi nền tối -> 4) Chống lật gương & xoay 180°.
    """
    img_bgr = _resize_if_large(_read_image_bgr(image_path))
    notes = []
    total_angle = 0.0
    valid_mask = np.full(img_bgr.shape[:2], 255, dtype=np.uint8)

    img_bgr, did_unwrap = _try_perspective_unwrap(img_bgr)
    if did_unwrap:
        notes.append("Kéo phẳng góc máy xéo")
        valid_mask = np.full(img_bgr.shape[:2], 255, dtype=np.uint8)

    fine_angle = _estimate_skew_angle(img_bgr)
    if abs(fine_angle) >= 1.2:
        img_bgr, valid_mask = _rotate_image_bound_with_mask(img_bgr, fine_angle)
        total_angle += fine_angle
        notes.append(f"Căn thẳng góc nghiêng ({fine_angle:+.1f}°)")

    # Cắt bỏ nền bàn phím/bàn tối và khoảng trắng dư để phóng nét tối đa nội dung bài báo
    before_shape = img_bgr.shape[:2]
    img_bgr = _crop_to_paper_region(img_bgr, valid_mask)
    if img_bgr.shape[:2] != before_shape:
        notes.append("Cắt gọn khung trang báo")

    img_bgr, flip_notes = _detect_and_fix_flip_and_rotation(img_bgr)
    notes.extend(flip_notes)

    if flip_notes:
        re_angle = _estimate_skew_angle(img_bgr)
        if abs(re_angle) >= 1.5:
            img_bgr, valid_mask = _rotate_image_bound_with_mask(img_bgr, re_angle)
            img_bgr = _crop_to_paper_region(img_bgr, valid_mask)
            total_angle += re_angle

    return img_bgr, total_angle, notes


def auto_deskew_image(image_path: str) -> tuple[np.ndarray, float]:
    img_bgr, angle, _ = auto_correct_image(image_path)
    return img_bgr, angle


def _run_tesseract_pass(deskewed_bgr: np.ndarray, mask_photos: bool = True, psm: int = 6) -> tuple[str, int]:
    """Chạy 1 lượt Tesseract, bảo toàn đầy đủ dòng bài báo thật và lọc bỏ dòng nhiễu rác."""
    enhanced = _enhance_for_tesseract(deskewed_bgr, target_max=2400, mask_photos=mask_photos)
    pil_img = Image.fromarray(enhanced)

    data = pytesseract.image_to_data(
        pil_img,
        lang="vie+eng",
        config=f"--oem 1 --psm {psm}",
        output_type=pytesseract.Output.DICT,
    )

    line_groups = {}
    n_items = len(data.get("text", []))
    for i in range(n_items):
        word = str(data["text"][i]).strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except Exception:
            conf = -1.0
        if conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        line_groups.setdefault(key, []).append((word, conf))

    clean_lines = []
    valid_word_total = 0

    for key in sorted(line_groups.keys()):
        items = line_groups[key]
        kept = [(w, c) for w, c in items if not (c < 22 and _is_garbage_ocr_token(w))]
        if not kept:
            continue

        words = [w for w, _ in kept]
        confs = [c for _, c in kept]
        avg_conf = sum(confs) / len(confs)
        valid_words_in_line = [w for w in words if not _is_garbage_ocr_token(w)]
        junk_ratio = 1.0 - (len(valid_words_in_line) / max(len(words), 1))

        line_str = " ".join(words)
        if sum(ch.isalpha() for ch in line_str) < 3:
            continue

        if avg_conf < 28 and junk_ratio >= 0.45:
            continue
        if len(words) >= 4 and junk_ratio >= 0.50 and avg_conf < 58:
            continue
        if len(valid_words_in_line) == 0:
            continue

        polished = [w for w, c in kept if not (c < 40 and _is_garbage_ocr_token(w))]
        if polished:
            clean_lines.append(" ".join(polished))
            valid_word_total += len([w for w in polished if not _is_garbage_ocr_token(w)])

    return "\n".join(clean_lines), valid_word_total


def _score_extracted_text(text: str) -> tuple[int, int]:
    """Đánh giá chất lượng văn bản OCR: (số từ thuộc từ vựng tiếng Việt, tổng số từ hợp lệ)."""
    if not text or not text.strip():
        return 0, 0
    known_hits = 0
    valid_words = 0
    for tok in text.split():
        clean = _TRIM_PUNCT_RE.sub("", tok)
        if len(clean) < 2:
            continue
        if not _is_garbage_ocr_token(tok):
            valid_words += 1
            if _strip_accents(clean) in _ORIENTATION_VOCAB:
                known_hits += 1
    return known_hits, valid_words


def ocr_tesseract(image_path: str, precorrected_bgr: np.ndarray = None) -> str:
    """Trích xuất đầy đủ văn bản bài báo bằng Tesseract OCR kèm lượt đối chiếu dự phòng."""
    deskewed_bgr = precorrected_bgr if precorrected_bgr is not None else auto_correct_image(image_path)[0]

    best_text, best_count = _run_tesseract_pass(deskewed_bgr, mask_photos=True, psm=6)
    best_k, best_v = _score_extracted_text(best_text)

    if best_count < 25 or best_k < 3:
        t2, c2 = _run_tesseract_pass(deskewed_bgr, mask_photos=False, psm=6)
        k2, v2 = _score_extracted_text(t2)
        if (k2, v2, c2) > (best_k, best_v, best_count):
            best_text, best_count, best_k, best_v = t2, c2, k2, v2

    if best_count < 20 or best_k < 3:
        t3, c3 = _run_tesseract_pass(deskewed_bgr, mask_photos=True, psm=3)
        k3, v3 = _score_extracted_text(t3)
        if (k3, v3, c3) > (best_k, best_v, best_count):
            best_text, best_count, best_k, best_v = t3, c3, k3, v3

    # Dự phòng cho ảnh có hình minh họa quá lớn: thử đọc trên ảnh gốc với psm=11 (văn bản rải rác) và psm=6
    if best_k < 3 or best_v < 8:
        raw_bgr = _resize_if_large(_read_image_bgr(image_path))
        for psm_try in (11, 6):
            tr, cr = _run_tesseract_pass(raw_bgr, mask_photos=False, psm=psm_try)
            kr, vr = _score_extracted_text(tr)
            if (kr, vr, cr) > (best_k, best_v, best_count):
                best_text, best_count, best_k, best_v = tr, cr, kr, vr

    if best_text.strip():
        return best_text

    enhanced = _enhance_for_tesseract(deskewed_bgr, target_max=2400, mask_photos=False)
    raw = pytesseract.image_to_string(Image.fromarray(enhanced), lang="vie+eng", config="--oem 1 --psm 6")
    return "\n".join(" ".join(l.split()) for l in raw.splitlines() if l.strip())


def _run_easyocr_on_array(img_bgr: np.ndarray) -> str:
    """Chạy EasyOCR trên 1 mảng ảnh BGR, lọc nhiễu và sắp xếp dòng theo tọa độ."""
    reader = get_easyocr_reader()
    results = reader.readtext(img_bgr, detail=1)
    if not results:
        return ""

    items = []
    for bbox, txt, conf in results:
        txt_clean = " ".join(str(txt).split())
        if not txt_clean or float(conf) < 0.22:
            continue
        words = txt_clean.split()
        junk_ratio = sum(1 for w in words if _is_garbage_ocr_token(w)) / max(len(words), 1)
        if float(conf) < 0.48 and junk_ratio >= 0.55:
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


def ocr_easyocr(image_path: str, precorrected_bgr: np.ndarray = None) -> str:
    """Trích xuất văn bản bằng EasyOCR, lọc hộp nhiễu và có lượt dự phòng đọc ảnh gốc nếu kết quả quá ít chữ."""
    deskewed_bgr = precorrected_bgr if precorrected_bgr is not None else auto_correct_image(image_path)[0]
    text = _run_easyocr_on_array(deskewed_bgr)

    k_main, v_main = _score_extracted_text(text)
    if k_main < 3 or v_main < 8:
        raw_bgr = _resize_if_large(_read_image_bgr(image_path))
        raw_text = _run_easyocr_on_array(raw_bgr)
        k_raw, v_raw = _score_extracted_text(raw_text)
        if (k_raw, v_raw) > (k_main, v_main):
            return raw_text

    return text