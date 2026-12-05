import os
from concurrent.futures import ThreadPoolExecutor
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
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
    "thu", "sau", "bay", "chu", "nhat", "tac", "gia", "cau", "long", "bo",
    "phut", "hiep", "san", "dieu", "khien", "nhieu", "hon", "vua", "ngoi",
    "gioi", "huy", "chuong", "vang", "tuoi", "tre", "thanh", "nien", "lao",
    "world", "tour", "finals", "real", "madrid", "barcelona", "atletico",
}

_KNOWN_UPPER_ACRONYMS = {
    "HCV", "HCB", "HCĐ", "HCD", "HLV", "AVC", "ASEAN", "SEA", "BTC", "USD",
    "FPF", "RDFPF", "VĐV", "VDV", "CR7", "UEFA", "FIFA", "AFC", "NBA", "ATP",
    "WTA", "VTV", "VOV", "VN", "TP", "HCM", "CLB", "ASIAD", "AM", "PM",
    "S4", "S6", "SB3", "SB5", "SM6", "B1", "B2B3", "U23", "U19", "U20", "F1",
}


def get_easyocr_reader():
    """Chỉ nạp EasyOCR khi cần, cấu hình luồng CPU tối ưu cho tốc độ."""
    global _easyocr_reader
    if _easyocr_reader is None:
        try:
            import torch
            n_threads = max(1, min(os.cpu_count() or 4, 8))
            torch.set_num_threads(n_threads)
        except Exception:
            pass
        import easyocr
        _easyocr_reader = easyocr.Reader(["vi", "en"], gpu=False, verbose=False)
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
    """Xoay ảnh không bị cắt góc, trả về kèm mặt nạ phân biệt điểm ảnh thật với viền trắng padding."""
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
    """Cắt bỏ vùng nền bàn tối màu và khoảng trắng dư sau khi xoay ảnh."""
    h, w = img_bgr.shape[:2]
    if valid_mask is None:
        valid_mask = np.full((h, w), 255, dtype=np.uint8)

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    valid_pixels = gray[valid_mask > 0]
    if valid_pixels.size < 2000:
        return img_bgr

    p85 = float(np.percentile(valid_pixels, 85))
    p15 = float(np.percentile(valid_pixels, 15))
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

    valid_area = float(np.count_nonzero(work_m > 0))
    if valid_area < 500:
        return img_bgr

    bg_only = cv2.morphologyEx(work_g, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    paper_thresh = max(92.0, p85 * 0.64)
    paper_mask = ((bg_only >= paper_thresh) & (work_m > 0)).astype(np.uint8) * 255

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(paper_mask, connectivity=8)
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
    """
    Ước lượng góc nghiêng chính xác (±0.25°) dựa trên phương sai hình chiếu ngang
    kết hợp lọc Black-Hat chỉ giữ nét chữ nhỏ, không bị kéo lệch bởi viền đen mặt bàn.
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if max(h, w) > 700:
        scale = 700.0 / float(max(h, w))
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    bh_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, bh_kernel)
    _, text_mask = cv2.threshold(blackhat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(text_mask, connectivity=8)
    sh, sw = text_mask.shape[:2]
    filtered = np.zeros_like(text_mask)
    kept_area = 0
    for lbl in range(1, num_labels):
        area = stats[lbl, cv2.CC_STAT_AREA]
        bw = stats[lbl, cv2.CC_STAT_WIDTH]
        bh = stats[lbl, cv2.CC_STAT_HEIGHT]
        if 5 <= area <= 1200 and bh <= int(sh * 0.14) and bw <= int(sw * 0.25):
            filtered[labels == lbl] = 255
            kept_area += area

    if kept_area < 150:
        return 0.0

    diag = int(np.hypot(sw, sh))
    small_dim = min(280, max(120, diag // 2))
    s_scale = small_dim / float(diag)
    sw_s, sh_s = max(1, int(sw * s_scale)), max(1, int(sh * s_scale))
    small_crop = cv2.resize(filtered, (sw_s, sh_s), interpolation=cv2.INTER_AREA)

    pad_s = np.zeros((small_dim, small_dim), dtype=np.uint8)
    oy = (small_dim - sh_s) // 2
    ox = (small_dim - sw_s) // 2
    pad_s[oy:oy + sh_s, ox:ox + sw_s] = small_crop
    center_s = (small_dim / 2.0, small_dim / 2.0)

    def _proj_score(img_bin: np.ndarray, angle: float, center: tuple[float, float]) -> float:
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        rot = cv2.warpAffine(
            img_bin, M, (img_bin.shape[1], img_bin.shape[0]),
            flags=cv2.INTER_NEAREST, borderValue=0,
        )
        row_sums = np.sum(rot, axis=1, dtype=np.float64)
        diff = np.diff(row_sums)
        return float(np.sum(diff * diff))

    coarse_angles = np.arange(-87.0, 90.0, 3.0)
    coarse_scores = [_proj_score(pad_s, a, center_s) for a in coarse_angles]
    best_idx = int(np.argmax(coarse_scores))
    median_score = max(float(np.median(coarse_scores)), 1.0)

    if coarse_scores[best_idx] / median_score < 1.6:
        return 0.0
    best_coarse = float(coarse_angles[best_idx])

    fine_dim = min(480, diag)
    f_scale = fine_dim / float(diag)
    sw_f, sh_f = max(1, int(sw * f_scale)), max(1, int(sh * f_scale))
    fine_crop = cv2.resize(filtered, (sw_f, sh_f), interpolation=cv2.INTER_AREA)

    pad_f = np.zeros((fine_dim, fine_dim), dtype=np.uint8)
    oy_f = (fine_dim - sh_f) // 2
    ox_f = (fine_dim - sw_f) // 2
    pad_f[oy_f:oy_f + sh_f, ox_f:ox_f + sw_f] = fine_crop
    center_f = (fine_dim / 2.0, fine_dim / 2.0)

    fine_angles = np.arange(best_coarse - 3.0, best_coarse + 3.1, 0.5)
    best_fine = float(max(fine_angles, key=lambda a: _proj_score(pad_f, a, center_f)))

    if abs(best_fine) < 1.5:
        return 0.0
    return max(-88.0, min(88.0, best_fine))


def _mask_dark_photo_regions(gray: np.ndarray) -> np.ndarray:
    """Che khối hình minh họa/bàn phím tối đặc bằng Morphological Closing, bảo toàn văn bản trên giấy."""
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
    """Làm sạch nền giấy mượt và giữ nguyên dấu tiếng Việt cho Tesseract LSTM."""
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

    denoised = cv2.GaussianBlur(gray, (3, 3), 0.5)
    dilated_bg = cv2.dilate(denoised, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
    bg = cv2.GaussianBlur(dilated_bg, (61, 61), 0)
    norm = cv2.divide(denoised, np.maximum(bg, 1), scale=255)

    norm = np.clip((norm.astype(np.float32) - 22.0) * (255.0 / 222.0), 0, 255).astype(np.uint8)
    blur = cv2.GaussianBlur(norm, (0, 0), 0.8)
    sharp = cv2.addWeighted(norm, 1.15, blur, -0.15, 0)
    return sharp


_VN_SYLLABLE_OCR_RE = re.compile(
    r"^(?:ngh|ng|nh|ch|tr|th|ph|kh|gh|gi|qu|[bcdghklmnprstvx])?"
    r"(?:[aeiouy]{1,3})"
    r"(?:ch|ng|nh|[cmnpt])?$"
)

_VALID_FOREIGN_OCR_LOWER = {
    "pool", "cup", "league", "games", "para", "set", "euro", "usd", "world",
    "open", "master", "masters", "carom", "snooker", "billiards", "pencak",
    "silat", "karate", "judo", "taekwondo", "wushu", "vovinam", "boxing",
    "tennis", "golf", "futsal", "marathon", "pickleball", "knock", "out",
    "play", "off", "top", "live", "sport", "sports", "team", "club", "match",
    "final", "score", "point", "goal", "rank", "season", "round", "group",
    "stage", "champion", "champions", "premier", "nations", "asian", "asean",
    "sea", "olympic", "asiad", "record", "tour", "grand", "prix", "slam",
    "cushion", "kazakhstan", "indonesia", "thailand", "malaysia", "singapore",
    "philippines", "myanmar", "cambodia", "florida", "ronaldo", "messi",
    "park", "hang", "seo", "yanggu", "yangu", "covid", "gmt", "press", "images",
    "cerezo", "osaka", "muangthong", "australia", "japan", "jleague",
}


def _is_garbage_ocr_token(tok: str) -> bool:
    """Phát hiện từ rác do nhiễu/mờ ảnh (giữ nguyên tiêu đề tiếng Việt viết HOA như ĐẶNG VĂN LÂM)."""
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

    no_acc = _strip_accents(core)

    # Cho phép từ viết HOA toàn bộ nếu là tiếng Việt chuẩn (ĐẶNG, VĂN, LÂM, THAO...) hoặc từ thể thao quốc tế
    if core.isupper() and len(core) >= 2:
        if _VN_ACCENT_RE.search(core) and _VN_SYLLABLE_OCR_RE.match(no_acc):
            return False
        if len(core) >= 3 and (_VN_SYLLABLE_OCR_RE.match(no_acc) or no_acc in _VALID_FOREIGN_OCR_LOWER):
            return False
        return True

    if re.search(rf"[{VN_UPPER}{VN_LOWER}]", core) and re.search(r"\d", core):
        if not re.fullmatch(r"(?:\d+m|\d+x\d+m|s\d+|sb\d+|sm\d+|b\d+(?:b\d+)?|u\d{2}|cr7|f1)", core, re.IGNORECASE):
            return True

    if no_acc.isalpha():
        if not re.search(r"[aeiouy]", no_acc):
            return True
        if no_acc not in _VALID_FOREIGN_OCR_LOWER:
            if re.search(r"[bcdfghjklmnpqrstvwxz]{5,}", no_acc):
                return True
            if re.search(r"(?:^lh|^nch|kn$|nb$|bd$|bp$|dn$|tn$|ln$|mr$|nl$|nng|uu)", no_acc):
                return True
            if re.match(r"^I[ir]", core) and no_acc not in {"iran", "iraq"}:
                return True
            if core.islower() and not _VN_ACCENT_RE.search(core) and not _VN_SYLLABLE_OCR_RE.match(no_acc):
                return True

    if _VN_ACCENT_RE.search(core):
        if len(core) > 8 or not _VN_SYLLABLE_OCR_RE.match(no_acc):
            return True
    return False
def _score_readability(gray_img: np.ndarray, psm: int = 6) -> tuple[float, int, float]:
    """Chấm điểm khả năng đọc hiểu văn bản để nhận diện chính xác chiều xoay/lật."""
    try:
        data = pytesseract.image_to_data(
            Image.fromarray(gray_img),
            lang="vie+eng",
            config=f"--oem 1 --psm {psm}",
            output_type=pytesseract.Output.DICT,
        )
    except Exception:
        return 0.0, 0, 0.0

    confs = []
    valid_words = 0
    known_hits = 0
    vn_accent_hits = 0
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
            if conf >= 55 and _VN_ACCENT_RE.search(clean):
                vn_accent_hits += 1
        elif conf < 28 or _is_garbage_ocr_token(word):
            garbage += 1

    avg_conf = (sum(confs) / len(confs)) if confs else 0.0
    score = (
        (known_hits * 28.0)
        + (vn_accent_hits * 12.0)
        + (valid_words * 3.5)
        + (avg_conf * 0.6)
        - (garbage * 2.0)
    )
    return score, known_hits, avg_conf


def _detect_and_fix_flip_and_rotation(img_bgr: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """
    Tự động phát hiện và hiệu chỉnh đầy đủ 8 trạng thái xoay/lật:
    - 0°, 180°, lật gương ngang (mirror_h), vừa xoay 180° vừa lật gương ngang (mirror_v = flip dọc)
    - 90°, 270°, 90° + lật gương, 270° + lật gương
    (Góc nghiêng lẻ bất kỳ như 30°, 45°, 135°, 215° đã được _estimate_skew_angle đưa về nằm ngang trước đó).
    """
    # Lượt 1 (Nhanh): Ảnh đã đúng chiều và rõ chữ sẽ thoát ngay, không ảnh hưởng web cũ
    probe_fast = _enhance_for_tesseract(img_bgr, target_max=900, mask_photos=True)
    s0, k0, c0 = _score_readability(probe_fast, psm=6)
    if k0 >= 4 and c0 >= 50.0 and s0 >= 120.0:
        return img_bgr, []

    def _eval_batch(tasks: list[tuple[str, np.ndarray]], psm: int) -> list[tuple[str, float, int, float]]:
        with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as ex:
            futs = [(name, ex.submit(_score_readability, im, psm)) for name, im in tasks]
            return [(name, *f.result()) for name, f in futs]

    # Lượt 2 (Độ phân giải cao 1500px + psm 3): Đọc rõ cả chữ nhỏ trên tờ A4 khi xoay 180° / lật gương / 180°+gương
    probe = _enhance_for_tesseract(img_bgr, target_max=1500, mask_photos=True)
    horiz_tasks = [
        ("normal", probe),
        ("rot180", cv2.rotate(probe, cv2.ROTATE_180)),
        ("mirror_h", cv2.flip(probe, 1)),
        ("mirror_v", cv2.flip(probe, 0)),  # Toán học: xoay 180° + lật gương ngang == lật dọc (flip 0)
    ]
    candidates = _eval_batch(horiz_tasks, psm=3)
    base_normal = candidates[0]
    best = max(candidates, key=lambda x: x[1])

    # Dự phòng psm 6 nếu psm 3 đọc kém trên 4 chiều ngang
    if best[2] < 4 and best[1] < 110.0:
        cand_psm6 = _eval_batch(horiz_tasks, psm=6)
        best_psm6 = max(cand_psm6, key=lambda x: x[1])
        if best_psm6[1] > best[1]:
            candidates, base_normal, best = cand_psm6, cand_psm6[0], best_psm6

    # Lượt 3 (Xoay ngang 90°/270° và 90°/270° + lật gương): chỉ chạy khi cả 4 chiều ngang đều chưa đọc được
    if best[2] < 4 and best[1] < 120.0:
        p90 = cv2.rotate(probe, cv2.ROTATE_90_CLOCKWISE)
        p270 = cv2.rotate(probe, cv2.ROTATE_90_COUNTERCLOCKWISE)
        vert_tasks = [
            ("rot90", p90),
            ("rot270", p270),
            ("mirror_rot90", cv2.flip(p90, 1)),
            ("mirror_rot270", cv2.flip(p270, 1)),
        ]
        extra = _eval_batch(vert_tasks, psm=3)
        best = max(candidates + extra, key=lambda x: x[1])

    mode, best_s, best_k, _ = best
    _, s0_hi, k0_hi, _ = base_normal
    if mode == "normal" or best_s < s0_hi + 20.0 or best_k < 3 or best_k < k0_hi + 2:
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
    1) Kéo phẳng góc xéo -> 2) Căn ngang chính xác ±0.25° -> 3) Cắt gọn vùng giấy -> 4) Chống lật gương & xoay 180°.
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
    if abs(fine_angle) >= 1.5:
        img_bgr, valid_mask = _rotate_image_bound_with_mask(img_bgr, fine_angle)
        total_angle += fine_angle
        notes.append(f"Căn thẳng góc nghiêng ({fine_angle:+.1f}°)")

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
    """Chạy 1 lượt Tesseract, bảo toàn dòng bài báo thật và lọc bỏ dòng nhiễu rác."""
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
    """Đánh giá chất lượng văn bản OCR: (số từ tiếng Việt quen thuộc, tổng số từ hợp lệ)."""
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
    """Trích xuất đầy đủ văn bản bài báo bằng Tesseract OCR kèm lượt dự phòng."""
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


_TITLE_SKIP_RE = re.compile(
    r"^\s*(?:Trang\s+chủ|Sự\s+kiện|THỂ\s+THAO|Thể\s+thao|Bóng\s+đá|Q[DĐ]ND|Ảnh|Nguồn|"
    r"Tác\s+giả|LƯU\s*BÀI|CHIA\s*S[ẺE]|Thứ\s+\w+|Chủ\s+nhật|\d{1,2}[/.\-]\d{1,2})\b",
    re.IGNORECASE,
)


def _prepare_det_and_rec_images(
    img_bgr: np.ndarray, det_max: int = 960, rec_max: int = 1400
) -> tuple[np.ndarray, np.ndarray, float]:
    """
    Tách 2 ảnh tối ưu riêng cho từng pha của EasyOCR:
    - det_bgr (mặc định <= 960px): dò khung chữ nhanh.
    - rec_gray (mặc định <= 1400px): giữ nét dấu tiếng Việt khi nhận dạng.
    """
    orig_h, orig_w = img_bgr.shape[:2]
    longest = max(orig_h, orig_w)

    if longest > det_max:
        det_scale = float(det_max) / float(longest)
        det_bgr = cv2.resize(img_bgr, (int(orig_w * det_scale), int(orig_h * det_scale)), interpolation=cv2.INTER_AREA)
    else:
        det_scale = 1.0
        det_bgr = img_bgr

    if longest > rec_max:
        r_scale = float(rec_max) / float(longest)
        rec_bgr = cv2.resize(img_bgr, (int(orig_w * r_scale), int(orig_h * r_scale)), interpolation=cv2.INTER_AREA)
    elif longest < 1050:
        r_scale = min(1.65, 1250.0 / float(max(longest, 1)))
        rec_bgr = cv2.resize(img_bgr, (int(orig_w * r_scale), int(orig_h * r_scale)), interpolation=cv2.INTER_CUBIC)
        blur = cv2.GaussianBlur(rec_bgr, (0, 0), 0.9)
        rec_bgr = cv2.addWeighted(rec_bgr, 1.25, blur, -0.25, 0)
    else:
        rec_bgr = img_bgr

    rec_gray = cv2.cvtColor(rec_bgr, cv2.COLOR_BGR2GRAY)
    return det_bgr, rec_gray, det_scale

def _filter_and_scale_detected_boxes(
    h_boxes: list,
    f_boxes: list,
    det_shape: tuple[int, int],
    rec_shape: tuple[int, int],
    det_scale: float,
    max_boxes: int = 60,
    drop_small_boxes: bool = True,
) -> tuple[list, list]:
    """
    Loại bỏ khung chữ siêu nhỏ bị nhòe (< 10.8px trên ảnh gốc) và giới hạn số khung trước khi chạy CRNN.
    - Trên ảnh báo thường (<= 45 dòng rõ chữ): giữ nguyên 100% khung chữ.
    - Trên ảnh tạp chí chữ dày mờ (như Đặng Văn Lâm): bỏ ~150 khung li ti không đọc được -> tăng tốc 5-8x và chặn sạch chữ bịa.
    """
    det_h, det_w = det_shape
    rec_h, rec_w = rec_shape
    sx = rec_w / float(max(det_w, 1))
    sy = rec_h / float(max(det_h, 1))

    clean_h = []
    for b in (h_boxes or []):
        if len(b) < 4:
            continue
        x1, x2, y1, y2 = int(b[0]), int(b[1]), int(b[2]), int(b[3])
        bw, bh = x2 - x1, y2 - y1
        if bw < 8 or bh < 6:
            continue
        orig_bh = bh / max(det_scale, 1e-6)
        clean_h.append((x1, x2, y1, y2, bh, orig_bh))

    if clean_h:
        max_orig_h = max(x[5] for x in clean_h)
        tall_count = sum(1 for x in clean_h if x[5] >= 12.0)

        # Nếu là trang tạp chí/báo dày đặc có chữ tiêu đề/dẫn nhập rõ (>=12px) xen chữ thân bài siêu mờ (<10.8px)
        if drop_small_boxes and tall_count >= 4 and len(clean_h) > 55:
            clean_h = [x for x in clean_h if x[5] >= 10.8]

        # Giới hạn ngân sách khung chữ để CRNN luôn chạy xong dưới ~1.8s trên CPU
        if len(clean_h) > max_boxes:
            med_h = float(np.median([x[4] for x in clean_h]))
            headlines = [x for x in clean_h if x[4] >= max(med_h * 1.30, 18)]
            headline_set = set(headlines)
            others = [x for x in clean_h if x not in headline_set]
            # Ưu tiên các khung chữ rõ hơn và nằm ở nửa trên trang (sapo / đoạn mở đầu)
            others.sort(key=lambda x: (0 if x[5] >= 12.5 else 1, x[2]))
            clean_h = headlines + others[: max(0, max_boxes - len(headlines))]

    scaled_h = []
    for x1, x2, y1, y2, _, _ in clean_h:
        nx1 = max(0, int(round(x1 * sx)) - 2)
        nx2 = min(rec_w, int(round(x2 * sx)) + 2)
        ny1 = max(0, int(round(y1 * sy)) - 1)
        ny2 = min(rec_h, int(round(y2 * sy)) + 1)
        if nx2 > nx1 + 2 and ny2 > ny1 + 2:
            scaled_h.append([nx1, nx2, ny1, ny2])

    scaled_f = []
    for poly in (f_boxes or [])[:12]:
        try:
            ys = [p[1] for p in poly]
            if drop_small_boxes and (max(ys) - min(ys)) / max(det_scale, 1e-6) < 11.0 and len(scaled_h) >= 4:
                continue
            sp = [
                [
                    max(0, min(rec_w - 1, int(round(p[0] * sx)))),
                    max(0, min(rec_h - 1, int(round(p[1] * sy)))),
                ]
                for p in poly
            ]
            scaled_f.append(sp)
        except Exception:
            continue

    return scaled_h, scaled_f


def _extract_visual_title_from_segments(segments: list[dict], img_h: int) -> str:
    """
    Nhận diện tiêu đề bài báo dựa trực tiếp trên kích thước hộp chữ (bbox) và vị trí đầu trang.
    Hỗ trợ cả tiêu đề cỡ lớn nhiều màu/nhiều dòng (Đặng Văn Lâm, Quyết Chiến) lẫn tiêu đề in đậm đầu trang.
    """
    if not segments:
        return ""

    body_heights = [s["h"] for s in segments if len(s["text"].split()) >= 4]
    if not body_heights:
        body_heights = [s["h"] for s in segments]
    median_h = float(np.median(body_heights)) if body_heights else 14.0

    # 1. Ưu tiên các dòng chữ cỡ lớn (>= 1.25x cỡ thân bài) ở nửa trên ảnh
    top_large = [
        s for s in segments
        if s["y_mid"] <= img_h * 0.48
        and s["h"] >= max(median_h * 1.25, 18.0)
        and len(s["text"]) >= 4
        and not _TITLE_SKIP_RE.match(s["text"])
        and not re.fullmatch(r"[\d\s.,:/\-–]+", s["text"])
    ]
    if top_large:
        top_large.sort(key=lambda s: (s["y_mid"], s["x_min"]))
        clusters = [[top_large[0]]]
        for seg in top_large[1:]:
            prev = clusters[-1][-1]
            v_gap = seg["y_min"] - prev["y_max"]
            if v_gap <= max(prev["h"], seg["h"]) * 1.5:
                clusters[-1].append(seg)
            else:
                clusters.append([seg])

        best_cluster = max(
            clusters,
            key=lambda cl: (sum(s["h"] * len(s["text"]) for s in cl), -cl[0]["y_mid"]),
        )
        title_text = " ".join(s["text"] for s in best_cluster).strip(" -–—|:;,")
        if 3 <= len(title_text.split()) <= 24:
            return title_text

    # 2. Dự phòng khi tiêu đề cùng cỡ chữ thân bài (chỉ in đậm ở dòng đầu)
    for seg in sorted(segments, key=lambda s: (s["y_mid"], s["x_min"])):
        if seg["y_mid"] > img_h * 0.28:
            break
        txt = seg["text"].strip(" -–—|:;,")
        words = txt.split()
        if (
            5 <= len(words) <= 22
            and not txt.endswith(".")
            and not txt.startswith(("(", '"', "“"))
            and not _TITLE_SKIP_RE.match(txt)
            and not re.match(r"^(?:Vận\s+động\s+viên|Ảnh|Nguồn)\b", txt, re.IGNORECASE)
        ):
            return txt

    return ""


def _order_segments_column_aware(segments: list[dict], img_w: int, img_h: int) -> list[dict]:
    """
    Sắp xếp các dòng văn bản thông minh:
    - Luôn ghim toàn bộ dòng tiêu đề cỡ lớn ở đầu trang theo đúng thứ tự từ trên xuống dưới (không bị đảo dòng).
    - Nếu thân bài chia nhiều cột: đọc lần lượt từng cột từ trái sang phải.
    """
    if len(segments) < 6:
        return sorted(segments, key=lambda s: (s["y_mid"], s["x_min"]))

    median_h = float(np.median([s["h"] for s in segments]))
    top_headlines = [
        s for s in segments
        if s["y_mid"] <= img_h * 0.44 and s["h"] >= max(median_h * 1.30, 22.0)
    ]
    headline_ids = {id(s) for s in top_headlines}
    top_headlines.sort(key=lambda s: (s["y_mid"], s["x_min"]))

    rest = [s for s in segments if id(s) not in headline_ids]
    if len(rest) < 6:
        return top_headlines + sorted(rest, key=lambda s: (s["y_mid"], s["x_min"]))

    narrow = [s for s in rest if (s["x_max"] - s["x_min"]) < img_w * 0.46]
    if len(narrow) < max(5, int(len(rest) * 0.45)):
        return top_headlines + sorted(rest, key=lambda s: (s["y_mid"], s["x_min"]))

    parallel_pairs = 0
    for i, a in enumerate(narrow):
        for b in narrow[i + 1:]:
            if abs(a["y_mid"] - b["y_mid"]) <= max(a["h"], b["h"]) * 1.2:
                gap = max(b["x_min"] - a["x_max"], a["x_min"] - b["x_max"])
                if gap >= img_w * 0.03:
                    parallel_pairs += 1
                    break
    if parallel_pairs < 3:
        return top_headlines + sorted(rest, key=lambda s: (s["y_mid"], s["x_min"]))

    wide_rest = sorted(
        [s for s in rest if (s["x_max"] - s["x_min"]) >= img_w * 0.46],
        key=lambda s: (s["y_mid"], s["x_min"]),
    )

    narrow_sorted_x = sorted(narrow, key=lambda s: s["x_min"])
    col_clusters = [[narrow_sorted_x[0]]]
    col_anchors = [narrow_sorted_x[0]["x_min"]]
    for seg in narrow_sorted_x[1:]:
        placed = False
        for idx, anchor in enumerate(col_anchors):
            if abs(seg["x_min"] - anchor) <= img_w * 0.14:
                col_clusters[idx].append(seg)
                col_anchors[idx] = sum(x["x_min"] for x in col_clusters[idx]) / len(col_clusters[idx])
                placed = True
                break
        if not placed:
            col_clusters.append([seg])
            col_anchors.append(seg["x_min"])

    ordered = list(top_headlines) + list(wide_rest)
    for col_idx in sorted(range(len(col_clusters)), key=lambda idx: col_anchors[idx]):
        ordered.extend(sorted(col_clusters[col_idx], key=lambda s: (s["y_mid"], s["x_min"])))
    return ordered


def _run_easyocr_on_array_with_title(
    img_bgr: np.ndarray,
    det_max: int = 960,
    rec_max: int = 1400,
    max_boxes: int = 60,
    drop_small_boxes: bool = True,
    relaxed: bool = False,
) -> tuple[str, str]:
    """
    Chạy EasyOCR 2 pha (Dò nhanh <=960px -> Lọc bỏ khung chữ mờ <11px -> Nhận dạng sắc nét <=1400px),
    chống trộn chữ cỡ lớn với cột bên cạnh và trích tiêu đề ẩn theo kích thước hộp chữ.
    """
    det_bgr, rec_gray, det_scale = _prepare_det_and_rec_images(img_bgr, det_max=det_max, rec_max=rec_max)
    img_h, img_w = rec_gray.shape[:2]
    reader = get_easyocr_reader()

    try:
        if relaxed:
            det_h_list, det_f_list = reader.detect(
                det_bgr,
                canvas_size=det_max,
                mag_ratio=1.2,
                text_threshold=0.55,
                low_text=0.30,
            )
        else:
            det_h_list, det_f_list = reader.detect(
                det_bgr,
                canvas_size=det_max,
                mag_ratio=1.0,
            )
        raw_h = det_h_list[0] if det_h_list else []
        raw_f = det_f_list[0] if det_f_list else []
        if not raw_h and not raw_f:
            return "", ""

        scaled_h, scaled_f = _filter_and_scale_detected_boxes(
            raw_h,
            raw_f,
            det_bgr.shape[:2],
            rec_gray.shape[:2],
            det_scale,
            max_boxes=max_boxes,
            drop_small_boxes=drop_small_boxes,
        )
        if not scaled_h and not scaled_f:
            return "", ""

        results = reader.recognize(
            rec_gray,
            horizontal_list=scaled_h,
            free_list=scaled_f,
            detail=1,
            batch_size=24,
        )
    except Exception:
        img_h, img_w = det_bgr.shape[:2]
        results = reader.readtext(
            det_bgr,
            detail=1,
            batch_size=16,
            canvas_size=det_max,
            mag_ratio=1.0,
        )

    if not results:
        return "", ""

    raw_heights = [
        (max(p[1] for p in bbox) - min(p[1] for p in bbox))
        for bbox, txt, conf in results
        if str(txt).strip() and float(conf) >= 0.25
    ]
    median_h = float(np.median(raw_heights)) if raw_heights else 14.0

    items = []
    for bbox, txt, conf in results:
        txt_clean = " ".join(str(txt).split())
        if not txt_clean:
            continue
        c = float(conf)
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        box_h = max(ys) - min(ys)
        is_large_headline = (box_h >= max(median_h * 1.35, 22.0))

        # Chặn hộp chữ mờ độ tin cậy thấp để không bịa tên/ký tự rác
       # Chặn hộp chữ mờ độ tin cậy thấp để không bịa tên/ký tự rác
        if relaxed:
            min_conf = 0.16 if is_large_headline else 0.20
        else:
            min_conf = 0.22 if is_large_headline else 0.38
        if c < min_conf:
            continue

        words = txt_clean.split()
        valid_words = [w for w in words if not _is_garbage_ocr_token(w)]
        junk_ratio = 1.0 - (len(valid_words) / max(len(words), 1))

        if relaxed:
            if not is_large_headline and c < 0.35 and (junk_ratio >= 0.65 or not valid_words):
                continue
        else:
            if not is_large_headline and c < 0.62 and (junk_ratio >= 0.40 or not valid_words):
                continue
        if is_large_headline and not valid_words:
            continue

        kept_text = " ".join(valid_words) if (c < 0.65 and valid_words and junk_ratio > 0) else txt_clean
        if sum(ch.isalpha() for ch in kept_text) < 2 and not re.search(r"\d", kept_text):
            continue

        items.append({
            "text": kept_text,
            "x_min": float(min(xs)),
            "x_max": float(max(xs)),
            "y_min": float(min(ys)),
            "y_max": float(max(ys)),
            "y_mid": float((min(ys) + max(ys)) / 2.0),
            "h": float(box_h),
            "conf": c,
        })

    if not items:
        return "", ""

    items.sort(key=lambda d: (d["y_mid"], d["x_min"]))

    # Gom dòng theo tọa độ Y + độ tương đồng cỡ chữ (chống trộn tiêu đề cỡ lớn với chữ nhỏ cột bên cạnh)
    lines = []
    for item in items:
        placed = False
        for line in lines:
            avg_y = sum(x["y_mid"] for x in line) / len(line)
            avg_h = sum(x["h"] for x in line) / len(line)
            min_h = min(avg_h, item["h"])
            max_h = max(avg_h, item["h"])
            if (max_h / max(min_h, 1.0)) > 1.70:
                continue
            if abs(item["y_mid"] - avg_y) <= max(min_h * 0.60, 7.0):
                line_right = max(x["x_max"] for x in line)
                line_left = min(x["x_min"] for x in line)
                h_gap = max(item["x_min"] - line_right, line_left - item["x_max"])
                if h_gap <= max(min_h * 2.5, 22.0):
                    line.append(item)
                    placed = True
                    break
        if not placed:
            lines.append([item])

    segments = []
    for line in lines:
        line.sort(key=lambda d: d["x_min"])
        segments.append({
            "text": " ".join(d["text"] for d in line),
            "x_min": min(d["x_min"] for d in line),
            "x_max": max(d["x_max"] for d in line),
            "y_min": min(d["y_min"] for d in line),
            "y_max": max(d["y_max"] for d in line),
            "y_mid": sum(d["y_mid"] for d in line) / len(line),
            "h": max(d["h"] for d in line),
        })

    visual_title = _extract_visual_title_from_segments(segments, img_h)
    ordered_segments = _order_segments_column_aware(segments, img_w, img_h)
    output_text = "\n".join(s["text"] for s in ordered_segments)
    return output_text, visual_title
def _run_easyocr_on_array(img_bgr: np.ndarray) -> str:
    text, _ = _run_easyocr_on_array_with_title(img_bgr)
    return text


def ocr_easyocr_with_title(
    image_path: str, precorrected_bgr: np.ndarray = None, was_transformed: bool = False
) -> tuple[str, str]:
    """Trích xuất văn bản + tiêu đề bằng EasyOCR (có lượt dự phòng nới lọc cho ảnh chụp giấy A4 chữ nhỏ)."""
    if precorrected_bgr is None:
        deskewed_bgr, _, notes = auto_correct_image(image_path)
        was_transformed = bool(notes)
    else:
        deskewed_bgr = precorrected_bgr

    text, visual_title = _run_easyocr_on_array_with_title(deskewed_bgr)
    k_main, v_main = _score_extracted_text(text)

    # Phân biệt ảnh chụp giấy (kể cả khi có viền trắng padding do xoay ~45°) với ảnh chụp màn hình web
    gray_check = cv2.cvtColor(deskewed_bgr, cv2.COLOR_BGR2GRAY)
    pure_white_ratio = float(np.mean(gray_check >= 254))
    if pure_white_ratio >= 0.50:
        is_camera_photo = False
    else:
        non_pad = gray_check[gray_check < 254]
        p85_gray = float(np.percentile(non_pad, 85)) if non_pad.size > 1000 else 255.0
        is_camera_photo = p85_gray < 235.0

    # Chỉ chạy Lượt 2 nới lọc + phóng nét khi Lượt 1 đọc sót rõ rệt
    if (k_main < 3 or v_main < 12) or (is_camera_photo and (k_main < 8 or v_main < 28)):
        enh_text, enh_title = _run_easyocr_on_array_with_title(
            deskewed_bgr,
            det_max=1280,
            rec_max=1500,
            max_boxes=110,
            drop_small_boxes=False,
            relaxed=True,
    )
        k_enh, v_enh = _score_extracted_text(enh_text)
        enh_ratio = k_enh / max(v_enh, 1)
        # Chỉ nhận Lượt 2 khi Lượt 1 thực sự đọc sót nặng (cứu thêm >= 1.8x số từ và +25 từ hợp lệ)
        if (
            (k_main < 3 and k_enh >= k_main + 3)
            or (k_enh >= k_main + 8 and v_enh >= max(v_main + 25, int(v_main * 1.8)) and enh_ratio >= 0.12)
        ):
            text, visual_title = enh_text, (enh_title or visual_title)
            k_main, v_main = k_enh, v_enh

    # Giữ nguyên lượt dự phòng đọc ảnh gốc nếu sau cả 2 lượt vẫn quá ít chữ
    if (not was_transformed) and (k_main < 3 or v_main < 8):
        raw_bgr = _resize_if_large(_read_image_bgr(image_path))
        raw_text, raw_title = _run_easyocr_on_array_with_title(raw_bgr)
        k_raw, v_raw = _score_extracted_text(raw_text)
        if (k_raw, v_raw) > (k_main, v_main):
            return raw_text, raw_title

    return text, visual_title

def ocr_easyocr(image_path: str, precorrected_bgr: np.ndarray = None) -> str:
    """Giữ nguyên hàm cũ (tương thích 100% với eval_ocr.py và các script đánh giá)."""
    text, _ = ocr_easyocr_with_title(image_path, precorrected_bgr=precorrected_bgr)
    return text