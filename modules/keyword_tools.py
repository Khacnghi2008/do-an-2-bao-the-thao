import re
import html
import urllib.request
import unicodedata
import yake

# Khai báo tường minh chữ hoa và chữ thường tiếng Việt
VN_UPPER = "A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
VN_LOWER = "a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
VN_WORD_CHARS = VN_UPPER + VN_LOWER + "0-9"

TRIM_PUNCT_RE = re.compile(rf"^[^{VN_WORD_CHARS}]+|[^{VN_WORD_CHARS}]+$")
MIXED_CASE_RE = re.compile(rf"[{VN_LOWER}][{VN_UPPER}]")
TITLE_CASE_NAME_WORD_RE = re.compile(rf"^[{VN_UPPER}][{VN_LOWER}]+$")
CAP_WORD_PAT = rf"[{VN_UPPER}][{VN_LOWER}]+"

VN_ACCENTED_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]"
)

VALID_VN_ALPHABET = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/-–:"
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)

KNOWN_SPORTS_ACRONYMS = {
    "HCV", "HCB", "HCĐ", "HCD", "HLV", "AVC", "ASEAN", "SEA", "BTC", "USD",
    "FPF", "RDFPF", "VĐV", "VDV", "CR7", "UEFA", "FIFA", "AFC", "NBA", "ATP",
    "WTA", "VN", "CLB", "ASIAD", "S4", "S6", "SB3", "SB5", "SM6", "B1", "B2B3",
    "U23", "U19", "U20", "F1",
}

BOUNDARY_STOPWORDS = {
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "hai", "ba", "bốn", "người", "này", "đó", "ấy", "kia",
    "đã", "đang", "ang", "sẽ", "tại", "khi", "lúc", "từ", "đến", "trên", "dưới",
    "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên", "bởi", "để",
    "tiếp", "tục", "nhanh", "chóng", "rất", "vẫn", "còn", "côn", "con", "từng", "thậm",
    "chí", "đáng", "chú", "ý", "tạo", "ra", "lên", "xuống", "vào", "lại",
    "qua", "tới", "sang", "nhờ", "dù", "tuy", "nhiên", "sao", "nếu", "ở",
    "cùng", "không", "chỉ", "bị", "làm", "họ", "anh", "cô", "ông", "chúng",
    "ta", "mình", "hơn", "nhất", "nhiều", "ít", "mọi", "cả", "đều", "rồi",
    "thì", "mà", "hay", "hoặc", "theo", "nêu", "rõ", "rằng", "thể", "hiện",
    "vượt", "kết", "thúc", "khép", "rút", "ngắn", "bảo", "vệ", "thành",
    "công", "nỗ", "lực", "cực", "ấn", "tượng", "tuyệt", "vời", "khởi", "đầu",
    "tiếc", "chắc", "chắn", "tổng", "cộng", "đồng", "nghĩa", "tính", "thời",
    "điểm", "quan", "trọng", "cách", "biệt", "lớn", "nhỏ", "dễ", "dàng",
    "bỏ", "xa", "dự", "kiến", "diễn", "mang", "phụ", "thuộc", "quyết", "định",
    "khai", "trích", "gay", "gắt", "so", "sánh", "trường", "hợp", "chấp",
    "hành", "hiệu", "liên", "an", "ủi", "thứ", "bậc", "trung", "bình",
    "tổ", "chức", "nhân", "tố", "sự", "xuất", "sắc", "sức", "mạnh", "thế",
    "trận", "điều", "bước", "phải", "mất", "vị", "trí", "lập", "đạt", "giành",
    "sở", "hữu", "vận", "động", "viên", "tấm", "ghi", "dấu", "áp", "chót",
    "án", "đời", "lôi", "gần", "thi", "đấu", "đoàn", "hội", "khu", "khuyết",
    "tật", "peace", "live", "sports", "press", "cats", "drts", "hi", "cv", "bằng",
    "link", "nội", "dung", "dân", "trí", "tác", "giả", "ảnh", "nguồn", "bài",
    "báo", "nay", "lần", "mới", "vừa", "tự", "tin", "cao", "biến", "hóa",
    "đối", "thủ", "chính", "phần", "thưởng", "quả", "giới", "hàng", "top",
    "gồm", "đề", "cập", "phạt", "khiến", "giải", "lâu", "gow", "nit", "ngw",
    "ae", "cá", "nhân", "môn", "hạng", "thương", "tích", "ếch", "bướm"
}

VIETNAMESE_STOPWORDS = list(BOUNDARY_STOPWORDS)


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text))


def _remove_accents(text: str) -> str:
    text = _nfc(text).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


# Phiên bản không dấu của bộ từ dừng để chặn cả từ bị OCR rớt dấu (vd: 'gianh', 'dong', 'vien', 'kinh')
BOUNDARY_STOPWORDS_NORM = {_remove_accents(w).lower() for w in BOUNDARY_STOPWORDS}

SPORTS_DOMAIN_ANCHORS = {
    "bong", "chuyen", "boi", "loi", "vua", "chop", "pool",
    "cup", "league", "games", "para", "asean", "avc", "nations", "premier",
    "vo", "dich", "chung", "ket", "ban", "vong", "bang", "hcv",
    "hcb", "hcd", "huy", "chuong", "hlv", "tuyen", "kinh", "ngu",
    "billiards", "cam", "hon", "hop", "tiep", "suc", "cau", "long",
    "quan", "vot", "dien", "kazakhstan", "ronaldo", "bo", "dao", "nha",
    "campuchia", "florida", "thang", "thua", "that", "bai", "ty", "ti",
    "so", "dang", "quang", "phuc", "thu", "a", "quan", "tay", "co",
    "nam", "ngay"
}

VN_SURNAMES_NORM = {
    "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo",
    "dang", "bui", "do", "ho", "ngo", "duong", "ly", "trinh", "dao", "dinh",
    "lam", "mai", "to", "truong", "doan", "cao", "chu", "ta", "bach", "luong",
    "quach", "thai", "kieu", "nghiem", "ha", "mac", "chau", "luu", "tang",
    "vuong", "phung", "danh", "trieu", "ton", "tieu", "la", "khong", "thach",
    "son", "kim", "au", "giang", "ung", "tu", "vien", "dam",
}

# Bảng khôi phục dấu chuẩn cho các họ và tên đệm Việt Nam khi OCR làm rớt dấu
VN_SURNAME_ACCENT_FIX = {
    "nguyen": "Nguyễn", "tran": "Trần", "le": "Lê", "pham": "Phạm",
    "hoang": "Hoàng", "huynh": "Huỳnh", "vu": "Vũ", "vo": "Võ",
    "dang": "Đặng", "bui": "Bùi", "do": "Đỗ", "ho": "Hồ", "ngo": "Ngô",
    "duong": "Dương", "ly": "Lý", "trinh": "Trịnh", "dao": "Đào",
    "dinh": "Đinh", "lam": "Lâm", "truong": "Trương", "doan": "Đoàn",
    "ta": "Tạ", "luong": "Lương", "quach": "Quách", "thai": "Thái",
    "kieu": "Kiều", "nghiem": "Nghiêm", "ha": "Hà", "mac": "Mạc",
    "chau": "Châu", "luu": "Lưu", "tang": "Tăng", "vuong": "Vương",
    "phung": "Phùng", "trieu": "Triệu", "ton": "Tôn", "tieu": "Tiêu",
}

