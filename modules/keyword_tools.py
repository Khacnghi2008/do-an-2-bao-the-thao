import re
import html
import urllib.request
import unicodedata
import yake
from keybert import KeyBERT

# Từ dừng tiếng Việt và các động từ/trạng từ chung chung không được đứng đầu hoặc cuối một từ khóa
BOUNDARY_STOPWORDS = {
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "hai", "ba", "bốn", "năm", "người", "này", "đó", "ấy", "kia",
    "đã", "đang", "sẽ", "tại", "khi", "lúc", "từ", "đến", "trên", "dưới",
    "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên", "bởi", "để",
    "tiếp", "tục", "nhanh", "chóng", "rất", "vẫn", "còn", "từng", "thậm",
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
    "link", "nội", "dung", "dân", "trí", "tác", "giả", "ảnh", "nguồn", "ngày",
    "bài", "báo", "nay", "lần", "mới", "vừa", "tự", "tin", "cao", "biến", "hóa",
    "đối", "thủ", "chính", "thất", "bại", "chiến", "thắng", "phần", "thưởng",
    "kết", "quả", "giới", "hàng", "top", "gồm", "đề", "cập", "phạt", "khiến"
}

VIETNAMESE_STOPWORDS = list(BOUNDARY_STOPWORDS)

# Tập từ khóa neo thuộc lĩnh vực thể thao để giữ lại cụm từ đúng chuyên ngành
SPORTS_DOMAIN_ANCHORS = {
    "bong", "chuyen", "da", "boi", "loi", "co", "vua", "chop", "pool",
    "cup", "league", "games", "para", "asean", "avc", "nations", "premier",
    "vo", "dich", "chung", "ket", "ban", "vong", "bang", "hang", "hcv",
    "hcb", "hcd", "huy", "chuong", "hlv", "tuyen", "doi", "tay", "kinh",
    "ngu", "ky", "thu", "vdv", "van", "dong", "vien", "cam", "thi", "dau",
    "tu", "do", "ech", "buom", "hon", "hop", "tiep", "suc", "set", "cau",
    "long", "quan", "vot", "dien", "kinh", "billiards", "chau", "viet", "nam"
}

ALLOWED_SPORTS_CODES = re.compile(
    r'^(?:u\d{2}|f1|cr7|s\d+|sb\d+|sm\d+|b\d+(?:b\d+)?|\d+x\d+m|\d+m|20\d{2}|hcv|hcb|hcđ|hlv|avc|btc)$',
    re.IGNORECASE
)

_keybert_model = None

def get_keybert_model():
    global _keybert_model
    if _keybert_model is None:
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model

def _nfc(text: str) -> str:
    """Chuẩn hóa bảng mã Unicode dựng sẵn (NFC) để tránh vỡ dấu tiếng Việt."""
    return unicodedata.normalize("NFC", str(text))

def _remove_accents(text: str) -> str:
    text = _nfc(text).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))

def _decode_url_slug(url: str) -> str:
    path = re.sub(r'^https?://[^/]+/', '', url, flags=re.IGNORECASE)
    path = re.sub(r'\.(?:htm|html|chn|ldo|gpo).*$', '', path, flags=re.IGNORECASE)
    parts = [p for p in path.split('/') if p]
    if not parts:
        return ""
    slug = parts[-1]
    if slug.lower().startswith("print-"):
        return ""
    slug = re.sub(r'-\d{6,}$', '', slug)
    words = [w for w in slug.split('-') if w and not (w.isdigit() and len(w) >= 5)]
    return " ".join(words)

