import re
import html
import urllib.request
import unicodedata
import yake

# Từ dừng và từ nối chung chung cấm đứng đầu hoặc cuối bất kỳ từ khóa nào
BOUNDARY_STOPWORDS = {
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "hai", "ba", "bốn", "năm", "người", "này", "đó", "ấy", "kia",
    "đã", "đang", "ang", "sẽ", "tại", "khi", "lúc", "từ", "đến", "trên", "dưới",
    "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên", "bởi", "để",
    "tiếp", "tục", "nhanh", "chóng", "rất", "vẫn", "còn", "côn", "từng", "thậm",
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
    "sở", "hữu", "vận", "van", "động", "dong", "viên", "vien", "tấm", "ghi",
    "dấu", "áp", "ap", "chót", "án", "đời", "lôi", "gần", "gan", "ngày", "ngay",
    "thi", "đấu", "dau", "đoàn", "doan", "hội", "hoi", "khu", "khuyết", "tật",
    "peace", "live", "sports", "press", "cats", "drts", "hi", "cv", "bằng",
    "link", "nội", "dung", "dân", "trí", "tác", "giả", "ảnh", "nguồn", "bài",
    "báo", "nay", "lần", "mới", "vừa", "tự", "tin", "cao", "biến", "hóa",
    "đối", "thủ", "chính", "thất", "bại", "chiến", "thắng", "phần", "thưởng",
    "quả", "giới", "hàng", "top", "gồm", "đề", "cập", "phạt", "khiến", "giải"
}

VIETNAMESE_STOPWORDS = list(BOUNDARY_STOPWORDS)

# Từ neo thực sự đặc trưng cho thể thao (không chứa từ chung chung như 'thi', 'van', 'ngay')
SPORTS_DOMAIN_ANCHORS = {
    "bong", "chuyen", "boi", "loi", "vua", "chop", "pool",
    "cup", "league", "games", "para", "asean", "avc", "nations", "premier",
    "vo", "dich", "chung", "ket", "ban", "vong", "bang", "hcv",
    "hcb", "hcd", "huy", "chuong", "hlv", "tuyen", "kinh", "ngu",
    "billiards", "cam", "tu", "ech", "buom", "hon", "hop", "tiep", "suc",
    "cau", "long", "quan", "vot", "dien", "kazakhstan", "ronaldo",
    "bo", "dao", "nha", "campuchia", "florida"
}

# Các địa danh / tổ chức / quốc gia để tách riêng khỏi danh sách tên VĐV
PLACE_AND_ORG_NORMS = {
    "viet nam", "campuchia", "kazakhstan", "han quoc", "trung quoc", "nhat ban",
    "thai lan", "indonesia", "bo dao nha", "tay ban nha", "florida", "dong nam a",
    "chau a", "my", "lien doan", "hoi dong", "ban nghiep du", "luat ky luat",
    "dai hoi", "dan tri", "cambodia press", "bong da", "bong chuyen", "boi loi",
    "co vua", "co chop", "viet"
}

# Những từ mở đầu câu không bao giờ là họ của tên vận động viên
NON_PERSON_START_WORDS = BOUNDARY_STOPWORDS | {
    "nam", "nữ", "đại", "liên", "đội", "tuyển", "vòng", "tranh", "phục",
    "hạng", "châu", "đông", "tây", "bắc", "chủ", "thứ", "hội", "luật",
    "ban", "cúp", "môn", "kết", "hành", "đối", "trước", "sau", "tuy", "dù"
}

VALID_VN_ALPHABET = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)

VN_ACCENTED_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]"
)

ALLOWED_SPORTS_CODES = re.compile(
    r"^(?:u\d{2}|f1|cr7|s\d+|sb\d+|sm\d+|b\d+(?:b\d+)?|\d+x\d+m|\d+m|20\d{2}|hcv|hcb|hcđ|hlv|avc|btc|fpf)$",
    re.IGNORECASE,
)

TOURNAMENT_PAT = re.compile(
    r"\b(?:ASEAN\s+Para\s+Games|Para\s+Games|SEA\s+Games|AVC\s+Nations\s+Cup|AVC\s+Cup|"
    r"Nations\s+League|Premier\s+League\s+Pool|Premier\s+League|Champions\s+League|"
    r"World\s+Cup|AFF\s+Cup|Asian\s+Cup|Olympic)(?:\s+20\d{2})?\b",
    re.IGNORECASE,
)

_keybert_model = None