VN_MIDDLE_ACCENT_FIX = {
    "thi": "Thị", "van": "Văn", "quoc": "Quốc", "thanh": "Thành",
    "tien": "Tiến", "bich": "Bích", "ngoc": "Ngọc", "minh": "Minh",
    "my": "Mỹ", "le": "Lê", "tuan": "Tuấn", "hoang": "Hoàng",
    "quang": "Quang", "xuan": "Xuân", "duc": "Đức", "cong": "Công",
    "trung": "Trung", "huu": "Hữu", "anh": "Anh", "thu": "Thu",
    "hong": "Hồng", "kiet": "Kiệt", "dat": "Đạt", "hai": "Hải",
}

NON_ATHLETE_PROPER_NORMS = {
    "viet nam", "campuchia", "cambodia", "cambodia press", "press", "getty",
    "getty images", "reuters", "afp", "ttxvn", "kazakhstan", "han quoc",
    "trung quoc", "nhat ban", "thai lan", "indonesia", "malaysia", "singapore",
    "philippines", "myanmar", "lao", "brunei", "bo dao nha", "tay ban nha",
    "phap", "duc", "ha lan", "brazil", "argentina", "florida", "paris",
    "london", "tokyo", "seoul", "bangkok", "phnom penh", "ha noi", "tp hcm",
    "dong nam a", "chau a", "chau au", "the gioi", "my", "lien doan",
    "hoi dong", "ban nghiep du", "luat ky luat", "dai hoi", "dan tri",
    "vnexpress", "tuoi tre", "thanh nien", "vietnamnet", "lao dong",
    "tien phong", "bong da", "bong chuyen", "boi loi", "co vua", "co chop",
    "viet", "kim anh", "h long", "thu hai", "thu ba", "thu tu", "thu nam",
    "thu sau", "thu bay", "chu nhat", "btc", "ban to chuc", "usd", "euro"
}

STRICT_NON_NAME_START = {
    "trong", "tren", "duoi", "tai", "theo", "voi", "cung", "nhung", "tuy",
    "du", "neu", "khi", "luc", "sau", "truoc", "tu", "den", "day", "do",
    "nay", "cac", "mot", "hai", "ba", "bon", "nam", "nhieu", "moi", "ca",
    "ket", "khoi", "doi", "hanh", "vong", "tran", "giai", "mon", "cup",
    "tuyen", "lien", "hoi", "ban", "luat", "chu", "thu", "ngay", "thang",
    "o", "la", "co", "da", "dang", "se", "bi", "duoc", "khong", "chi", "rat",
    "qua", "kha", "vua", "van", "con", "tung", "tham", "sang", "toi", "nho",
    "vi", "boi", "de", "phuc", "gianh", "hang", "tranh", "vo", "chung",
    "quoc", "chau", "dong", "tay", "bac", "nu", "anh", "nguon", "tac",
    "link", "dan", "bao", "set", "ty", "ti", "chien", "that", "thang",
    "thua", "khu", "doan", "kinh", "ky", "cau", "sieu", "va", "cua"
}

# Chỉ cấm hư từ đứng cuối tên người (KHÔNG chặn tên người Việt như Như, Đạt, Trung, Mạnh, Công, Thành...)
HARD_NON_NAME_TAIL = {
    "va", "cua", "la", "co", "trong", "cho", "voi", "duoc", "cac", "nhung",
    "da", "dang", "se", "tai", "khi", "tu", "den", "ve", "sau", "truoc",
    "vi", "nen", "boi", "de", "khong", "bi", "nay", "do", "thi", "ma",
    "hay", "hoac", "tiep", "tuc", "rat", "van", "con", "qua", "toi", "sang",
    "nho", "du", "tuy", "nhien", "sao", "neu", "o", "cung", "chi", "lam",
    "hon", "nhat", "nhieu", "it", "ca", "deu", "roi", "press", "images", "gianh"
}

ALLOWED_SPORTS_CODES = re.compile(
    r"^(?:u\d{2}|f1|cr7|s\d+|sb\d+|sm\d+|b\d+(?:b\d+)?|\d+x\d+m|\d+m|20\d{2}|"
    r"\d{1,2}[-–]\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|hcv|hcb|hcđ|hlv|avc|btc|fpf)$",
    re.IGNORECASE,
)

TOURNAMENT_PAT = re.compile(
    r"\b(?:ASEAN\s+Para\s+Games|Para\s+Games|SEA\s+Games|AVC\s+Nations\s+Cup|AVC\s+Cup|"
    r"Nations\s+League|Premier\s+League\s+Pool|Premier\s+League|Champions\s+League|"
    r"Europa\s+League|World\s+Cup|AFF\s+Cup|ASEAN\s+Cup|Asian\s+Cup|V-League|La\s+Liga|"
    r"Serie\s+A|Bundesliga|NBA|ATP|WTA|Olympic|ASIAD)(?:\s+20\d{2})?\b",
    re.IGNORECASE,
)

_keybert_model = None


def get_keybert_model():
    global _keybert_model
    if _keybert_model is None:
        from keybert import KeyBERT
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model


def _decode_url_slug(url: str) -> str:
    path = re.sub(r"^https?://[^/]+/", "", url, flags=re.IGNORECASE)
    path = re.sub(r"\.(?:htm|html|chn|ldo|gpo).*$", "", path, flags=re.IGNORECASE)
    parts = [p for p in path.split("/") if p]
    if not parts:
        return ""
    slug = parts[-1]
    if slug.lower().startswith("print-"):
        return ""
    slug = re.sub(r"-\d{6,}$", "", slug)
    words = [w for w in slug.split("-") if w and not (w.isdigit() and len(w) >= 5)]
    return " ".join(words)


def _fetch_url_metadata(url: str) -> dict:
    info = {"url": url, "fetched_title": "", "fetched_desc": "", "valid": False}
    if not url.startswith("http"):
        url = "https://" + url
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            if resp.status == 200:
                raw_html = resp.read(120000).decode("utf-8", errors="ignore")
                title_m = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.IGNORECASE | re.DOTALL)
                desc_m = re.search(
                    r'<meta[^>]+(?:name="description"|property="og:description")[^>]+content="([^"]+)"',
                    raw_html,
                    re.IGNORECASE,
                )
                if title_m:
                    title_clean = _nfc(html.unescape(" ".join(title_m.group(1).split())))
                    title_clean = re.sub(
                        r"\s*[|\-–]\s*(?:Báo\s+)?(?:Dân trí|VnExpress|Tuổi Trẻ|Thanh Niên|VietNamNet|24h).*$",
                        "",
                        title_clean,
                        flags=re.IGNORECASE,
                    ).strip()
                    info["fetched_title"] = title_clean
                    info["url"] = resp.geturl()
                    info["valid"] = True
                if desc_m:
                    info["fetched_desc"] = _nfc(html.unescape(" ".join(desc_m.group(1).split())))
    except Exception:
        pass
    return info