def _fetch_url_metadata(url: str) -> dict:
    info = {"url": url, "fetched_title": "", "fetched_desc": "", "valid": False}
    if not url.startswith("http"):
        url = "https://" + url
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            if resp.status == 200:
                raw_html = resp.read(120000).decode("utf-8", errors="ignore")
                title_m = re.search(r'<title[^>]*>(.*?)</title>', raw_html, re.IGNORECASE | re.DOTALL)
                desc_m = re.search(
                    r'<meta[^>]+(?:name="description"|property="og:description")[^>]+content="([^"]+)"',
                    raw_html, re.IGNORECASE
                )
                if title_m:
                    title_clean = _nfc(html.unescape(" ".join(title_m.group(1).split())))
                    title_clean = re.sub(
                        r'\s*[|\-–]\s*(?:Báo\s+)?(?:Dân trí|VnExpress|Tuổi Trẻ|Thanh Niên|VietNamNet|24h).*$',
                        '', title_clean, flags=re.IGNORECASE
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
    text = re.sub(r'[;:\-_~^*+=<>|\\\/]{1,3}(?=\s|$)', '', text)
    text = re.sub(r'(?<=\s)[^\w\sÀ-ỹ,.!?()"\'–-]+(?=\s|$)', ' ', text)
    return " ".join(text.split()).strip(" ,;:-_")

def parse_article_structure(raw_text: str, fetch_url: bool = True) -> dict:
    """Phân tách cấu trúc văn bản OCR thành tiêu đề, link, thông tin thừa và nội dung sạch."""
    raw_text = _nfc(raw_text)
    lines = [" ".join(l.split()) for l in raw_text.splitlines() if l.strip()]

    merged_lines = []
    i = 0
    while i < len(lines):
        curr = lines[i]
        if re.search(r'(?:https?://|www\.|dantri\.com\.vn|vnexpress\.net|tuoitre\.vn|thanhnien\.vn|link nội dung)', curr, re.IGNORECASE):
            while i + 1 < len(lines) and (
                curr.endswith("-") or curr.endswith("/") or
                re.search(r'(?:\.htm|\.html|^[a-z0-9\-]{10,})', lines[i + 1], re.IGNORECASE)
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
        r'(?:https?[:/]+|www\.)?(?:[a-z0-9\-]+\.)+(?:com\.vn|vn|com|net|org)/[^\s]+',
        re.IGNORECASE
    )

    for idx, line in enumerate(merged_lines):
        u_match = url_pattern.search(line)
        if u_match or re.match(r'^link\s+nội\s+dung', line, re.IGNORECASE):
            noise_lines.append(line)
            if u_match:
                raw_url = u_match.group(0).strip(".,;)")
                raw_url = re.sub(r'^https?[:/]+', 'https://', raw_url, flags=re.IGNORECASE)
                raw_url = re.sub(r'\.htrn$', '.htm', raw_url, flags=re.IGNORECASE)
                if not raw_url.startswith("http"):
                    raw_url = "https://" + raw_url
                detected_urls.append(raw_url)
            continue

        header_match = re.search(r'(.{15,})\s*[|]\s*(?:Dân\s*trí|VnExpress|Tuổi\s*Trẻ|Thanh\s*Niên|24h)', line, re.IGNORECASE)
        if header_match:
            noise_lines.append(line)
            extracted_h = re.sub(
                r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{1,2}:\d{2}\s*(?:AM|PM)?\s*',
                '', header_match.group(1), flags=re.IGNORECASE
            ).strip()
            extracted_h = _clean_ocr_noise_chars(extracted_h)
            if len(extracted_h) >= 15 and extracted_h[0].isupper():
                title_candidates.append(extracted_h)
            continue

        if (
            re.fullmatch(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{0,2}:?\d{0,2}\s*(?:AM|PM)?', line, re.IGNORECASE)
            or re.fullmatch(r'(?:dân\s*trí|dantri|vnexpress|tuổi\s*trẻ|thanh\s*niên)', line, re.IGNORECASE)
            or re.match(r'^(?:tác\s*giả|thứ\s+\w+|chủ\s+nhật)\b', line, re.IGNORECASE)
            or re.fullmatch(r'\d+/\d+', line)
        ):
            noise_lines.append(line)
            continue

        cleaned_line = re.sub(r'\(\s*Ảnh\s*:[^)]*\)', '', line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r'^\(\s*Dân\s*trí\s*\)\s*[-–]?\s*', '', cleaned_line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}:\d{2}\s*(?:AM|PM)?\b', ' ', cleaned_line, flags=re.IGNORECASE)
        cleaned_line = _clean_ocr_noise_chars(cleaned_line)

        if not cleaned_line:
            continue

        if (
            idx <= 1
            and 25 <= len(cleaned_line) <= 110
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
    clean_body = re.sub(r'\b\d{5,}\b', ' ', clean_body)
    clean_body = re.sub(
        r'\b(?!(?:100m|200m|50m|4x50m|s4|s6|sb3|sb5|sm6|b1|b2b3|u23|u19|f1|cr7)\b)(?:[a-zA-ZÀ-ỹ]+\d+[a-zA-ZÀ-ỹ0-9]*|\d+[a-zA-ZÀ-ỹ]+)\b',
        ' ', clean_body, flags=re.IGNORECASE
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
    """Phát hiện từ bị lỗi OCR, lẫn số vô nghĩa hoặc lỗi chính tả/phông chữ tiếng Việt."""
    w = _nfc(word).strip()
    if not w:
        return True
    if ALLOWED_SPORTS_CODES.match(w):
        return False
    if re.search(r'[^a-zA-ZÀ-ỹ0-9]', w):
        return True
    if len(w) > 14:
        return True
    # Lẫn chữ và số không nằm trong mã thể thao hợp lệ (vd: v4o, d1, 1g)
    if re.search(r'[a-zA-ZÀ-ỹ]', w) and re.search(r'\d', w):
        return True
    # 3 ký tự giống hệt nhau liên tiếp (vd: nnn, aaa)
    if re.search(r'(.)\1\1', w.lower()):
        return True
    # Kiểm tra quy tắc âm tiết cho từ tiếng Việt có dấu
    if re.search(r'[à-ỹÀ-Ỹ]', w):
        if len(w) > 8:
            return True
        w_no_acc = _remove_accents(w).lower()
        # Từ tiếng Việt có dấu chỉ kết thúc bằng nguyên âm hoặc c, ch, k, m, n, ng, nh, p, t
        if not re.search(r'(?:[aeiouy]|ch|ng|nh|[ckmnpt])$', w_no_acc):
            return True
        # Chặn phụ âm đôi vô lý ở cuối từ (vd: hàngng)
        if re.search(r'(?:ngng|nhnh|chch|tt|nn|mm|cc|pp)$', w_no_acc):
            return True
    return False

def _extract_sports_phrases(text: str) -> list[str]:
    """Nhận diện trọn vẹn các cụm thuật ngữ và sự kiện chuyên ngành báo thể thao."""
    text = _nfc(text)
    patterns = [
        # Đội tuyển / môn thi đấu kèm quốc gia (vd: bóng chuyền nữ Việt Nam, đội tuyển Bồ Đào Nha)
        r'\b(?:Liên\s+đoàn\s+)?(?:đội\s+tuyển\s+|tuyển\s+)?(?:bóng\s+chuyền(?:\s+(?:nữ|nam))?|bóng\s+đá(?:\s+(?:nữ|nam))?|bơi\s+lội|cờ\s+vua|cờ\s+chớp|billiards|điền\s+kinh|cầu\s+lông|quần\s+vợt|bóng\s+rổ|bóng\s+bàn)(?:\s+[A-ZĐÀ-Ỹ][a-zà-ỹ]+){0,3}\b',
        r'\bđội\s+tuyển(?:\s+[A-ZĐÀ-Ỹ][a-zà-ỹ]+){1,3}\b',
        # Chức danh + Tên riêng (vd: HLV Tuấn Kiệt, HLV Jorge Jesus, tay cơ Việt Nam)
        r'\b(?:HLV|tay\s+cơ|kình\s+ngư|kỳ\s+thủ)\s+[A-ZĐÀ-Ỹ][a-zà-ỹA-ZĐ]+(?:\s+[A-ZĐÀ-Ỹ][a-zà-ỹA-ZĐ]+){1,3}\b',
        # Giải đấu kèm năm (vd: AVC Cup 2026, ASEAN Para Games 2023, Premier League Pool)
        r'\b(?:ASEAN\s+Para\s+Games|Para\s+Games|SEA\s+Games|AVC\s+Nations\s+Cup|AVC\s+Cup|Nations\s+League|Premier\s+League\s+Pool|Premier\s+League|Champions\s+League|World\s+Cup|AFF\s+Cup|Asian\s+Cup|Olympic)(?:\s+20\d{2})?\b',
        # Thành tích & sự kiện thể thao rõ nghĩa
        r'\b(?:cấm\s+thi\s+đấu\s+\d+\s+ngày|hạng\s+ba\s+châu\s+Á|tranh\s+hạng\s+ba|vô\s+địch\s+[A-ZĐÀ-Ỹ][\wÀ-ỹ]+(?:\s+[A-ZĐÀ-Ỹ][\wÀ-ỹ]+){0,2}|cú\s+đúp\s+HCV|\d+\s+HCV|huy\s+chương\s+(?:vàng|bạc|đồng)|chung\s+kết|bán\s+kết)\b',
        # Nội dung bơi lội / điền kinh (vd: 100m tự do nữ, tiếp sức 4x50m, 200m hỗn hợp SM6)
        r'\b(?:tiếp\s+sức\s+\d+x\d+m|\d+m\s+(?:tự\s+do|bơi\s+ếch|bơi\s+bướm|hỗn\s+hợp)(?:\s+(?:nam|nữ))?(?:\s+[A-Z]{1,2}\d)?)\b',
    ]
    found = []
    for pat in patterns:
        for m in re.finditer(pat, text):
            phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
            if phrase and not any(_is_corrupted_token(w) for w in phrase.split()):
                found.append(phrase)
    return found

def _extract_proper_nouns(text: str) -> list[str]:
    """Nhận diện các thực thể tên riêng nguyên vẹn (VĐV, HLV, đội bóng, quốc gia, giải đấu)."""
    text = _nfc(text)
    cap_word = r'[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵA-ZĐ]*'
    # Cụm 2-4 từ viết hoa liên tiếp (+ năm 20xx nếu có)
    multi = re.findall(rf'\b{cap_word}(?:\s+{cap_word}){{1,3}}(?:\s+20\d{{2}})?\b', text)
    # Tên riêng 1 từ đứng giữa câu (vd: Kazakhstan, Ronaldo, CR7, Florida)
    single = re.findall(rf'(?<=[a-zà-ỹ,\(]\s)(?:{cap_word}|CR7|U23|U19)\b', text)

    ignore = {
        "Dân Trí", "Tác Giả", "Link Nội", "Chủ Nhật", "Thứ Hai", "Thứ Ba",
        "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Tuy Nhiên", "Trong",
        "Với", "Hành Trình", "Tại", "Sau", "Trước", "Theo", "Đây", "Anh", "Cô", "Ông",
        "Cambodia Press", "BTC", "USD"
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
        # Loại bỏ tên riêng bị ghép nhầm chữ viết hoa đầu câu như "Ở" hoặc "Dù"
        if words[0].lower() in BOUNDARY_STOPWORDS and len(words) == 1:
            continue
        norm = _remove_accents(m_clean).lower()
        if norm not in seen:
            seen.add(norm)
            res.append(m_clean)
    return res

def _restore_original_casing(phrase: str, reference_text: str) -> str:
    """Khôi phục chữ viết hoa chuẩn theo văn bản gốc (vd: dương quốc hoàng -> Dương Quốc Hoàng)."""
    m = re.search(re.escape(phrase), reference_text, flags=re.IGNORECASE)
    return m.group(0) if m else phrase

def _is_sliced_entity(phrase: str, entities: list[str]) -> bool:
    """Chặn cụm từ cắt ngang nửa tên riêng hoặc ghép tên riêng với từ nối vô nghĩa (vd: 'Bích Thủy tiếp', 'Thủy tiếp tục')."""
    p_norm = _remove_accents(phrase).lower()
    p_words = p_norm.split()
    if len(p_words) <= 1:
        # Chặn đứng lẻ 1 từ nếu nó chỉ là một phần của tên riêng nhiều từ (vd: 'Thủy' cắt từ 'Bích Thủy')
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
        # Nếu cụm từ chỉ lấy 1 nửa tên riêng rồi nối từ khác (vd: 'thuy tiep tuc' cắt từ 'bich thuy')
        overlap = set(p_words) & set(e_words)
        if 0 < len(overlap) < len(e_words):
            # Tránh cắt cụt tên người/địa danh (trừ khi cụm từ là thuật ngữ thể thao đầy đủ chứa từ đó)
            if p_words[0] in e_words[1:] or p_words[-1] in e_words[:-1]:
                return True
    return False

def _is_clean_meaningful_keyword(phrase: str, entities: list[str], require_domain_or_entity: bool = True) -> bool:
    """Kiểm định nghiêm ngặt: chỉ giữ từ khóa có nghĩa đầy đủ, không lỗi chữ, không cụt đầu/đuôi."""
    phrase = _nfc(phrase).strip(" ,.;:()\"'-")
    if not phrase or len(phrase) < 3 or phrase.isdigit():
        return False

    words = phrase.split()
    if len(words) > 5:
        return False

    # 1. Không chứa bất kỳ từ lỗi OCR / lỗi phông nào
    if any(_is_corrupted_token(w) for w in words):
        return False

    # 2. Từ đầu tiên và từ cuối cùng KHÔNG được là từ dừng/động từ/trạng từ chung chung
    if words[0].lower() in BOUNDARY_STOPWORDS or words[-1].lower() in BOUNDARY_STOPWORDS:
        return False

    # 3. Không được toàn bộ là từ dừng
    if all(w.lower() in BOUNDARY_STOPWORDS for w in words):
        return False

    # 4. Không được cắt ngang tên riêng (vd: 'Thủy tiếp tục', 'Bích Thủy tiếp')
    if _is_sliced_entity(phrase, entities):
        return False

    # 5. Phải gắn với thực thể tên riêng hoặc chuyên ngành thể thao (loại các cụm chung chung ngoài thể thao)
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
    """Lọc trùng lặp và chuẩn hóa chữ viết hoa cho danh sách từ khóa cuối cùng."""
    final = []
    final_norms = []

    for kw in candidates:
        kw_clean = re.sub(r'^[^\wÀ-ỹ]+|[^\wÀ-ỹ]+$', '', _nfc(kw)).strip()
        if not _is_clean_meaningful_keyword(kw_clean, entities, require_domain_or_entity=True):
            continue

        kw_clean = _restore_original_casing(kw_clean, reference_text)
        norm = _remove_accents(kw_clean).lower()
        words = norm.split()

        # Bỏ qua nếu trùng hoặc đã nằm gọn bên trong 1 cụm từ khóa đầy đủ hơn đã chọn
        is_dup = False
        for fn in final_norms:
            fn_words = set(fn.split())
            if norm == fn or (norm in fn and len(words) <= 3):
                is_dup = True
                break
            # Nếu 2 cụm giống nhau >= 80% số từ thì giữ lại cụm xuất hiện trước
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

def extract_keywords_yake(text: str, top_n: int = 6, parsed: dict = None) -> list[str]:
    """Rút từ khóa thể thao sạch bằng YAKE! kết hợp bộ lọc bảo vệ tên riêng và loại trừ từ vô nghĩa."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined_text = ". ".join(filter(None, [info["detected_title"], info["clean_body"]]))
    if not combined_text.strip():
        return []

    entities = _extract_proper_nouns(combined_text)
    sports_phrases = _extract_sports_phrases(combined_text)

    kw_extractor = yake.KeywordExtractor(lan="vi", n=4, dedupLim=0.65, top=40)
    yake_raw = [kw for kw, _ in kw_extractor.extract_keywords(combined_text)]

    # Ưu tiên kết quả sạch do YAKE tự xếp hạng, bổ sung cụm thể thao/tên riêng nếu YAKE bỏ sót
    yake_clean = _deduplicate_keywords(yake_raw, top_n, combined_text, entities)
    if len(yake_clean) < min(top_n, 5):
        yake_clean = _deduplicate_keywords(yake_clean + sports_phrases + entities, top_n, combined_text, entities)

    return yake_clean

def extract_keywords_keybert(text: str, top_n: int = 6, parsed: dict = None) -> list[str]:
    """
    Rút từ khóa thể thao sạch bằng KeyBERT theo hướng Candidate Generation + Semantic Ranking:
    Tạo tập ứng viên là các cụm từ nguyên vẹn có nghĩa, sau đó dùng KeyBERT xếp hạng ngữ nghĩa.
    """
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    rich_text = ". ".join(filter(None, [
        info["detected_title"],
        info["detected_title"],
        info["clean_body"]
    ]))
    if not rich_text.strip():
        return []

    title_entities = _extract_proper_nouns(info["detected_title"]) if info["detected_title"] else []
    body_entities = _extract_proper_nouns(info["clean_body"])
    all_entities = title_entities + body_entities
    sports_phrases = _extract_sports_phrases(rich_text)

    # Xây dựng tập ứng viên sạch (không có cụm ngắt khúc vô nghĩa) để KeyBERT chấm điểm ngữ nghĩa
    candidate_pool = _deduplicate_keywords(
        sports_phrases + all_entities,
        top_n=25,
        reference_text=rich_text,
        entities=all_entities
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
                top_n=min(top_n + 2, len(candidate_pool))
            )
            kb_ranked = [kw for kw, _ in kb_raw]
        except Exception:
            kb_ranked = candidate_pool

    # Fallback nếu văn bản quá ngắn khiến tập ứng viên ít
    if len(kb_ranked) < 3:
        try:
            kb_fallback = model.extract_keywords(
                rich_text,
                keyphrase_ngram_range=(1, 4),
                stop_words=VIETNAMESE_STOPWORDS,
                use_mmr=True,
                diversity=0.55,
                top_n=15
            )
            kb_ranked.extend([kw for kw, _ in kb_fallback])
        except Exception:
            pass

    return _deduplicate_keywords(kb_ranked + sports_phrases + title_entities, top_n, rich_text, all_entities)