def get_keybert_model():
    """Chỉ nạp KeyBERT khi người dùng thực sự chọn để tiết kiệm RAM trên Streamlit Cloud."""
    global _keybert_model
    if _keybert_model is None:
        from keybert import KeyBERT
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text))


def _remove_accents(text: str) -> str:
    text = _nfc(text).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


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


def _clean_ocr_noise_chars(text: str) -> str:
    text = _nfc(text)
    # Xóa watermark ảnh nền (SPORTS:LIVE IN PEACE, CATS*LIVE IN PEACE, DRTS:LIVE...)
    text = re.sub(r"\b[A-Z0-9*:\-]{2,12}\s*LIVE\s+(?:IN|TÝ|TY)?\s*PEACE\b[^\n]*", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[;:\-_~^*+=<>|\\\/]{1,3}(?=\s|$)", "", text)
    text = re.sub(r"(?<=\s)[^\w\sÀ-ỹ,.!?()\"'–-]+(?=\s|$)", " ", text)
    return " ".join(text.split()).strip(" ,;:-_")


def parse_article_structure(raw_text: str, fetch_url: bool = True) -> dict:
    """Phân tách cấu trúc văn bản OCR thành tiêu đề, link, thông tin thừa và nội dung sạch."""
    raw_text = _nfc(raw_text)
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
            if len(extracted_h) >= 15 and extracted_h[0].isupper():
                title_candidates.append(extracted_h)
            continue

        if (
            re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{0,2}:?\d{0,2}\s*(?:AM|PM)?", line, re.IGNORECASE)
            or re.fullmatch(r"(?:dân\s*trí|dantri|vnexpress|tuổi\s*trẻ|thanh\s*niên)", line, re.IGNORECASE)
            or re.match(r"^(?:tác\s*giả|thứ\s+\w+|chủ\s+nhật)\b", line, re.IGNORECASE)
            or re.fullmatch(r"\d+/\d+", line)
        ):
            noise_lines.append(line)
            continue

        cleaned_line = re.sub(r"\(\s*Ảnh\s*:[^)]*\)", "", line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r"^\(\s*Dân\s*trí\s*\)\s*[-–]?\s*", "", cleaned_line, flags=re.IGNORECASE)
        cleaned_line = re.sub(
            r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}:\d{2}\s*(?:AM|PM)?\b",
            " ",
            cleaned_line,
            flags=re.IGNORECASE,
        )
        cleaned_line = _clean_ocr_noise_chars(cleaned_line)

        if not cleaned_line:
            continue

        if (
            idx <= 2
            and 22 <= len(cleaned_line) <= 115
            and cleaned_line[0].isupper()
            and not cleaned_line.endswith((".", ",", ";", ":"))
            and cleaned_line.count(",") <= 1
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

    clean_body = " ".join(body_lines)
    clean_body = re.sub(r"\b\d{5,}\b", " ", clean_body)
    clean_body = re.sub(
        r"\b(?!(?:100m|200m|50m|4x50m|s4|s6|sb3|sb5|sm6|b1|b2b3|u23|u19|f1|cr7)\b)(?:[a-zA-ZÀ-ỹ]+\d+[a-zA-ZÀ-ỹ0-9]*|\d+[a-zA-ZÀ-ỹ]+)\b",
        " ",
        clean_body,
        flags=re.IGNORECASE,
    )
    clean_body = _clean_ocr_noise_chars(clean_body)

    return {
        "detected_title": detected_title,
        "detected_urls": detected_urls,
        "url_info": url_info,
        "url_slug_text": url_slug_text,
        "noise_lines": noise_lines,
        "clean_body": clean_body,
    }


def _is_corrupted_token(word: str) -> bool:
    """Chặn từ lỗi OCR, ký tự lạ ngoài tiếng Việt/Anh và từ sai quy tắc âm tiết (vd: Omén)."""
    w = _nfc(word).strip()
    if not w:
        return True
    if ALLOWED_SPORTS_CODES.match(w):
        return False
    if any(ch not in VALID_VN_ALPHABET for ch in w):
        return True
    if len(w) > 14:
        return True
    if re.search(r"[a-zA-ZÀ-ỹ]", w) and re.search(r"\d", w):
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


def _extract_tournaments(text: str) -> list[str]:
    """Nhóm ưu tiên 2: Trích xuất chính xác tên các giải đấu thể thao."""
    text = _nfc(text)
    found = []
    seen = set()
    for m in TOURNAMENT_PAT.finditer(text):
        phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
        norm = _remove_accents(phrase).lower()
        if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
            seen.add(norm)
            found.append(phrase)
    # Ưu tiên bản đầy đủ hơn (vd: 'ASEAN Para Games 2023' đứng trước 'Para Games 2023')
    found.sort(key=len, reverse=True)
    return found


def _extract_athletes_and_coaches(text: str) -> list[str]:
    """Nhóm ưu tiên 1: Trích xuất tên vận động viên và HLV (bắt cả tên đi kèm chức danh và tên riêng)."""
    text = _nfc(text)
    cap_word = r"[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵA-ZĐ]*"

    role_pat = re.compile(
        r"\b(?P<role>HLV|[Hh]uấn\s+luyện\s+viên|"
        r"(?:[Nn]ữ|[Nn]am)?\s*[Kk][iì]nh\s+ng[uư]|"
        r"(?:[Nn]ữ|[Nn]am)?\s*[Vv][aậ]n\s+[dđ][oộ]ng\s+vi[eê]n|"
        r"VĐV|[Tt]ay\s+c[oơ]|[Cc][oơ]\s+th[uủ]|[Kk][yỳ]\s+th[uủ]|[Cc][aầ]u\s+th[uủ]|[Ss]i[eê]u\s+sao)"
        r"(?:\s+(?:số\s+một\s+Việt\s+Nam|Việt\s+Nam|trẻ\s+\d+\s+tuổi(?:\s+người\s+" + cap_word + r")?\s+là))?"
        r"\s+(?P<name>" + cap_word + r"(?:\s+" + cap_word + r"){1,3})\b"
    )

    athletes = []
    seen = set()

    def _add_candidate(cand: str):
        c = cand.strip(" ,.;:()-")
        words = c.split()
        if not words or len(c) < 4:
            return
        if any(_is_corrupted_token(w) for w in words):
            return
        norm = _remove_accents(c).lower()
        if TOURNAMENT_PAT.search(c):
            return
        if norm in PLACE_AND_ORG_NORMS or any(p == norm for p in PLACE_AND_ORG_NORMS):
            return
        if norm not in seen:
            seen.add(norm)
            athletes.append(c)

    # 1. Bắt tên đi kèm chức danh (vd: 'nữ kình ngư Trịnh Thị Bích Như' -> 'Trịnh Thị Bích Như', 'HLV Tuấn Kiệt' -> 'HLV Tuấn Kiệt')
    for m in role_pat.finditer(text):
        role_txt = m.group("role").strip().lower()
        name_txt = m.group("name").strip()
        if name_txt.split()[0].lower() in NON_PERSON_START_WORDS:
            continue
        if "hlv" in role_txt or "huấn luyện viên" in role_txt:
            _add_candidate(f"HLV {name_txt}")
        else:
            _add_candidate(name_txt)

    # 2. Bắt tên riêng 2-4 từ viết hoa liên tiếp không phải địa danh/tổ chức/giải đấu
    for m in re.finditer(rf"\b{cap_word}(?:\s+{cap_word}){{1,3}}\b", text):
        cand = m.group(0).strip()
        words = cand.split()
        if words[0].lower() in NON_PERSON_START_WORDS or words[-1].lower() in BOUNDARY_STOPWORDS:
            continue
        norm = _remove_accents(cand).lower()
        if any(p in norm for p in PLACE_AND_ORG_NORMS):
            continue
        _add_candidate(cand)

    # 3. Bắt tên riêng nổi tiếng 1 từ đứng giữa câu (vd: Ronaldo, Messi)
    for m in re.finditer(rf"(?<=[a-zà-ỹ,\(]\s)({cap_word})\b", text):
        w = m.group(1).strip()
        w_norm = _remove_accents(w).lower()
        if len(w) >= 6 and w.lower() not in NON_PERSON_START_WORDS and w_norm not in PLACE_AND_ORG_NORMS:
            # Không lấy trùng nếu đã có họ tên đầy đủ chứa từ đó
            if not any(w_norm in s.split() for s in seen):
                _add_candidate(w)

    return athletes


def _extract_match_info_phrases(text: str) -> list[str]:
    """Nhóm ưu tiên 3: Trích xuất thông tin nhận diện trận đấu (môn, đội tuyển, đối thủ, thành tích)."""
    text = _nfc(text)
    patterns = [
        # Môn thi đấu / đội tuyển kèm quốc gia
        (r"\b(?:Liên\s+đoàn\s+)?(?:đội\s+tuyển\s+|tuyển\s+)?(?:bóng\s+chuyền(?:\s+(?:nữ|nam))?|bóng\s+đá(?:\s+(?:nữ|nam))?|bơi\s+lội|cờ\s+vua|cờ\s+chớp|billiards|điền\s+kinh|cầu\s+lông|quần\s+vợt|bóng\s+rổ|bóng\s+bàn)(?:\s+[A-ZĐÀ-Ỹ][a-zà-ỹ]+){0,3}\b", 0),
        (r"\bđội\s+tuyển(?:\s+[A-ZĐÀ-Ỹ][a-zà-ỹ]+){1,3}\b", 0),
        # Thành tích, kỷ lục, án phạt, vòng đấu đặc trưng
        (r"\b(?:cấm\s+thi\s+đấu\s+\d+\s+ngày|hạng\s+ba\s+châu\s+Á|tranh\s+hạng\s+ba|vô\s+địch\s+[A-ZĐÀ-Ỹ][\wÀ-ỹ]+(?:\s+[A-ZĐÀ-Ỹ][\wÀ-ỹ]+){0,2}|cú\s+đúp\s+HCV|\d+\s+HCV|huy\s+chương\s+(?:vàng|bạc|đồng)|chung\s+kết|bán\s+kết|phạt\s+\d+\s+euro)\b", 0),
        # Nội dung bơi lội / điền kinh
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

    # Bổ sung tên đối thủ / địa điểm tổ chức nổi bật (vd: Kazakhstan, Campuchia, Florida)
    for place in ["Kazakhstan", "Hàn Quốc", "Campuchia", "Florida", "Bồ Đào Nha", "Tây Ban Nha", "Indonesia", "Thái Lan"]:
        if re.search(rf"\b{re.escape(place)}\b", text, flags=re.IGNORECASE):
            p_norm = _remove_accents(place).lower()
            if p_norm not in seen and not any(p_norm in s for s in seen):
                seen.add(p_norm)
                found.append(place)

    return found


def _extract_proper_nouns(text: str) -> list[str]:
    text = _nfc(text)
    cap_word = r"[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵA-ZĐ]*"
    multi = re.findall(rf"\b{cap_word}(?:\s+{cap_word}){{1,3}}(?:\s+20\d{{2}})?\b", text)
    single = re.findall(rf"(?<=[a-zà-ỹ,\(]\s)(?:{cap_word}|CR7|U23|U19)\b", text)

    ignore = {
        "Dân Trí", "Tác Giả", "Link Nội", "Chủ Nhật", "Thứ Hai", "Thứ Ba",
        "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Tuy Nhiên", "Trong",
        "Với", "Hành Trình", "Tại", "Sau", "Trước", "Theo", "Đây", "Anh", "Cô", "Ông",
        "Cambodia Press", "BTC", "USD", "Đại Hội"
    }
    res = []
    seen = set()
    for m in multi + single:
        m_clean = m.strip(" ,.;:()-")
        words = m_clean.split()
        if not words or m_clean in ignore or len(m_clean) < 3 or m_clean.isdigit():
            continue
        if any(_is_corrupted_token(w) for w in words):
            continue
        if words[0].lower() in BOUNDARY_STOPWORDS or words[-1].lower() in BOUNDARY_STOPWORDS:
            continue
        norm = _remove_accents(m_clean).lower()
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
    return False


def _is_clean_meaningful_keyword(phrase: str, entities: list[str], require_domain_or_entity: bool = True) -> bool:
    phrase = _nfc(phrase).strip(" ,.;:()\"'-")
    if not phrase or len(phrase) < 3 or phrase.isdigit():
        return False

    words = phrase.split()
    if len(words) > 5:
        return False
    if any(_is_corrupted_token(w) for w in words):
        return False
    if words[0].lower() in BOUNDARY_STOPWORDS or words[-1].lower() in BOUNDARY_STOPWORDS:
        return False
    if all(w.lower() in BOUNDARY_STOPWORDS for w in words):
        return False
    if _is_sliced_entity(phrase, entities):
        return False

    if require_domain_or_entity:
        p_norm = _remove_accents(phrase).lower()
        p_norm_words = set(p_norm.split())
        ent_norms = [_remove_accents(e).lower() for e in entities]
        has_entity = any(e == p_norm or e in p_norm for e in ent_norms)
        has_sports_anchor = bool(p_norm_words & SPORTS_DOMAIN_ANCHORS)
        if not (has_entity or has_sports_anchor):
            return False

    return True


def _deduplicate_keywords(candidates: list[str], top_n: int, reference_text: str, entities: list[str]) -> list[str]:
    final = []
    final_norms = []

    for kw in candidates:
        kw_clean = re.sub(r"^[^\wÀ-ỹ]+|[^\wÀ-ỹ]+$", "", _nfc(kw)).strip()
        if not _is_clean_meaningful_keyword(kw_clean, entities, require_domain_or_entity=True):
            continue

        kw_clean = _restore_original_casing(kw_clean, reference_text)
        norm = _remove_accents(kw_clean).lower()
        words = norm.split()

        is_dup = False
        for fn in final_norms:
            fn_words = set(fn.split())
            if norm == fn or (norm in fn and len(words) <= 3):
                is_dup = True
                break
            if len(words) >= 2 and len(set(words) & fn_words) / max(len(words), len(fn_words)) >= 0.8:
                is_dup = True
                break
        if is_dup:
            continue

        final.append(kw_clean)
        final_norms.append(norm)
        if len(final) >= top_n:
            break

    return final


def _assemble_balanced_keywords(
    athletes: list[str],
    tournaments: list[str],
    match_infos: list[str],
    algo_ranked: list[str],
    reference_text: str,
    all_entities: list[str],
    top_n: int,
) -> list[str]:
    """
    Ghép danh sách từ khóa theo thứ tự ưu tiên chuẩn báo thể thao:
    1) Tên VĐV / HLV (tối đa 2 suất đầu)
    2) Tên giải đấu (1 suất)
    3) Thông tin nhận diện trận đấu / môn / thành tích (2 suất)
    4) Các ứng viên còn lại & kết quả từ YAKE!/KeyBERT
    """
    clean_athletes = _deduplicate_keywords(athletes, top_n, reference_text, all_entities)
    clean_tournaments = _deduplicate_keywords(tournaments, top_n, reference_text, all_entities)
    clean_matches = _deduplicate_keywords(match_infos, top_n, reference_text, all_entities)

    ordered_pool = (
        clean_athletes[:2]
        + clean_tournaments[:1]
        + clean_matches[:2]
        + clean_athletes[2:]
        + clean_tournaments[1:]
        + clean_matches[2:]
        + algo_ranked
    )
    return _deduplicate_keywords(ordered_pool, top_n, reference_text, all_entities)


def extract_keywords_yake(text: str, top_n: int = 6, parsed: dict = None) -> list[str]:
    """Rút từ khóa thể thao bằng YAKE! với cơ chế ưu tiên VĐV -> Giải đấu -> Thông tin trận đấu."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined_text = ". ".join(filter(None, [info["detected_title"], info["clean_body"]]))
    if not combined_text.strip():
        return []

    athletes = _extract_athletes_and_coaches(combined_text)
    tournaments = _extract_tournaments(combined_text)
    match_infos = _extract_match_info_phrases(combined_text)
    all_entities = athletes + tournaments + _extract_proper_nouns(combined_text)

    kw_extractor = yake.KeywordExtractor(lan="vi", n=4, dedupLim=0.65, top=35)
    yake_raw = [kw for kw, _ in kw_extractor.extract_keywords(combined_text)]

    return _assemble_balanced_keywords(
        athletes=athletes,
        tournaments=tournaments,
        match_infos=match_infos,
        algo_ranked=yake_raw,
        reference_text=combined_text,
        all_entities=all_entities,
        top_n=top_n,
    )


def extract_keywords_keybert(text: str, top_n: int = 6, parsed: dict = None) -> list[str]:
    """Rút từ khóa thể thao bằng KeyBERT kết hợp ưu tiên VĐV -> Giải đấu -> Thông tin trận đấu."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    rich_text = ". ".join(filter(None, [
        info["detected_title"],
        info["detected_title"],
        info["clean_body"],
    ]))
    if not rich_text.strip():
        return []

    athletes = _extract_athletes_and_coaches(rich_text)
    tournaments = _extract_tournaments(rich_text)
    match_infos = _extract_match_info_phrases(rich_text)
    all_entities = athletes + tournaments + _extract_proper_nouns(rich_text)

    candidate_pool = _deduplicate_keywords(
        athletes + tournaments + match_infos + all_entities,
        top_n=25,
        reference_text=rich_text,
        entities=all_entities,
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

    return _assemble_balanced_keywords(
        athletes=athletes,
        tournaments=tournaments,
        match_infos=match_infos,
        algo_ranked=kb_ranked,
        reference_text=rich_text,
        all_entities=all_entities,
        top_n=top_n,
    )