def _is_corrupted_token(word: str) -> bool:
    """Kiểm tra từ lỗi OCR/ký tự lạ (đã sửa hoàn toàn lỗi mã Unicode chữ hoa/thường tiếng Việt)."""
    w = _nfc(word).strip()
    if not w:
        return True
    if ALLOWED_SPORTS_CODES.match(w) or w.upper() in KNOWN_SPORTS_ACRONYMS:
        return False
    if any(ch not in VALID_VN_ALPHABET for ch in w):
        return True
    if len(w) > 15:
        return True

    # Chỉ báo lỗi hoa/thường khi chữ thường đứng trước chữ HOA THẬT (vd: eRe, aIt)
    if MIXED_CASE_RE.search(w):
        if w[0].islower() or len(w) <= 5:
            return True

    # Chặn từ viết hoa toàn bộ không thuộc từ viết tắt hợp lệ (vd: SBS, BEE, ÔN, TUỆ)
    if w.isupper() and len(w) >= 2:
        return True

    if re.search(rf"[{VN_UPPER}{VN_LOWER}]", w) and re.search(r"\d", w):
        return True
    if re.search(r"(.)\1\1", w.lower()):
        return True

    if VN_ACCENTED_RE.search(w):
        if len(w) > 8:
            return True
        w_no_acc = _remove_accents(w).lower()
        if len(re.findall(r"[aeiouy]+", w_no_acc)) != 1:
            return True
        if not re.search(r"(?:[aeiouy]|ch|ng|nh|[ckmnpt])$", w_no_acc):
            return True
        if re.search(r"(?:ngng|nhnh|chch|tt|nn|mm|cc|pp)$", w_no_acc):
            return True
    return False


def _segment_junk_ratio(segment: str) -> float:
    tokens = segment.split()
    if not tokens:
        return 1.0
    junk = 0
    for tok in tokens:
        core = TRIM_PUNCT_RE.sub("", tok)
        if not core:
            junk += 1
            continue
        if ALLOWED_SPORTS_CODES.match(core) or core.upper() in KNOWN_SPORTS_ACRONYMS or re.fullmatch(r"\d+(?:[.,:/-]\d+)*", core):
            continue
        if len(core) == 1 and core.lower() not in {"ở", "ý", "á", "à", "a", "b"}:
            junk += 1
            continue
        if _is_corrupted_token(core):
            junk += 1
    return junk / len(tokens)


def _normalize_ocr_sports_text(text: str) -> str:
    """
    Sửa các lỗi nhận dạng OCR phổ biến mang tính tổng quát trên báo thể thao
    (số rác chen trước năm, chữ 'Ở' bị đọc thành '6', mã hạng thương tật SB5 bị đọc thành SBS, mất dấu thông dụng).
    """
    text = _nfc(text)
    # Gộp năm bị tách dòng kèm số rác (vd: "ASEAN Para Games\n4 2023" -> "ASEAN Para Games 2023")
    text = re.sub(
        r"\b(Para\s+Games|SEA\s+Games|AVC\s+(?:Nations\s+)?Cup|Premier\s+League(?:\s+Pool)?|World\s+Cup|AFF\s+Cup|Asian\s+Cup)\s+(?:\d\s+)?(20\d{2})\b",
        r"\1 \2",
        text,
        flags=re.IGNORECASE,
    )
    # Sửa lỗi chữ "Ở" đầu câu bị OCR đọc thành số "6" hoặc "0" trước "môn ..."
    text = re.sub(r"(?:^|(?<=\n))\s*[60oO]\s+(môn\s+)", r"Ở \1", text)
    # Sửa lỗi mã bơi lội/thể thao hay bị OCR đổi số 5 thành chữ S (SBS -> SB5, S85 -> SB5)
    text = re.sub(r"\b(bơi\s+ếch\s+)S[B8]S\b", r"\1SB5", text, flags=re.IGNORECASE)
    text = re.sub(r"\bS[B8]S\b", "SB5", text)
    # Sửa một số lỗi rớt dấu rất phổ biến trên chữ in nghiêng báo thể thao
    text = re.sub(r"\bkinh\s+ngư\b", "kình ngư", text, flags=re.IGNORECASE)
    text = re.sub(r"\bgianh\s+(?=đến|\d|HCV|HCB|HCĐ|chiến|ngôi|hạng|chức)", "giành ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bđông\s+đội\b", "đồng đội", text, flags=re.IGNORECASE)
    return text


def _clean_ocr_noise_chars(text: str) -> str:
    text = _nfc(text)
    # Xóa chú thích nguồn ảnh dù có hay không có dấu hai chấm
    text = re.sub(r"\(\s*(?:Ảnh|Anh)\b[^)]{0,45}\)", " ", text, flags=re.IGNORECASE)
    # Xóa tên tác giả bị dính giữa dòng
    text = re.sub(
        rf"\bTác\s+giả\s*:?\s*(?:[{VN_UPPER}][{VN_WORD_CHARS}.]*(?:\s+|$)){{1,4}}",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\b\d{1,2}/\d{1,2}/\d{2},?\s*\d{1,2}:\d{2}\s*(?:AM|PM)?\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\b[A-Z0-9*:\-]{2,12}\s*LIVE\s+(?:IN|TÝ|TY)?\s*PEACE\b[^\n]*", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[;:\-_~^*+=<>|\\\/]{1,3}(?=\s|$)", "", text)
    text = re.sub(rf"(?<=\s)[^{VN_WORD_CHARS}\s,.!?()\"'–/-]+(?=\s|$)", " ", text)
    return " ".join(text.split()).strip(" ,;:-_")


