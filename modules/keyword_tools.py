import re
import html
import urllib.request
import unicodedata
import yake
from keybert import KeyBERT

VIETNAMESE_STOPWORDS = [
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "người", "này", "đó", "đã", "đang", "sẽ", "tại", "khi", "từ",
    "trên", "dưới", "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên",
    "link", "nội", "dung", "dân", "trí", "tác", "giả", "ảnh", "nguồn", "ngày",
    "đến", "trải", "qua", "rất", "nhiều", "hàng", "đầu", "thế", "giới", "vẫn",
    "theo", "nêu", "rõ", "tuy", "nhiên", "đồng", "thời", "vào", "lúc", "giải",
    "đấu", "bài", "báo", "trận", "cùng", "tổng", "cộng", "lần", "năm", "nay"
]

_keybert_model = None

def get_keybert_model():
    global _keybert_model
    if _keybert_model is None:
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model

def _remove_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))

def _decode_url_slug(url: str) -> str:
    """Giải mã phần đường dẫn URL thành cụm từ khóa sạch (bỏ mã số ID bài viết)."""
    path = re.sub(r'^https?://[^/]+/', '', url, flags=re.IGNORECASE)
    path = re.sub(r'\.(?:htm|html|chn|ldo|gpo).*$', '', path, flags=re.IGNORECASE)
    parts = [p for p in path.split('/') if p]
    if not parts:
        return ""
    slug = parts[-1]
    # Bỏ dãy số ID dài ở cuối link (vd: -20260223110550978) hoặc link dạng print-2026...
    if slug.lower().startswith("print-"):
        return ""
    slug = re.sub(r'-\d{6,}$', '', slug)
    words = [w for w in slug.split('-') if w and not (w.isdigit() and len(w) >= 5)]
    return " ".join(words)

def _fetch_url_metadata(url: str) -> dict:
    """Âm thầm truy xuất tiêu đề và mô tả gốc nếu link in trên báo còn truy cập được."""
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
                    title_clean = html.unescape(" ".join(title_m.group(1).split()))
                    title_clean = re.sub(r'\s*[|\-–]\s*(?:Báo\s+)?(?:Dân trí|VnExpress|Tuổi Trẻ|Thanh Niên|VietNamNet|24h).*$', '', title_clean, flags=re.IGNORECASE).strip()
                    info["fetched_title"] = title_clean
                    info["url"] = resp.geturl()
                    info["valid"] = True
                if desc_m:
                    info["fetched_desc"] = html.unescape(" ".join(desc_m.group(1).split()))
    except Exception:
        pass
    return info