def parse_article_structure(raw_text: str, fetch_url: bool = True) -> dict:
    """Phân tách cấu trúc văn bản OCR: tách siêu dữ liệu/nhiễu và giữ trọn vẹn nội dung bài báo chính."""
    raw_text = _normalize_ocr_sports_text(raw_text)
    lines = [" ".join(l.split()) for l in raw_text.splitlines() if l.strip()]

    merged_lines = []
    i = 0
    while i < len(lines):
        curr = lines[i]
        if re.search(
            r"(?:https?://|www\.|dantri\.com\.vn|vnexpress\.net|tuoitre\.vn|thanhnien\.vn|link nội dung)",
            curr,
            re.IGNORECASE,
        ):
            while i + 1 < len(lines) and (
                curr.endswith("-")
                or curr.endswith("/")
                or re.search(r"(?:\.htm|\.html|^[a-z0-9\-]{10,})", lines[i + 1], re.IGNORECASE)
            ):
                nxt = lines[i + 1].strip()
                if " " not in nxt or nxt.endswith(".htm") or nxt.endswith(".html"):
                    curr = curr.rstrip() + nxt
                    i += 1
                else:
                    break
        merged_lines.append(curr)
        i += 1

    detected_urls = []
    noise_lines = []
    title_candidates = []
    body_lines = []
    publish_date = ""

    url_pattern = re.compile(
        r"(?:https?[:/]+|www\.)?(?:[a-z0-9\-]+\.)+(?:com\.vn|vn|com|net|org)/[^\s]+",
        re.IGNORECASE,
    )

    for idx, line in enumerate(merged_lines):
        u_match = url_pattern.search(line)
        if u_match or re.match(r"^link\s+nội\s+dung", line, re.IGNORECASE):
            noise_lines.append(line)
            if u_match:
                raw_url = u_match.group(0).strip(".,;)")
                raw_url = re.sub(r"^https?[:/]+", "https://", raw_url, flags=re.IGNORECASE)
                raw_url = re.sub(r"\.htrn$", ".htm", raw_url, flags=re.IGNORECASE)
                if not raw_url.startswith("http"):
                    raw_url = "https://" + raw_url
                detected_urls.append(raw_url)
            continue

        header_match = re.search(
            r"(.{15,})\s*[|]\s*(?:Dân\s*trí|VnExpress|Tuổi\s*Trẻ|Thanh\s*Niên|24h)",
            line,
            re.IGNORECASE,
        )
        if header_match:
            noise_lines.append(line)
            extracted_h = re.sub(
                r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{1,2}:\d{2}\s*(?:AM|PM)?\s*",
                "",
                header_match.group(1),
                flags=re.IGNORECASE,
            ).strip()
            extracted_h = _clean_ocr_noise_chars(extracted_h)
            if len(extracted_h) >= 15 and extracted_h[0].isupper() and _segment_junk_ratio(extracted_h) < 0.30:
                title_candidates.append(extracted_h)
            continue

        pub_m = re.search(r"^(?:thứ\s+\w+|chủ\s+nhật)\s+(\d{1,2}/\d{1,2}/20\d{2})", line, re.IGNORECASE)
        if pub_m:
            publish_date = pub_m.group(1)
            noise_lines.append(line)
            continue

        if (
            re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{0,2}:?\d{0,2}\s*(?:AM|PM)?", line, re.IGNORECASE)
            or re.fullmatch(r"(?:dân\s*trí|dantri|vnexpress|tuổi\s*trẻ|thanh\s*niên)", line, re.IGNORECASE)
            or re.match(r"^(?:tác\s*giả|thứ\s+\w+|chủ\s+nhật)\b", line, re.IGNORECASE)
            or re.fullmatch(r"\d+/\d+", line)
        ):
            noise_lines.append(line)
            continue

        if len(line.split()) >= 4 and _segment_junk_ratio(line) >= 0.50:
            noise_lines.append(line)
            continue

        cleaned_line = re.sub(r"^\(\s*(?:Dân|Dan)\s*(?:trí|tri)\s*\)\s*[-–]?\s*", "", line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r"\b\d{1,2}:\d{2}\s*(?:AM|PM)?\b", " ", cleaned_line, flags=re.IGNORECASE)
        cleaned_line = _clean_ocr_noise_chars(cleaned_line)

        if not cleaned_line:
            continue

        if (
            idx <= 2
            and 22 <= len(cleaned_line) <= 115
            and cleaned_line[0].isupper()
            and not cleaned_line.endswith((".", ",", ";", ":"))
            and cleaned_line.count(",") <= 1
            and _segment_junk_ratio(cleaned_line) < 0.25
        ):
            title_candidates.append(cleaned_line)

        body_lines.append(cleaned_line)

    url_info = {"url": "", "fetched_title": "", "fetched_desc": "", "valid": False}
    url_slug_text = ""
    if detected_urls:
        best_url = max(detected_urls, key=len)
        url_slug_text = _decode_url_slug(best_url)
        if fetch_url:
            url_info = _fetch_url_metadata(best_url)

    detected_title = ""
    if url_info.get("fetched_title"):
        detected_title = _clean_ocr_noise_chars(url_info["fetched_title"])
    elif title_candidates:
        detected_title = max(title_candidates, key=len)

    clean_body_lines = []
    for ln in body_lines:
        ln = re.sub(r"\b\d{5,}\b", " ", ln)
        ln = re.sub(
            rf"\b(?!(?:100m|200m|50m|4x50m|s4|s6|sb3|sb5|sm6|b1|b2b3|u23|u19|f1|cr7)\b)(?:[{VN_UPPER}{VN_LOWER}]+\d+[{VN_WORD_CHARS}]*|\d+[{VN_UPPER}{VN_LOWER}]+)\b",
            " ",
            ln,
            flags=re.IGNORECASE,
        )
        ln = _clean_ocr_noise_chars(ln)
        if ln:
            clean_body_lines.append(ln)

    # Gộp lại nếu 1 dòng chỉ chứa đúng năm/dấu chấm (vd: "4 2023.") vào cuối dòng trước
    merged_clean = []
    for ln in clean_body_lines:
        if merged_clean and re.fullmatch(r"(?:\d\s+)?20\d{2}\.?", ln):
            yr = re.search(r"20\d{2}\.?", ln).group(0)
            merged_clean[-1] = f"{merged_clean[-1]} {yr}"
        else:
            merged_clean.append(ln)

    clean_body_str = _normalize_ocr_sports_text("\n".join(merged_clean))

    return {
        "detected_title": detected_title,
        "detected_urls": detected_urls,
        "url_info": url_info,
        "url_slug_text": url_slug_text,
        "noise_lines": noise_lines,
        "publish_date": publish_date,
        "clean_body": clean_body_str,
    }


def _restore_vn_person_accents(name: str, reference_text: str) -> str:
    """
    Khôi phục dấu tiếng Việt cho tên cầu thủ/VĐV khi OCR bị rớt dấu:
    1) Ưu tiên đối chiếu chính các lần xuất hiện có dấu đầy đủ hơn trong cùng bài báo (vd: Danh Hoa -> Danh Hòa)
    2) Khôi phục họ và tên đệm Việt Nam chuẩn (vd: Trinh Thi Bích Như -> Trịnh Thị Bích Như).
    """
    words = name.split()
    if not words:
        return name

    prefix = []
    core_words = words
    if words[0].upper() == "HLV":
        prefix = ["HLV"]
        core_words = words[1:]
    if not core_words:
        return name

    # Kiểm tra xem có phải tên người Việt (mở đầu bằng họ Việt)
    first_norm = _remove_accents(core_words[0]).lower()
    is_vn_name = len(core_words) >= 2 and first_norm in VN_SURNAMES_NORM

    # Thu thập từ điển từ viết hoa có dấu trong chính bài báo để vá chữ bị mất dấu
    accented_vocab = {}
    for m in re.finditer(rf"\b{CAP_WORD_PAT}\b", reference_text):
        tok = m.group(0)
        n_tok = _remove_accents(tok).lower()
        cur = accented_vocab.get(n_tok)
        if cur is None or len(VN_ACCENTED_RE.findall(tok)) > len(VN_ACCENTED_RE.findall(cur)):
            accented_vocab[n_tok] = tok

    fixed = []
    for idx, w in enumerate(core_words):
        w_norm = _remove_accents(w).lower()
        # Nếu từ đã có dấu thì giữ nguyên; nếu mất dấu thì tìm bản có dấu trong bài hoặc bảng họ/đệm chuẩn
        if VN_ACCENTED_RE.search(w):
            fixed.append(w)
            continue

        best_from_doc = accented_vocab.get(w_norm)
        if best_from_doc and VN_ACCENTED_RE.search(best_from_doc):
            fixed.append(best_from_doc)
        elif is_vn_name and idx == 0 and w_norm in VN_SURNAME_ACCENT_FIX:
            fixed.append(VN_SURNAME_ACCENT_FIX[w_norm])
        elif is_vn_name and 0 < idx < len(core_words) - 1 and w_norm in VN_MIDDLE_ACCENT_FIX:
            fixed.append(VN_MIDDLE_ACCENT_FIX[w_norm])
        else:
            fixed.append(w)

    return " ".join(prefix + fixed)


def _is_valid_person_word(word: str) -> bool:
    w = _nfc(word).strip()
    if len(w) < 2 or len(w) > 14:
        return False
    if not TITLE_CASE_NAME_WORD_RE.match(w):
        return False
    if _is_corrupted_token(w):
        return False
    no_acc = _remove_accents(w).lower()
    if not re.search(r"[aeiouy]", no_acc):
        return False
    return True


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", _nfc(text))
    return [p.strip() for p in parts if len(p.strip()) >= 6]


def _extract_athletes_and_coaches(text: str, title_text: str = "") -> list[str]:
    """
    Nhóm 1: Trích xuất, khôi phục dấu và XẾP HẠNG tên cầu thủ/VĐV chính -> đối thủ chính -> HLV.
    """
    text = _nfc(text)
    sentences = _split_sentences(text)
    if not sentences:
        return []

    role_pat = re.compile(
        r"\b(?P<role>HLV|[Hh]u[aấ]n\s+luy[eệ]n\s+vi[eê]n|"
        r"(?:[Nn][uữ]|[Nn]am)?\s*[Kk][iì]nh\s+ng[uưw]|"
        r"(?:[Nn][uữ]|[Nn]am)?\s*[Vv][aậ]n\s+[dđ][oộ]ng\s+vi[eê]n|"
        r"VĐV|[Tt]ay\s+c[oơ]|[Cc][oơ]\s+th[uủ]|[Kk][yỳ]\s+th[uủ]|[Cc][aầ]u\s+th[uủ]|[Ss]i[eê]u\s+sao)"
        r"(?:\s+(?:s[oố]\s+m[oộ]t\s+Vi[eệ]t\s+Nam|Vi[eệ]t\s+Nam|tr[eẻ]\s+\d+\s+tu[oổ]i(?:\s+ng[uư][oờ]i\s+" + CAP_WORD_PAT + r")?\s+l[aà]))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b"
    )

    opponent_pat = re.compile(
        r"(?:đ[oố]i\s+th[uủ][^.,;]{0,40}\bl[aà]|đ[aá]nh\s+b[aạ]i|th[aắ]ng[^.,;]{0,20}\btr[uư][oớ]c|"
        r"th[aấ]t\s+b[aạ]i[^.,;]{0,20}\btr[uư][oớ]c|thua[^.,;]{0,20}\btr[uư][oớ]c|g[aặ]p[^.,;]{0,25}|"
        r"\bd[uù]\b|đ[oồ]ng\s+đ[oộ]i\s+l[aà]|c[uù]ng\s+v[oớ]i)\s+"
        r"(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b",
        flags=re.IGNORECASE,
    )

    stats = {}

    def _register(cand: str, sent: str, sent_junk: float, bonus: float = 0.0):
        c = cand.strip(" ,.;:()-")
        words = c.split()
        if not words or len(c) < 5:
            return

        is_hlv = words[0].upper() == "HLV"
        check_words = words[1:] if is_hlv else words
        if not check_words:
            return
        if not all(_is_valid_person_word(w) for w in check_words):
            return

        first_norm = _remove_accents(check_words[0]).lower()
        last_norm = _remove_accents(check_words[-1]).lower()

        if first_norm in STRICT_NON_NAME_START and first_norm not in VN_SURNAMES_NORM:
            return
        if last_norm in HARD_NON_NAME_TAIL:
            return
        if TOURNAMENT_PAT.search(c):
            return

        norm = _remove_accents(c).lower()
        if norm in NON_ATHLETE_PROPER_NORMS:
            return
        if any(f" {p} " in f" {norm} " for p in NON_ATHLETE_PROPER_NORMS if len(p.split()) >= 2):
            return
        if any(w in {"cambodia", "press", "getty", "reuters", "afp", "dantri", "vnexpress"} for w in norm.split()):
            return

        vn_surname_bonus = 9.0 if (len(check_words) >= 2 and first_norm in VN_SURNAMES_NORM) else 0.0
        len_bonus = 4.0 if len(check_words) >= 3 else (2.0 if len(check_words) == 2 else 0.0)

        is_clean_sent = (sent_junk < 0.25 and len(sent) >= 22 and sent[0].isupper())
        sent_score = 9.0 if is_clean_sent else (-7.0 if sent_junk >= 0.40 or not sent[0].isupper() else 2.0)

        rec = stats.get(norm)
        if rec is None:
            stats[norm] = {
                "display": c,
                "mentions": 1,
                "score": 10.0 + sent_score + bonus + vn_surname_bonus + len_bonus,
                "clean_hits": 1 if is_clean_sent else 0,
            }
        else:
            rec["mentions"] += 1
            rec["score"] += 11.0 + bonus + (4.0 if is_clean_sent else 0.0)
            if is_clean_sent:
                rec["clean_hits"] += 1
            if len(VN_ACCENTED_RE.findall(c)) > len(VN_ACCENTED_RE.findall(rec["display"])):
                rec["display"] = c

    for sent in sentences:
        sent_junk = _segment_junk_ratio(sent)
        if sent_junk >= 0.45:
            continue

        for m in role_pat.finditer(sent):
            role_txt = _remove_accents(m.group("role")).strip().lower()
            name_txt = m.group("name").strip()
            if "hlv" in role_txt or "huan luyen vien" in role_txt:
                _register(f"HLV {name_txt}", sent, sent_junk, bonus=12.0)
            else:
                _register(name_txt, sent, sent_junk, bonus=12.0)

        for m in opponent_pat.finditer(sent):
            _register(m.group("name").strip(), sent, sent_junk, bonus=10.0)

        for m in re.finditer(rf"\b{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{1,3}}\b", sent):
            _register(m.group(0).strip(), sent, sent_junk, bonus=0.0)

        for m in re.finditer(rf"(?<=[{VN_LOWER},\(]\s)({CAP_WORD_PAT})\b", sent):
            w = m.group(1).strip()
            w_norm = _remove_accents(w).lower()
            if len(w) >= 6 and w_norm not in STRICT_NON_NAME_START and w_norm not in NON_ATHLETE_PROPER_NORMS:
                _register(w, sent, sent_junk, bonus=-2.0)

    # Gộp tên gọi tắt vào tên đầy đủ (vd: 'Bích Như' -> 'Trịnh Thị Bích Như', 'Quốc Hoàng' -> 'Dương Quốc Hoàng')
    norms_sorted_len = sorted(stats.keys(), key=lambda x: len(x.split()), reverse=True)
    merged_away = set()
    for short_n in list(stats.keys()):
        if short_n in merged_away:
            continue
        s_words = short_n.split()
        for long_n in norms_sorted_len:
            if long_n == short_n or long_n in merged_away:
                continue
            l_words = long_n.split()
            if len(l_words) > len(s_words) and (
                l_words[-len(s_words):] == s_words
                or (len(s_words) >= 2 and all(w in l_words for w in s_words))
            ):
                stats[long_n]["mentions"] += stats[short_n]["mentions"]
                stats[long_n]["score"] += stats[short_n]["mentions"] * 10.0
                stats[long_n]["clean_hits"] += stats[short_n]["clean_hits"]
                merged_away.add(short_n)
                break

    title_norm = _remove_accents(title_text).lower() if title_text else ""
    active = []
    for norm, rec in stats.items():
        if norm in merged_away:
            continue
        if title_norm and norm in title_norm:
            rec["score"] += 16.0
        rec["display"] = _restore_vn_person_accents(rec["display"], text)
        active.append((norm, rec))

    has_clean_leaders = any(rec["clean_hits"] >= 1 for _, rec in active)
    if has_clean_leaders:
        active = [(n, r) for n, r in active if r["clean_hits"] >= 1 or r["mentions"] >= 2]

    active.sort(key=lambda x: (x[1]["score"], x[1]["mentions"]), reverse=True)
    return [rec["display"] for _, rec in active]