def parse_article_structure(raw_text: str, fetch_url: bool = True) -> dict:
    """
    Phân tách cấu trúc văn bản OCR thành:
    - detected_title: tiêu đề bài báo (từ header/tiêu đề chính hoặc trang gốc)
    - detected_urls & url_info: link truy cập phát hiện được (kể cả khi bị ngắt xuống dòng)
    - url_slug_text: nội dung giải mã từ đường dẫn URL
    - noise_lines: các thông tin thừa (ngày giờ in, logo báo, tác giả, link, số trang)
    - clean_body: nội dung bài báo sạch
    """
    lines = [" ".join(l.split()) for l in str(raw_text).splitlines() if l.strip()]

    # 1. Nối các đường link bị xuống dòng dở dang (vd: ...premier-league-\npool-2026...htm)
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
        # Kiểm tra dòng chứa URL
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

        # Kiểm tra dòng header in trang dạng "11/22/26, 10:21 AM  Tiêu đề bài báo | Dân trí"
        header_match = re.search(r'(.{15,})\s*[|]\s*(?:Dân\s*trí|VnExpress|Tuổi\s*Trẻ|Thanh\s*Niên|24h)', line, re.IGNORECASE)
        if header_match:
            noise_lines.append(line)
            extracted_h = re.sub(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{1,2}:\d{2}\s*(?:AM|PM)?\s*', '', header_match.group(1), flags=re.IGNORECASE).strip()
            if len(extracted_h) >= 12:
                title_candidates.append(extracted_h)
            continue

        # Lọc các thông tin thừa (ngày giờ in, tên tòa soạn, tác giả, số trang, chú thích nguồn ảnh)
        if (
            re.fullmatch(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{0,2}:?\d{0,2}\s*(?:AM|PM)?', line, re.IGNORECASE)
            or re.fullmatch(r'(?:dân\s*trí|dantri|vnexpress|tuổi\s*trẻ|thanh\s*niên)', line, re.IGNORECASE)
            or re.match(r'^(?:tác\s*giả|thứ\s+\w+|chủ\s+nhật)\b', line, re.IGNORECASE)
            or re.fullmatch(r'\d+/\d+', line)
        ):
            noise_lines.append(line)
            continue

        # Bỏ phần "(Ảnh: ...)" ở cuối dòng nhưng giữ lại nội dung chính
        cleaned_line = re.sub(r'\(\s*Ảnh\s*:[^)]*\)', '', line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r'^\(\s*Dân\s*trí\s*\)\s*[-–]?\s*', '', cleaned_line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}:\d{2}\s*(?:AM|PM)?\b', ' ', cleaned_line, flags=re.IGNORECASE)
        cleaned_line = " ".join(cleaned_line.split())

        if not cleaned_line:
            continue

        # Nếu là dòng ngắn ở phần đầu (không kết thúc bằng dấu chấm) -> ứng viên tiêu đề chính
        if idx <= 4 and 20 <= len(cleaned_line) <= 120 and not cleaned_line.endswith("."):
            title_candidates.append(cleaned_line)

        body_lines.append(cleaned_line)

    # Khai thác thông tin từ URL tìm được (nếu có)
    url_info = {"url": "", "fetched_title": "", "fetched_desc": "", "valid": False}
    url_slug_text = ""
    if detected_urls:
        best_url = max(detected_urls, key=len)
        url_slug_text = _decode_url_slug(best_url)
        if fetch_url:
            url_info = _fetch_url_metadata(best_url)

    # Chọn tiêu đề tốt nhất (ưu tiên tiêu đề lấy từ link gốc > header/tiêu đề OCR)
    detected_title = ""
    if url_info.get("fetched_title"):
        detected_title = url_info["fetched_title"]
    elif title_candidates:
        detected_title = max(title_candidates, key=len)

    # Làm sạch lỗi OCR (số ID dài >= 5 số, từ lỗi dính số như v4o, d1)
    clean_body = " ".join(body_lines)
    clean_body = re.sub(r'\b\d{5,}\b', ' ', clean_body)
    clean_body = re.sub(
        r'\b(?!(?:100m|200m|50m|4x50m|s4|s6|sb3|sb5|sm6|b1|b2b3|u23|u19|f1)\b)(?:[a-zA-ZÀ-ỹ]+\d+[a-zA-ZÀ-ỹ0-9]*|\d+[a-zA-ZÀ-ỹ]+)\b',
        ' ', clean_body, flags=re.IGNORECASE
    )
    clean_body = " ".join(clean_body.split())

    return {
        "detected_title": detected_title,
        "detected_urls": detected_urls,
        "url_info": url_info,
        "url_slug_text": url_slug_text,
        "noise_lines": noise_lines,
        "clean_body": clean_body,
    }

def _extract_proper_nouns(text: str) -> list[str]:
    """Nhận diện các thực thể tên riêng (cầu thủ, HLV, giải đấu, quốc gia, địa điểm)."""
    cap_word = r'[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵA-ZĐ0-9\-]*'
    # Bắt cụm 2 đến 4 từ viết hoa liên tiếp (vd: Dương Quốc Hoàng, Premier League Pool, Việt Nam)
    multi = re.findall(rf'\b{cap_word}(?:\s+{cap_word}){{1,3}}\b', text)
    # Bắt tên riêng 1 từ đặc trưng nằm giữa câu (không đứng ngay sau dấu chấm câu)
    single = re.findall(rf'(?<=[a-zà-ỹ,\(]\s){cap_word}\b', text)

    ignore = {
        "Dân Trí", "Tác Giả", "Link Nội", "Chủ Nhật", "Thứ Hai", "Thứ Ba",
        "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Tuy Nhiên", "Trong",
        "Với", "Hành Trình", "Tại", "Sau", "Trước", "Theo", "Đây", "Anh", "Cô", "Ông"
    }
    res = []
    seen = set()
    for m in multi + single:
        m_clean = m.strip(" ,.;:()-")
        norm = _remove_accents(m_clean).lower()
        if (
            len(m_clean) >= 3
            and m_clean not in ignore
            and norm not in seen
            and not m_clean.isdigit()
        ):
            seen.add(norm)
            res.append(m_clean)
    return res

def _deduplicate_keywords(candidates: list[str], top_n: int) -> list[str]:
    """Lọc trùng lặp và bỏ các từ khóa quá ngắn/rác để giữ lại từng từ khóa độc lập, rõ nghĩa."""
    final = []
    final_norms = []

    for kw in candidates:
        kw_clean = re.sub(r'^[^\wÀ-ỹ]+|[^\wÀ-ỹ]+$', '', str(kw)).strip()
        if not kw_clean or len(kw_clean) < 3 or kw_clean.isdigit():
            continue
        words = kw_clean.split()
        if len(words) > 4:
            continue
        if all(w.lower() in VIETNAMESE_STOPWORDS for w in words):
            continue

        norm = _remove_accents(kw_clean).lower()
        # Bỏ qua nếu đã là chuỗi con của 1 từ khóa mạnh hơn đã chọn (hoặc trùng quá giống)
        if any(norm == fn or (norm in fn and len(words) <= 2) for fn in final_norms):
            continue

        final.append(kw_clean)
        final_norms.append(norm)
        if len(final) >= top_n:
            break

    return final

def extract_keywords_yake(text: str, top_n: int = 10, parsed: dict = None) -> list[str]:
    """Rút từ khóa riêng biệt bằng YAKE! (ưu tiên tiêu đề & nội dung sạch)."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined_text = ". ".join(filter(None, [info["detected_title"], info["clean_body"], info["url_slug_text"]]))
    if not combined_text.strip():
        return []

    title_entities = _extract_proper_nouns(info["detected_title"]) if info["detected_title"] else []
    body_entities = _extract_proper_nouns(info["clean_body"])

    kw_extractor = yake.KeywordExtractor(lan="vi", n=3, dedupLim=0.65, top=top_n + 6)
    yake_raw = [kw for kw, _ in kw_extractor.extract_keywords(combined_text)]

    return _deduplicate_keywords(title_entities + yake_raw + body_entities, top_n)

def extract_keywords_keybert(text: str, top_n: int = 10, parsed: dict = None) -> list[str]:
    """Rút từ khóa riêng biệt bằng KeyBERT kết hợp ưu tiên tiêu đề & tên riêng."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    # Lặp lại tiêu đề 2 lần trong ngữ cảnh để KeyBERT chấm trọng số cao cho ý chính
    rich_text = ". ".join(filter(None, [
        info["detected_title"],
        info["detected_title"],
        info["clean_body"],
        info["url_slug_text"]
    ]))
    if not rich_text.strip():
        return []

    title_entities = _extract_proper_nouns(info["detected_title"]) if info["detected_title"] else []
    body_entities = _extract_proper_nouns(info["clean_body"])

    model = get_keybert_model()
    kb_raw = model.extract_keywords(
        rich_text,
        keyphrase_ngram_range=(1, 3),
        stop_words=VIETNAMESE_STOPWORDS,
        use_mmr=True,
        diversity=0.55,
        top_n=top_n + 5
    )
    kb_kws = [kw for kw, _ in kb_raw]

    return _deduplicate_keywords(title_entities + body_entities + kb_kws, top_n)