def _extract_tournaments(text: str) -> list[str]:
    """Nhóm 2: Tên giải đấu thể thao."""
    text = _nfc(text)
    found = []
    seen = set()
    for m in TOURNAMENT_PAT.finditer(text):
        phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
        norm = _remove_accents(phrase).lower()
        if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
            seen.add(norm)
            found.append(phrase)
    found.sort(key=len, reverse=True)
    return found


def _extract_sports_and_teams(text: str) -> list[str]:
    """Nhóm 3: Tên môn thể thao, nội dung thi đấu và đội tuyển."""
    text = _nfc(text)
    patterns = [
        (rf"\b(?:Liên\s+đoàn\s+)?(?:đội\s+tuyển\s+|tuyển\s+)?(?:bóng\s+chuyền(?:\s+(?:nữ|nam))?|bóng\s+đá(?:\s+(?:nữ|nam))?|bơi\s+lội|cờ\s+vua|cờ\s+chớp|billiards|điền\s+kinh|cầu\s+lông|quần\s+vợt|bóng\s+rổ|bóng\s+bàn|võ\s+thuật|cử\s+tạ|bắn\s+súng|xe\s+đạp|pickleball)(?:\s+{CAP_WORD_PAT}){{0,3}}\b", 0),
        (rf"\bđội\s+tuyển(?:\s+{CAP_WORD_PAT}){{1,3}}\b", 0),
        (r"\b(?:tay\s+cơ|cơ\s+thủ|kình\s+ngư|kỳ\s+thủ)\s+(?:số\s+một\s+)?Việt\s+Nam\b", re.IGNORECASE),
        (r"\b(?:tiếp\s+sức\s+\d+x\d+m|\d+m\s+(?:tự\s+do|bơi\s+ếch|bơi\s+bướm|hỗn\s+hợp)(?:\s+(?:nam|nữ))?(?:\s+[A-Z]{1,2}\d)?)\b", 0),
    ]
    found = []
    seen = set()
    for pat, flags in patterns:
        for m in re.finditer(pat, text, flags):
            phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
            norm = _remove_accents(phrase).lower()
            if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
                seen.add(norm)
                found.append(phrase)

    for place in ["Kazakhstan", "Hàn Quốc", "Bồ Đào Nha", "Tây Ban Nha", "Indonesia", "Thái Lan", "Campuchia"]:
        if re.search(rf"\b{re.escape(place)}\b", text, flags=re.IGNORECASE):
            p_norm = _remove_accents(place).lower()
            if p_norm not in seen and not any(p_norm in s for s in seen):
                seen.add(p_norm)
                found.append(place)
    return found


def _extract_win_loss_results(text: str) -> list[str]:
    """Nhóm 4: Kết quả thắng thua, ngôi vô địch, huy chương, án phạt, thứ hạng."""
    text = _nfc(text)
    patterns = [
        r"\b(?:lên\s+ngôi\s+vô\s+địch|Cúp\s+vô\s+địch|đăng\s+quang|vô\s+địch|Á\s+quân|giành\s+hạng\s+ba\s+châu\s+Á|hạng\s+ba\s+châu\s+Á|tranh\s+hạng\s+ba|vị\s+trí\s+thứ\s+\d+|chung\s+kết|bán\s+kết)\b",
        rf"\b(?:chiến\s+thắng\s+\d{{1,2}}[-–]\d{{1,2}}|thắng\s+(?:kịch\s+tính\s+)?\d{{1,2}}[-–]\d{{1,2}}|thất\s+bại\s+\d{{1,2}}[-–]\d{{1,2}}|thua\s+\d{{1,2}}[-–]\d{{1,2}}|phục\s+thù\s+{CAP_WORD_PAT})\b",
        r"\b(?:cấm\s+thi\s+đấu\s+\d+\s+ngày|cú\s+đúp\s+HCV|\d+\s+HCV|huy\s+chương\s+(?:vàng|bạc|đồng)|phạt\s+\d+\s+euro)\b",
    ]
    found = []
    seen = set()
    has_hcv = False
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
            norm = _remove_accents(phrase).lower()
            if re.fullmatch(r"\d+\s+hcv", norm):
                if has_hcv:
                    continue
                has_hcv = True
            if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
                seen.add(norm)
                found.append(phrase)
    return found


def _extract_scores(text: str) -> list[str]:
    """Nhóm 5: Tỉ số trận đấu (ưu tiên tỉ số chung cuộc trước tỉ số tạm thời) và thành tích thời gian."""
    text = _nfc(text)
    scored = []
    seen = set()

    final_pat = re.finditer(
        r"\b(?:t[ỷỉ]\s+số\s+chung\s+cuộc|kết\s+thúc\s+với\s+t[ỷỉ]\s+số|chiến\s+thắng|thắng(?:\s+kịch\s+tính)?|thất\s+bại|thua|với\s+t[ỷỉ]\s+số)\s+(\d{1,2}\s*[-–]\s*\d{1,2})\b",
        text,
        flags=re.IGNORECASE,
    )
    for m in final_pat:
        sc = re.sub(r"\s+", "", m.group(1)).replace("–", "-")
        if sc not in seen:
            seen.add(sc)
            scored.append((3, f"tỉ số {sc}"))

    mid_pat = re.finditer(
        r"\b(?:t[ỷỉ]\s+số|dẫn|cân\s+bằng\s+t[ỷỉ]\s+số|rút\s+ngắn\s+t[ỷỉ]\s+số\s+còn)\s+(\d{1,2}\s*[-–]\s*\d{1,2})\b",
        text,
        flags=re.IGNORECASE,
    )
    for m in mid_pat:
        sc = re.sub(r"\s+", "", m.group(1)).replace("–", "-")
        if sc not in seen:
            seen.add(sc)
            scored.append((1, f"tỉ số {sc}"))

    for m in re.finditer(r"\b\d{1,2}\s+phút\s+\d{1,2}\s+giây(?:\s+\d{1,2})?\b", text, flags=re.IGNORECASE):
        val = " ".join(m.group(0).split())
        if val not in seen:
            seen.add(val)
            scored.append((2, val))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [label for _, label in scored]


def _extract_times(text: str, publish_date: str = "") -> list[str]:
    """Nhóm 6: Thời gian diễn ra sự kiện / trận đấu."""
    text = _nfc(text)
    found = []
    seen = set()

    patterns = [
        r"\bngày\s+\d{1,2}/\d{1,2}(?:/20\d{2})?(?:\s+đến\s+\d{1,2}/\d{1,2})?\b",
        r"\btháng\s+\d{1,2}(?:/20\d{2}|/\d{4})?\b",
        r"\bnăm\s+20\d{2}\b",
        r"\b\d{1,2}/\d{1,2}/20\d{2}\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            val = " ".join(m.group(0).split()).strip(" ,.;:()")
            norm = _remove_accents(val).lower()
            if val and norm not in seen:
                seen.add(norm)
                found.append(val)

    if not found and publish_date:
        found.append(publish_date)
    return found


def _extract_proper_nouns(text: str) -> list[str]:
    text = _nfc(text)
    multi = re.findall(rf"\b{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{1,3}}(?:\s+20\d{{2}})?\b", text)
    single = re.findall(rf"(?<=[{VN_LOWER},\(]\s)(?:{CAP_WORD_PAT}|CR7|U23|U19)\b", text)

    res = []
    seen = set()
    for m in multi + single:
        m_clean = m.strip(" ,.;:()-")
        words = m_clean.split()
        norm = _remove_accents(m_clean).lower()
        if not words or norm in NON_ATHLETE_PROPER_NORMS or len(m_clean) < 3 or m_clean.isdigit():
            continue
        if any(len(w) < 2 and not w.isdigit() for w in words):
            continue
        if any(_is_corrupted_token(w) for w in words):
            continue
        first_n = _remove_accents(words[0]).lower()
        last_n = _remove_accents(words[-1]).lower()
        if first_n in STRICT_NON_NAME_START and first_n not in VN_SURNAMES_NORM:
            continue
        if last_n in HARD_NON_NAME_TAIL:
            continue
        if norm not in seen:
            seen.add(norm)
            res.append(m_clean)
    return res


def _restore_original_casing(phrase: str, reference_text: str) -> str:
    m = re.search(re.escape(phrase), reference_text, flags=re.IGNORECASE)
    return m.group(0) if m else phrase


def _is_sliced_entity(phrase: str, entities: list[str]) -> bool:
    p_norm = _remove_accents(phrase).lower()
    p_words = p_norm.split()
    if len(p_words) <= 1:
        for ent in entities:
            e_words = _remove_accents(ent).lower().split()
            if len(e_words) >= 2 and p_norm in e_words:
                return True
        return False

    for ent in entities:
        e_norm = _remove_accents(ent).lower()
        e_words = e_norm.split()
        if len(e_words) < 2 or p_norm == e_norm:
            continue
        overlap = set(p_words) & set(e_words)
        if 0 < len(overlap) < len(e_words):
            if p_words[0] in e_words[1:] or p_words[-1] in e_words[:-1]:
                return True
        # Chặn cụm YAKE ghép thêm động từ/từ nối vào tên riêng (vd: "Danh Hoa gianh")
        if re.search(rf"(?<!\w){re.escape(e_norm)}(?!\w)", p_norm) and len(p_words) > len(e_words):
            return True
    return False


def _is_clean_meaningful_keyword(
    phrase: str,
    entities: list[str],
    require_domain_or_entity: bool = True,
    check_sliced: bool = True,
) -> bool:
    phrase = _nfc(phrase).strip(" ,.;:()\"'-")
    if not phrase or len(phrase) < 3 or phrase.isdigit():
        return False

    words = phrase.split()
    if len(words) > 6:
        return False
    if any(_is_corrupted_token(w) for w in words):
        return False

    # Kiểm tra từ dừng cả có dấu lẫn không dấu (chặn 'gianh', 'dong', 'vien' ở cụm YAKE/KeyBERT)
    w0_norm = _remove_accents(words[0]).lower()
    wlast_norm = _remove_accents(words[-1]).lower()
    if check_sliced and (w0_norm in BOUNDARY_STOPWORDS_NORM or wlast_norm in BOUNDARY_STOPWORDS_NORM):
        return False
    if all(_remove_accents(w).lower() in BOUNDARY_STOPWORDS_NORM for w in words):
        return False
    if check_sliced and _is_sliced_entity(phrase, entities):
        return False

    p_norm = _remove_accents(phrase).lower()
    if p_norm in {"cambodia", "cambodia press", "press", "getty", "btc"}:
        return False

    if require_domain_or_entity:
        p_norm_words = set(p_norm.split())
        ent_norms = [_remove_accents(e).lower() for e in entities]
        has_entity = any(e == p_norm or e in p_norm for e in ent_norms)
        has_sports_anchor = bool(p_norm_words & SPORTS_DOMAIN_ANCHORS)
        if not (has_entity or has_sports_anchor):
            return False

    return True


def _deduplicate_keywords(
    candidates: list[str],
    top_n: int,
    reference_text: str,
    entities: list[str],
    protected_norms: set[str] = None,
) -> list[str]:
    """Khử trùng lặp chặt 2 chiều (tránh lặp ý, tránh cụm con bị cắt và cụm kéo dài vô nghĩa)."""
    final = []
    final_norms = []
    protected_norms = protected_norms or set()

    for kw in candidates:
        kw_clean = TRIM_PUNCT_RE.sub("", _nfc(kw)).strip()
        kw_norm_raw = _remove_accents(kw_clean).lower()
        is_protected = kw_norm_raw in protected_norms

        if not _is_clean_meaningful_keyword(
            kw_clean,
            entities,
            require_domain_or_entity=not is_protected,
            check_sliced=not is_protected,
        ):
            continue

        if not is_protected:
            kw_clean = _restore_original_casing(kw_clean, reference_text)
        norm = _remove_accents(kw_clean).lower()
        words = norm.split()

        is_dup = False
        for fn in final_norms:
            fn_words = fn.split()
            if norm == fn:
                is_dup = True
                break
            # Khử trùng 2 chiều theo ranh giới từ (chặn cả 'Para Games' lẫn 'Danh Hoa gianh' khi đã có 'Danh Hòa')
            if re.search(rf"(?<!\w){re.escape(norm)}(?!\w)", fn) or re.search(rf"(?<!\w){re.escape(fn)}(?!\w)", norm):
                is_dup = True
                break
            # Khử trùng theo độ giao từ cao (>= 75% của cụm ngắn hơn)
            if len(words) >= 2 and len(fn_words) >= 2:
                inter = len(set(words) & set(fn_words))
                if inter / min(len(words), len(fn_words)) >= 0.75:
                    is_dup = True
                    break
        if is_dup:
            continue

        final.append(kw_clean)
        final_norms.append(norm)
        if len(final) >= top_n:
            break

    return final


def extract_keyword_groups(text: str, parsed: dict = None) -> dict:
    """Trả về từ khóa trích xuất trực tiếp từ văn bản bài báo, phân theo 6 nhóm trọng tâm."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined = "\n".join(filter(None, [info["detected_title"], info["clean_body"]]))
    return {
        "athletes": _extract_athletes_and_coaches(combined, title_text=info["detected_title"]),
        "tournaments": _extract_tournaments(combined),
        "sports": _extract_sports_and_teams(combined),
        "results": _extract_win_loss_results(combined),
        "scores": _extract_scores(combined),
        "times": _extract_times(combined, publish_date=info.get("publish_date", "")),
    }


def _assemble_priority_keywords(
    groups: dict,
    algo_ranked: list[str],
    reference_text: str,
    all_entities: list[str],
    top_n: int,
) -> list[str]:
    """
    Sắp xếp từ khóa theo đúng thứ tự quan trọng nhất:
    1) Cầu thủ/VĐV chính -> 2) Đối thủ/VĐV thứ hai -> 3) Giải đấu ->
    4) Môn thể thao/Đội tuyển -> 5) Thắng thua/Thành tích -> 6) Tỉ số -> 7) Thời gian
    """
    all_priority = (
        groups["athletes"]
        + groups["tournaments"]
        + groups["sports"]
        + groups["results"]
        + groups["scores"]
        + groups["times"]
    )
    protected = {_remove_accents(x).lower() for x in all_priority}

    c_ath = _deduplicate_keywords(groups["athletes"], top_n, reference_text, all_entities, protected)
    c_tou = _deduplicate_keywords(groups["tournaments"], top_n, reference_text, all_entities, protected)
    c_spo = _deduplicate_keywords(groups["sports"], top_n, reference_text, all_entities, protected)
    c_res = _deduplicate_keywords(groups["results"], top_n, reference_text, all_entities, protected)
    c_sco = _deduplicate_keywords(groups["scores"], top_n, reference_text, all_entities, protected)
    c_tim = _deduplicate_keywords(groups["times"], top_n, reference_text, all_entities, protected)

    ordered = []
    if c_ath:
        ordered.append(c_ath[0])
    if len(c_ath) > 1:
        ordered.append(c_ath[1])
    if c_tou:
        ordered.append(c_tou[0])
    if c_spo:
        ordered.append(c_spo[0])
    if c_res:
        ordered.append(c_res[0])
    if c_sco:
        ordered.append(c_sco[0])
    if c_tim:
        ordered.append(c_tim[0])

    ordered.extend(c_ath[2:] + c_tou[1:] + c_spo[1:] + c_res[1:] + c_sco[1:] + c_tim[1:] + algo_ranked)
    return _deduplicate_keywords(ordered, top_n, reference_text, all_entities, protected)


def extract_keywords_yake(text: str, top_n: int = 8, parsed: dict = None) -> list[str]:
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined_text = "\n".join(filter(None, [info["detected_title"], info["clean_body"]]))
    if not combined_text.strip():
        return []

    groups = extract_keyword_groups(text, parsed=info)
    all_entities = groups["athletes"] + groups["tournaments"] + _extract_proper_nouns(combined_text)

    kw_extractor = yake.KeywordExtractor(lan="vi", n=4, dedupLim=0.65, top=35)
    yake_raw = [kw for kw, _ in kw_extractor.extract_keywords(combined_text)]

    return _assemble_priority_keywords(groups, yake_raw, combined_text, all_entities, top_n)


def extract_keywords_keybert(text: str, top_n: int = 8, parsed: dict = None) -> list[str]:
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    rich_text = "\n".join(filter(None, [
        info["detected_title"],
        info["detected_title"],
        info["clean_body"],
    ]))
    if not rich_text.strip():
        return []

    groups = extract_keyword_groups(text, parsed=info)
    all_entities = groups["athletes"] + groups["tournaments"] + _extract_proper_nouns(rich_text)
    protected = {
        _remove_accents(x).lower()
        for x in (groups["athletes"] + groups["tournaments"] + groups["sports"] + groups["results"] + groups["scores"] + groups["times"])
    }

    candidate_pool = _deduplicate_keywords(
        groups["athletes"] + groups["tournaments"] + groups["sports"] + groups["results"] + all_entities,
        top_n=25,
        reference_text=rich_text,
        entities=all_entities,
        protected_norms=protected,
    )

    model = get_keybert_model()
    kb_ranked = []
    if candidate_pool:
        try:
            kb_raw = model.extract_keywords(
                rich_text,
                candidates=candidate_pool,
                keyphrase_ngram_range=(1, 5),
                stop_words=None,
                use_mmr=True,
                diversity=0.55,
                top_n=min(top_n + 4, len(candidate_pool)),
            )
            kb_ranked = [kw for kw, _ in kb_raw]
        except Exception:
            kb_ranked = candidate_pool

    if len(kb_ranked) < 3:
        try:
            kb_fallback = model.extract_keywords(
                rich_text,
                keyphrase_ngram_range=(1, 4),
                stop_words=VIETNAMESE_STOPWORDS,
                use_mmr=True,
                diversity=0.55,
                top_n=15,
            )
            kb_ranked.extend([kw for kw, _ in kb_fallback])
        except Exception:
            pass

    return _assemble_priority_keywords(groups, kb_ranked, rich_text, all_entities, top_n)