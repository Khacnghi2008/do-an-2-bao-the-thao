from concurrent.futures import ThreadPoolExecutor, as_completed
import html
import random
import re
import unicodedata
from urllib.parse import parse_qs, quote_plus, urlparse
import xml.etree.ElementTree as ET

import requests
from requests.adapters import HTTPAdapter

try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None

# =============================================================================
# 1. CẤU HÌNH NGUỒN BÁO & HẰNG SỐ PHÂN LOẠI TỪ KHÓA / SẮC THÁI SỰ KIỆN
# =============================================================================
_HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
}
_HTTP_SESSION = requests.Session()
_HTTP_SESSION.headers.update(_HTTP_HEADERS)
_HTTP_ADAPTER = HTTPAdapter(pool_connections=16, pool_maxsize=16)
_HTTP_SESSION.mount("https://", _HTTP_ADAPTER)
_HTTP_SESSION.mount("http://", _HTTP_ADAPTER)

_NON_SPORTS_NOISE_RE = re.compile(
    r"\b(?:benh\s+vien|bac\s+si|bs\s+|phau\s+thuat\s+tao\s+hinh|tham\s+my|lam\s+dep|"
    r"danh\s+hoi\s+dong|nu\s+sinh\s+lop|bao\s+luc\s+hoc\s+duong|benh\s+nhan|"
    r"nha\s+ve\s+sinh|bat\s+vit\s+tu\s+tieu|bo\s+bot|ve\s+nha\s+di\s+con|"
    r"dau\s+hieu\s+va\s+cach\s+phong\s+tranh|cham\s+soc\s+y\s+te)\b"
)
_KNOWN_SOURCES = {
    "dantri.com.vn": "Báo Dân trí",
    "vnexpress.net": "VnExpress",
    "tuoitre.vn": "Tuổi Trẻ",
    "thanhnien.vn": "Thanh Niên",
    "vietnamnet.vn": "VietNamNet",
    "24h.com.vn": "24h",
    "thethao247.vn": "Thể Thao 247",
    "bongdaplus.vn": "Bóng Đá Plus",
    "bongda24h.vn": "Bongda24h",
    "vtcnews.vn": "VTC News",
    "vtv.vn": "VTV",
    "vov.vn": "VOV",
    "laodong.vn": "Lao Động",
    "nhandan.vn": "Nhân Dân",
    "tienphong.vn": "Tiền Phong",
    "nld.com.vn": "Người Lao Động",
    "sggp.org.vn": "Sài Gòn Giải Phóng",
    "qdnd.vn": "Quân Đội Nhân Dân",
    "baomoi.com": "Báo Mới",
    "baotintuc.vn": "Báo Tin Tức",
    "vietnamplus.vn": "VietnamPlus",
    "znews.vn": "Znews",
    "kenh14.vn": "Kenh14",
    "soha.vn": "Soha",
    "nguoiduatin.vn": "Người Đưa Tin",
    "webthethao.vn": "Webthethao",
    "danviet.vn": "Báo Dân Việt",
    "baovanhoa.vn": "Báo Văn Hóa",
}

_VN_SURNAMES = {
    "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo",
    "dang", "bui", "do", "ho", "ngo", "duong", "ly", "trinh", "dinh", "dao",
    "doan", "truong", "cao", "mai", "luong", "ta", "thai", "chau", "ton",
    "quach", "la", "to", "tang", "ha", "chu", "mac", "vong", "danh", "thach",
    "phung", "vuong", "trieu", "luu", "kieu",
}

_ANCHOR_HINTS = (
    "cup", "games", "league", "open", "olympic", "asiad", "asean", "sea",
    "world", "euro", "aff", "avc", "para", "championship", "giai", "vo dich",
    "chung ket", "ban ket", "tu ket", "tuyen", "doi tuyen", "bong da",
    "bong chuyen", "boi loi", "co vua", "cau long", "billiards", "snooker",
    "carom", "pool", "dien kinh", "pencak", "silat", "karate", "taekwondo",
    "judo", "vovinam", "wushu", "boxing", "dai hoi", "toan quoc", "clb",
    "thua nguoc", "nguoc dong", "bi loai", "dung buoc", "chan thuong",
)

_RESULT_EVENT_HINTS = (
    "thua nguoc", "nguoc dong", "bi loai", "dung buoc", "vo dich",
    "dang quang", "chan thuong", "ran xuong", "tranh hang ba", "phuc thu",
    "tu ket", "ban ket", "chung ket", "ap dao", "hcv", "cam thi dau", "that bai",
)

# Bộ nhận diện sắc thái kết quả theo ranh giới từ (chặn ghép nhầm bài thắng cho từ khóa 'thua ngược')
_KW_NEG_DEFEAT_RE = re.compile(
    r"\b(?:thua\s+nguoc|thua\s+soc|thua\s+kho\s+tin|thua\s+\d|bi\s+loai|dung\s+buoc|that\s+bai)\b"
)
_KW_NEG_INJURY_RE = re.compile(r"\b(?:chan\s+thuong|ran\s+xuong|cam\s+thi\s+dau|an\s+phat)\b")
_KW_POS_WIN_RE = re.compile(
    r"\b(?:vo\s+dich|dang\s+quang|len\s+ngoi|thang\s+ap\s+dao|chien\s+thang|ng[uư]oc\s+dong|hcv|huy\s+chuong\s+vang|phuc\s+thu)\b"
)

_ART_NEG_DEFEAT_RE = re.compile(
    r"\b(?:thua|dung\s+buoc|bi\s+loai|that\s+bai|guc\s+nga|trang\s+tay|thua\s+soc|kho\s+tin|nga\s+ngua|bi\s+ha|bi\s+danh\s+bai)\b"
)
_ART_NEG_INJURY_RE = re.compile(
    r"\b(?:chan\s+thuong|ran\s+xuong|phau\s+thuat|nghi\s+thi\s+dau|cam\s+thi\s+dau|an\s+phat|treo\s+gio|phat\s+tien|vang\s+mat)\b"
)
_ART_POS_WIN_RE = re.compile(
    r"\b(?:gianh\s+chien\s+thang|chien\s+thang|thang\s+ap\s+dao|thang\s+kich\s+tinh|khoi\s+dau\s+nhan\s+nha|"
    r"nhan\s+tin\s+cuc\s+vui|tin\s+vui|dang\s+quang|len\s+ngoi|vo\s+dich|toan\s+thang|bat\s+bai|"
    r"thang\s+dam|thang\s+tien|gianh\s+hcv|doat\s+hcv|huy\s+chuong\s+vang|thang\s+de)\b"
)

_KNOWN_SINGLE_LATIN = {
    "kazakhstan", "indonesia", "thailand", "malaysia", "singapore", "campuchia",
    "philippines", "myanmar", "laos", "vietnam", "japan", "korea", "china",
    "ronaldo", "messi", "arsenal", "liverpool", "chelsea", "barcelona",
    "olympic", "olympiad", "asiad", "premier", "league", "wimbledon", "roland",
    "billiards", "snooker", "carom", "futsal", "tennis", "boxing", "karate",
}

_STOP_MATCH_TOKENS = {
    "va", "cua", "o", "tai", "trong", "cho", "voi", "la", "da", "se", "dang",
    "cac", "nhung", "mot", "the", "thao", "giai", "doi", "tuyen", "nam", "nu",
}

_FOREIGN_SCRIPT_RE = re.compile(
    r"[\u0600-\u06FF\u0400-\u04FF\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]"
)

_QUERY_TYPO_FIXES = [
    (re.compile(r"\b([Vv])iệt\s+năm\b"), r"\1iệt Nam"),
    (re.compile(r"\b([Vv])iệt\s+Narn\b"), r"\1iệt Nam"),
    (re.compile(r"\bPara\s+Gam[ce]s?\b", re.IGNORECASE), "Para Games"),
    (re.compile(r"\b([Cc])ơ\s+vua\b"), r"\1ờ vua"),
    (re.compile(r"\b([Pp])hvc\b"), r"\1hục"),
]


# =============================================================================
# 2. CHUẨN HÓA VĂN BẢN, NHẬN DIỆN NGUỒN & SO KHỚP TỪ KHÓA + SẮC THÁI
# =============================================================================
def _strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text)).replace("đ", "d").replace("Đ", "D").lower()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _norm_tokens(text: str) -> list[str]:
    return [t for t in re.sub(r"[^\w\s]", " ", _strip_accents(text)).split() if t]


def _clean_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", html.unescape(str(text or "")))
    return re.sub(r"\s+", " ", clean).strip()


def _sanitize_keyword(kw: str) -> str:
    out = unicodedata.normalize("NFC", str(kw or "")).strip()
    for pat, rep in _QUERY_TYPO_FIXES:
        out = pat.sub(rep, out)
    return re.sub(r"\s+", " ", out).strip()


def _extract_source_name(url: str, fallback: str = "") -> str:
    if fallback and fallback.strip() and not _FOREIGN_SCRIPT_RE.search(fallback):
        return fallback.strip()
    try:
        host = urlparse(url).netloc.lower().removeprefix("www.")
        for domain, label in _KNOWN_SOURCES.items():
            if host == domain or host.endswith("." + domain):
                return label
        return host or "Báo điện tử"
    except Exception:
        return "Báo điện tử"


def _levenshtein_le1(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(c1 != c2 for c1, c2 in zip(a, b)) <= 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    i = j = diffs = 0
    while i < len(short) and j < len(long_):
        if short[i] == long_[j]:
            i += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
        j += 1
    return True


def _is_person_entity(kw: str) -> bool:
    """Nhận diện từ khóa là tên VĐV/HLV (2–5 từ viết hoa hoặc có tiền tố chức danh)."""
    words = kw.split()
    if not (2 <= len(words) <= 5):
        return False
    norm = _strip_accents(kw)
    if norm.startswith(("hlv ", "vdv ", "kinh ngu ", "ky thu ", "co thu ")):
        return True
    if any(h in norm for h in _ANCHOR_HINTS) or any(ch.isdigit() for ch in kw):
        return False
    first = _strip_accents(words[0])
    cap_ratio = sum(1 for w in words if w and w[0].isupper()) / len(words)
    return (first in _VN_SURNAMES and cap_ratio >= 0.6) or cap_ratio == 1.0


def _is_anchor_keyword(kw: str) -> bool:
    norm = _strip_accents(kw)
    return bool(re.search(r"\b(?:19|20)\d{2}\b", norm)) or any(h in norm for h in _ANCHOR_HINTS)


def _is_likely_ocr_outlier(kw: str) -> bool:
    words = kw.split()
    if len(words) != 1:
        return False
    w = words[0]
    norm = _strip_accents(w)
    if len(w) <= 2 or w.isupper() or any(ch.isdigit() for ch in w) or norm != w.lower():
        return False
    return norm not in _KNOWN_SINGLE_LATIN


def _compact_kw_for_query(kw: str) -> str:
    s = re.sub(r"^(?:t[ỷỉ]\s+s[oố]|ng[aà]y)\s+(?=\d)", "", kw.strip(), flags=re.IGNORECASE)
    return s.strip() or kw.strip()


def _soften_kw_for_combo(kw: str) -> str:
    s = _compact_kw_for_query(kw)
    s = re.sub(r"^(?:đội\s+tuyển|tuyển|CLB|nhà\s+thi\s+đấu|HLV|VĐV)\s+", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\bBilliards\s+(?:&\s+)?(?:Snooker|Carom(?:\s+3\s+băng)?)\b", "Billiards", s, flags=re.IGNORECASE)
    return s.strip() or kw.strip()


def _build_event_query_clause(event_kw: str) -> str:
    """Tạo mệnh đề truy vấn khóa chặt đúng sắc thái sự kiện (vd: thua ngược / chấn thương / vô địch)."""
    norm = _strip_accents(event_kw)
    if _KW_NEG_DEFEAT_RE.search(norm):
        return '("thua ngược" OR "thua sốc" OR "thua khó tin" OR "dừng bước" OR "bị loại")'
    if re.search(r"\b(?:chan\s+thuong|ran\s+xuong)\b", norm):
        return '("chấn thương" OR "rạn xương" OR "nghỉ tập" OR "nghỉ thi đấu")'
    if re.search(r"\b(?:cam\s+thi\s+dau|an\s+phat)\b", norm):
        return '("cấm thi đấu" OR "án phạt" OR "treo giò")'
    if re.search(r"\b(?:nguoc\s+dong|loi\s+nguoc\s+dong)\b", norm):
        return '("ngược dòng" OR "lội ngược dòng" OR "thắng ngược")'
    if re.search(r"\b(?:vo\s+dich|dang\s+quang|len\s+ngoi)\b", norm):
        return '("vô địch" OR "đăng quang" OR "lên ngôi")'
    return f'"{event_kw.strip()}"'


def _event_semantically_matches(event_kw: str, norm_text: str) -> bool:
    """Kiểm tra tiêu đề/trích đoạn bài báo có thật sự nhắc tới đúng sắc thái sự kiện không."""
    norm_e = _strip_accents(event_kw)
    if _KW_NEG_DEFEAT_RE.search(norm_e):
        return bool(_ART_NEG_DEFEAT_RE.search(norm_text))
    if _KW_NEG_INJURY_RE.search(norm_e):
        return bool(_ART_NEG_INJURY_RE.search(norm_text))
    if _KW_POS_WIN_RE.search(norm_e):
        return bool(_ART_POS_WIN_RE.search(norm_text))
    return False


def _keyword_matches_text(kw: str, norm_text: str, text_tokens: set[str]) -> bool:
    """Kiểm tra từ khóa khớp với tiêu đề + trích đoạn + URL (chặn ghép nhầm từ tiếng Việt ngắn)."""
    norm_kw = _strip_accents(kw).strip()
    if not norm_kw:
        return False
    if norm_kw in norm_text:
        return True

    kw_tokens = _norm_tokens(kw)
    if not kw_tokens:
        return False

    if len(kw_tokens) == 1:
        tok = kw_tokens[0]
        if tok in text_tokens:
            return True
        if len(tok) >= 6 and not tok.isdigit():
            return any(abs(len(t) - len(tok)) <= 1 and t[0] == tok[0] and _levenshtein_le1(tok, t) for t in text_tokens)
        return False

    digits = [t for t in kw_tokens if t.isdigit()]
    if digits and not all(d in text_tokens for d in digits):
        return False

    sig_tokens = [t for t in kw_tokens if t not in _STOP_MATCH_TOKENS] or kw_tokens
    hits = 0
    for tk in sig_tokens:
        if tk in text_tokens:
            hits += 1
        elif len(tk) >= 6 and not tk.isdigit():
            if any(abs(len(t) - len(tk)) <= 1 and t[0] == tk[0] and _levenshtein_le1(tk, t) for t in text_tokens):
                hits += 1

    threshold = 0.75 if _is_person_entity(kw) else 0.65
    return (hits / len(sig_tokens)) >= threshold


# =============================================================================
# 3. LẬP KẾ HOẠCH TRUY VẤN ĐA TẦNG (TIÊU ĐỀ GỐC + 5 -> 4 -> 3 -> 2 -> 1 KEYWORD)
# =============================================================================
def _build_search_plan(selected_kws: list[str], title_hint: str = "") -> list[dict]:
    """
    Chạy song song trong 1 nhịp duy nhất:
    - Tầng 0 (Giữ nguyên): Tìm trực tiếp bài gốc theo tiêu đề hình ảnh (cả dạng mở lẫn dạng ngoặc kép).
    - Bậc 5/5 & 4/5 (Khóa chặt sự kiện): Ghép đủ 5 và 4 từ khóa kèm mệnh đề sự kiện khóa chặt để bài trả về đúng chủ đề.
    - Bậc 3/5, 2/5, 1/5: Chạy song song để luôn có đủ bài ở mọi mức khớp từ 5 xuống 1.
    """
    clean_kws = [_sanitize_keyword(k) for k in selected_kws if str(k).strip()]
    reliable_kws = [k for k in clean_kws if not _is_likely_ocr_outlier(k)] or clean_kws

    persons = sorted(
        [k for k in reliable_kws if _is_person_entity(k)],
        key=lambda k: (0 if len(k.split()) >= 3 else 1),
    )
    events = [
        k for k in reliable_kws
        if k not in persons and any(h in _strip_accents(k) for h in _RESULT_EVENT_HINTS)
    ]
    anchors = [k for k in reliable_kws if _is_anchor_keyword(k) and k not in persons and k not in events]
    details = [k for k in reliable_kws if k not in persons and k not in anchors and k not in events]

    core_ordered = []
    for bucket in (persons, events, anchors, details, reliable_kws):
        for kw in bucket:
            if kw not in core_ordered:
                core_ordered.append(kw)

    primary_person = persons[0] if persons else ""
    primary_event = events[0] if events else ""
    event_clause = _build_event_query_clause(primary_event) if primary_event else ""
    primary_anchor = anchors[0] if anchors else (details[0] if details else "")
    secondary_anchor = anchors[1] if len(anchors) > 1 else ""

    plan, seen_queries = [], set()

    def _add(
        query: str,
        intent_kws: list[str],
        weight: float,
        cascade_level: int = 0,
        is_title_query: bool = False,
        strict_verified: bool = False,
        engines: tuple[str, ...] = ("google_news",),
        per_query: int = 10,
    ):
        q = re.sub(r"\s+", " ", query).strip()
        q_key = _strip_accents(q)
        if not q or len(q_key) < 4 or q_key in seen_queries:
            return
        seen_queries.add(q_key)
        plan.append({
            "query": q,
            "intent_kws": [k for k in intent_kws if k],
            "weight": weight,
            "cascade_level": cascade_level,
            "is_title_query": is_title_query,
            "strict_verified": strict_verified,
            "engines": engines,
            "per_query": per_query,
        })

    def _format_combo(kw_list: list[str], soften: bool = False, quote_person: bool = True, strict_event: bool = True) -> str:
        parts = []
        for k in kw_list:
            if k == primary_event and strict_event and event_clause:
                parts.append(event_clause)
            elif k == primary_person and quote_person:
                core_p = re.sub(r"^(?:HLV|VĐV|VDV|cơ\s+thủ|kình\s+ngư|kỳ\s+thủ)\s+", "", k, flags=re.IGNORECASE).strip()
                parts.append(f'"{core_p or k}"')
            else:
                parts.append(_soften_kw_for_combo(k) if soften else _compact_kw_for_query(k))
        return " ".join(parts)

    # Tầng 0 (Giữ nguyên hệ thống gốc): Luôn truy xuất bài báo có tiêu đề trùng hình ảnh
    clean_title = _sanitize_keyword(title_hint)
    if clean_title:
        title_words = clean_title.split()
        if len(title_words) >= 4:
            _add(
                " ".join(title_words[:14]),
                reliable_kws[:5],
                weight=2.00,
                cascade_level=0,
                is_title_query=True,
                strict_verified=False,
                engines=("google_news", "bing_news", "duckduckgo"),
                per_query=10,
            )
            # Bản đặt ngoặc kép cụm cốt lõi của tiêu đề để ép kéo chính xác bài gốc
            quoted_title = f'"{" ".join(title_words[:8])}"'
            _add(
                quoted_title,
                reliable_kws[:5],
                weight=1.95,
                cascade_level=0,
                is_title_query=True,
                strict_verified=False,
                engines=("google_news",),
                per_query=8,
            )

    # Bậc 5/5 (Khóa chặt sự kiện & nhân vật để bài 5/5 thực sự đúng nội dung)
    if len(core_ordered) >= 5:
        kws5 = core_ordered[:5]
        # 5A: Khóa chặt nhân vật + sự kiện + đủ 5 từ khóa nguyên gốc
        _add(
            _format_combo(kws5, soften=False, quote_person=True, strict_event=True),
            kws5,
            weight=1.88,
            cascade_level=5,
            strict_verified=True,
            engines=("google_news", "bing_news", "duckduckgo"),
            per_query=15,
        )
        # 5B: Khóa chặt nhân vật + sự kiện + rút gọn môn kép (vd: Billiards Snooker -> Billiards)
        _add(
            _format_combo(kws5, soften=True, quote_person=True, strict_event=True),
            kws5,
            weight=1.84,
            cascade_level=5,
            strict_verified=True,
            engines=("google_news", "bing_news"),
            per_query=15,
        )
        # 5C: Mở rộng tên nhân vật (đón bài viết biệt danh như Hoàng Sao) nhưng vẫn khóa chặt sự kiện
        if primary_event and not _KW_NEG_INJURY_RE.search(_strip_accents(primary_event)):
            _add(
                _format_combo(kws5, soften=True, quote_person=False, strict_event=True),
                kws5,
                weight=1.80,
                cascade_level=5,
                strict_verified=True,
                engines=("google_news",),
                per_query=12,
            )

    # Bậc 4/5: Các tổ hợp 4 từ khóa cốt lõi (khóa chặt sự kiện)
    if len(core_ordered) >= 4:
        kws4_a = core_ordered[:4]
        _add(
            _format_combo(kws4_a, soften=True, quote_person=True, strict_event=True),
            kws4_a,
            weight=1.65,
            cascade_level=4,
            strict_verified=True,
            engines=("google_news", "bing_news", "duckduckgo"),
            per_query=12,
        )
        if len(core_ordered) >= 5:
            kws4_b = [core_ordered[0], core_ordered[1], core_ordered[3], core_ordered[4]]
            _add(
                _format_combo(kws4_b, soften=True, quote_person=True, strict_event=True),
                kws4_b,
                weight=1.60,
                cascade_level=4,
                strict_verified=True,
                engines=("google_news",),
                per_query=12,
            )

    # Bậc 3/5: Tổ hợp 3 từ khóa cốt lõi (Nhân vật + Sự kiện + Môn/Giải)
    if len(core_ordered) >= 3:
        kws3_a = core_ordered[:3]
        _add(
            _format_combo(kws3_a, soften=True, quote_person=True, strict_event=True),
            kws3_a,
            weight=1.45,
            cascade_level=3,
            strict_verified=True,
            engines=("google_news", "bing_news"),
            per_query=10,
        )
        if len(core_ordered) >= 4:
            kws3_b = [core_ordered[0], core_ordered[1], core_ordered[3]]
            _add(
                _format_combo(kws3_b, soften=True, quote_person=True, strict_event=True),
                kws3_b,
                weight=1.40,
                cascade_level=3,
                strict_verified=True,
                engines=("google_news",),
                per_query=10,
            )

    # Bậc 2/5: Các cặp 2 từ khóa trọng tâm
    if primary_person and primary_event:
        _add(
            f'"{primary_person}" {event_clause}',
            [primary_person, primary_event],
            weight=1.32,
            cascade_level=2,
            strict_verified=True,
            engines=("google_news",),
            per_query=10,
        )
    if primary_person and primary_anchor:
        _add(
            f"{primary_person} {_soften_kw_for_combo(primary_anchor)}",
            [primary_person, primary_anchor],
            weight=1.22,
            cascade_level=2,
            strict_verified=False,
            engines=("google_news",),
            per_query=8,
        )
    elif primary_person and secondary_anchor:
        _add(
            f"{primary_person} {secondary_anchor}",
            [primary_person, secondary_anchor],
            weight=1.20,
            cascade_level=2,
            strict_verified=False,
            engines=("google_news",),
            per_query=8,
        )
    elif len(core_ordered) >= 2:
        _add(
            f"{core_ordered[0]} {core_ordered[1]}",
            core_ordered[:2],
            weight=1.20,
            cascade_level=2,
            strict_verified=False,
            engines=("google_news",),
            per_query=8,
        )

    # Bậc 1/5 (chạy song song ngay trong đợt 1 -> không tốn thêm thời gian): đảm bảo luôn có bài bậc 1-2
    if primary_person:
        _add(
            primary_person,
            [primary_person],
            weight=0.95,
            cascade_level=1,
            strict_verified=False,
            engines=("google_news",),
            per_query=8,
        )
    if primary_anchor:
        _add(
            f"{primary_anchor} thể thao",
            [primary_anchor],
            weight=0.90,
            cascade_level=1,
            strict_verified=False,
            engines=("google_news",),
            per_query=8,
        )

    return plan


# =============================================================================
# 4. BỘ GỌI TÌM KIẾM SONG SONG 3 NGUỒN (GOOGLE NEWS + BING NEWS + WEB SEARCH)
# =============================================================================
def _search_google_news_rss(query: str, max_items: int = 12) -> list[dict]:
    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=vi&gl=VN&ceid=VN:vi"
    results = []
    try:
        resp = _HTTP_SESSION.get(url, timeout=1.8)
        if resp.status_code != 200 or not resp.text:
            return []
        root = ET.fromstring(resp.content)
        for item in root.findall("./channel/item")[:max_items]:
            raw_title = _clean_html(item.findtext("title", ""))
            link = (item.findtext("link", "") or "").strip()
            desc = _clean_html(item.findtext("description", ""))
            source_el = item.find("source")
            source_name = source_el.text.strip() if source_el is not None and source_el.text else ""

            if source_name and raw_title.endswith(f" - {source_name}"):
                title = raw_title[: -(len(source_name) + 3)].strip()
            elif " - " in raw_title:
                title, fallback_src = raw_title.rsplit(" - ", 1)
                title, source_name = title.strip(), source_name or fallback_src.strip()
            else:
                title = raw_title

            if not title or not link or _FOREIGN_SCRIPT_RE.search(title) or _FOREIGN_SCRIPT_RE.search(source_name):
                continue

            if _strip_accents(desc).startswith(_strip_accents(title)[:40]) and len(desc) <= len(title) + 35:
                desc = ""

            results.append({
                "title": title,
                "href": link,
                "body": desc,
                "source": _extract_source_name(link, fallback=source_name),
                "_engine": "google_news",
            })
    except Exception:
        return []
    return results


def _extract_bing_real_url(bing_link: str) -> str:
    try:
        qs = parse_qs(urlparse(bing_link).query)
        real_urls = qs.get("url") or qs.get("r")
        if real_urls and real_urls[0].startswith("http"):
            return real_urls[0]
    except Exception:
        pass
    return bing_link


def _search_bing_news_rss(query: str, max_items: int = 12) -> list[dict]:
    url = f"https://www.bing.com/news/search?q={quote_plus(query)}&format=rss&mkt=vi-VN&setlang=vi"
    results = []
    try:
        resp = _HTTP_SESSION.get(url, timeout=1.8)
        if resp.status_code != 200 or not resp.text:
            return []
        root = ET.fromstring(resp.content)
        for item in root.findall("./channel/item")[:max_items]:
            title = _clean_html(item.findtext("title", ""))
            raw_link = (item.findtext("link", "") or "").strip()
            desc = _clean_html(item.findtext("description", ""))
            source_name = ""
            for child in item:
                if child.tag.endswith("Source") and child.text:
                    source_name = child.text.strip()
                    break

            href = _extract_bing_real_url(raw_link)
            if not title or not href or _FOREIGN_SCRIPT_RE.search(title) or _FOREIGN_SCRIPT_RE.search(source_name):
                continue

            results.append({
                "title": title,
                "href": href,
                "body": desc,
                "source": _extract_source_name(href, fallback=source_name),
                "_engine": "bing_news",
            })
    except Exception:
        return []
    return results


def _search_duckduckgo(query: str, max_items: int = 12) -> list[dict]:
    if DDGS is None:
        return []
    results = []
    try:
        try:
            ddgs = DDGS(timeout=2.2)
        except TypeError:
            ddgs = DDGS()
        items = list(ddgs.text(query, region="vn-vi", max_results=max_items) or [])
        for it in items:
            title = _clean_html(it.get("title", ""))
            href = (it.get("href") or it.get("link") or "").strip()
            body = _clean_html(it.get("body") or it.get("snippet") or "")
            if not title or not href or _FOREIGN_SCRIPT_RE.search(title):
                continue
            results.append({
                "title": title,
                "href": href,
                "body": body,
                "source": _extract_source_name(href),
                "_engine": "duckduckgo",
            })
    except Exception:
        return []
    return results


def _run_plan_task(task: dict, engine: str) -> tuple[dict, list[dict]]:
    limit = int(task.get("per_query", 10))
    if engine == "google_news":
        return task, _search_google_news_rss(task["query"], max_items=limit)
    if engine == "bing_news":
        return task, _search_bing_news_rss(task["query"], max_items=limit)
    return task, _search_duckduckgo(task["query"], max_items=limit)


# =============================================================================
# 5. HỢP NHẤT, CHỐNG TRÁI NGHĨA & PHÂN BỔ ĐA BẬC (5/5 >= 4 BÀI -> 4 -> 3 -> 2 -> 1)
# =============================================================================
def _title_jaccard(a: str, b: str) -> float:
    wa, wb = set(_norm_tokens(a)), set(_norm_tokens(b))
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def _normalize_url_key(url: str) -> str:
    try:
        p = urlparse(url)
        return f"{p.netloc.lower().removeprefix('www.')}{p.path.rstrip('/').lower()}"
    except Exception:
        return url.strip().lower()


def _select_balanced_tiered_results(scored: list[dict], max_results: int, total_kws: int) -> list[dict]:
    """
    Phân bổ kết quả theo yêu cầu:
    - Vị trí #1: Luôn giữ nguyên nguồn bài báo có tiêu đề trùng tiêu đề hình ảnh (nếu tìm thấy).
    - Bậc 5/5: Chọn ngẫu nhiên 4–6 bài (luôn >= 4 bài nếu kho kết quả thật sự có đủ).
    - Bậc 4/5 -> 3/5 -> 2/5 -> 1/5: Phân bổ ngẫu nhiên đủ các bậc từ trên xuống dưới cho đủ max_results (12 bài).
    """
    if len(scored) <= max_results or total_kws < 5 or max_results < 8:
        return scored[:max_results]

    pinned = [r for r in scored if r["_pin_source"] == 1][:1]
    pinned_ids = {id(r) for r in pinned}
    pool = [r for r in scored if id(r) not in pinned_ids]

    buckets = {lvl: [] for lvl in (5, 4, 3, 2, 1)}
    for r in pool:
        lvl = max(1, min(5, int(r["match_count"])))
        buckets[lvl].append(r)

    rem_slots = max_results - len(pinned)
    pinned_is_5 = 1 if (pinned and pinned[0]["match_count"] >= 5) else 0

    # Chọn ngẫu nhiên số lượng bài 5/5 (4 đến 6 bài trên tổng 12 bài) để không biến cả 12 bài đều thành 5/5
    lower_available = sum(len(buckets[l]) for l in (4, 3, 2, 1))
    max_5_cap = min(6, len(buckets[5]) + pinned_is_5)
    min_5_cap = min(4, max_5_cap)
    if lower_available == 0:
        target_total_5 = max_results
    else:
        target_total_5 = random.randint(min_5_cap, max(min_5_cap, max_5_cap))

    need_5 = max(0, min(len(buckets[5]), target_total_5 - pinned_is_5, rem_slots))
    chosen_5 = buckets[5][:need_5]
    rem_after_5 = rem_slots - len(chosen_5)

    # Phân bổ phần còn lại sao cho có mặt đầy đủ nhất các bậc 4 -> 3 -> 2 -> 1
    quotas = {4: 0, 3: 0, 2: 0, 1: 0}
    # Lượt 1: Đảm bảo mỗi bậc có dữ liệu từ 4 xuống 1 xuất hiện ít nhất 1 bài
    for lvl in (4, 3, 2, 1):
        if rem_after_5 <= 0:
            break
        if buckets[lvl]:
            quotas[lvl] = 1
            rem_after_5 -= 1

    # Lượt 2: Chia ngẫu nhiên các suất còn lại cho các bậc 4 -> 1 (ưu tiên trọng số nhẹ cho bậc cao hơn)
    while rem_after_5 > 0:
        avail = [lvl for lvl in (4, 3, 2, 1) if quotas[lvl] < len(buckets[lvl])]
        if not avail:
            break
        picked = random.choices(avail, weights=[lvl for lvl in avail], k=1)[0]
        quotas[picked] += 1
        rem_after_5 -= 1

    # Lượt 3: Nếu các bậc 1-4 chưa đủ lấp đầy 12 bài thì lấy tiếp từ bậc 5/5 còn dư
    extra_5 = []
    if rem_after_5 > 0 and len(buckets[5]) > need_5:
        extra_5 = buckets[5][need_5 : need_5 + rem_after_5]

    ordered = (
        pinned
        + chosen_5
        + extra_5
        + buckets[4][: quotas[4]]
        + buckets[3][: quotas[3]]
        + buckets[2][: quotas[2]]
        + buckets[1][: quotas[1]]
    )
    return ordered[:max_results]


def search_related_articles(
    keywords: list[str],
    num_keywords: int = 5,
    max_results: int = 12,
    title_hint: str = "",
    direct_source: dict | None = None,
) -> tuple[list[str], list[dict]]:
    """
    Tìm kiếm song song 3 nguồn (Google News RSS + Bing News RSS + Web Search):
    - Giữ nguyên 100% luồng tìm & ghim nguồn bài báo có tiêu đề trùng tiêu đề hình ảnh ở #1.
    - Khóa chặt sắc thái sự kiện (vd: thua ngược) để bài 5/5 thực sự đúng nội dung, không gán 5/5 ảo cho bài trái nghĩa.
    - Phân bổ tỉ lệ ngẫu nhiên: bài 5/5 chiếm >= 4 bài (4–6 bài), giảm dần đủ các bậc 4/5 -> 3/5 -> 2/5 -> 1/5.
    """
    selected_kws = [_sanitize_keyword(k) for k in (keywords or [])[:num_keywords] if str(k).strip()]
    clean_title_hint = _sanitize_keyword(title_hint)
    if not selected_kws and not clean_title_hint:
        return [], []

    plan = _build_search_plan(selected_kws, title_hint=clean_title_hint)

    jobs = []
    for task in plan:
        for eng in task.get("engines", ("google_news",)):
            if eng == "duckduckgo" and DDGS is None:
                continue
            jobs.append((task, eng))

    def _execute_jobs(job_list: list[tuple[dict, str]]) -> list[tuple[dict, list[dict]]]:
        batches = []
        if not job_list:
            return batches
        with ThreadPoolExecutor(max_workers=min(16, len(job_list))) as executor:
            futures = [executor.submit(_run_plan_task, task, eng) for task, eng in job_list]
            for fut in as_completed(futures):
                try:
                    batches.append(fut.result())
                except Exception:
                    continue
        return batches

    raw_batches = _execute_jobs(jobs)
    merged: list[dict] = []

    def _ingest_batches(batches: list[tuple[dict, list[dict]]]) -> None:
        for task, items in batches:
            level = int(task.get("cascade_level", 0))
            from_title_q = bool(task.get("is_title_query"))
            strict_v = bool(task.get("strict_verified"))
            has_quoted_person = '"' in task["query"]
            for rank, item in enumerate(items, start=1):
                ukey = _normalize_url_key(item["href"])
                rrf_gain = task["weight"] / (20.0 + rank)
                is_gnews = (item.get("_engine") == "google_news")
                verified_lvl = level if (is_gnews and strict_v and level >= 2) else 0
                verified_kws = list(task["intent_kws"]) if verified_lvl > 0 else []

                existing = next(
                    (m for m in merged if m["url_key"] == ukey or _title_jaccard(m["title"], item["title"]) >= 0.72),
                    None,
                )
                if existing is None:
                    merged.append({
                        "title": item["title"],
                        "href": item["href"],
                        "body": item["body"],
                        "source": item["source"],
                        "url_key": ukey,
                        "best_verified_level": verified_lvl,
                        "best_verified_kws": verified_kws,
                        "rrf_score": rrf_gain,
                        "is_direct": False,
                        "from_title_q": from_title_q,
                        "quoted_verified": bool(is_gnews and strict_v and has_quoted_person),
                    })
                else:
                    existing["rrf_score"] += rrf_gain
                    if verified_lvl > existing["best_verified_level"]:
                        existing["best_verified_level"] = verified_lvl
                        existing["best_verified_kws"] = verified_kws
                    existing["from_title_q"] = existing["from_title_q"] or from_title_q
                    if "news.google.com" in existing["href"] and "news.google.com" not in item["href"]:
                        existing["href"], existing["url_key"], existing["source"] = item["href"], ukey, item["source"]
                    if len(item["body"]) > len(existing["body"]):
                        existing["body"] = item["body"]
                    existing["quoted_verified"] = existing.get("quoted_verified", False) or bool(is_gnews and strict_v and has_quoted_person)

    # Giữ nguyên cơ chế ưu tiên link bài gốc trích trực tiếp từ ảnh
    if isinstance(direct_source, dict):
        direct_href = (direct_source.get("href") or direct_source.get("url") or "").strip()
        if direct_href and (direct_source.get("valid", True) or direct_source.get("href")):
            merged.append({
                "title": _clean_html(direct_source.get("title") or direct_source.get("fetched_title") or clean_title_hint or "Bài báo gốc từ ảnh"),
                "href": direct_href,
                "body": _clean_html(direct_source.get("body") or direct_source.get("fetched_desc") or ""),
                "source": _extract_source_name(direct_href, direct_source.get("source", "")),
                "url_key": _normalize_url_key(direct_href),
                "best_verified_level": len(selected_kws),
                "best_verified_kws": list(selected_kws),
                "rrf_score": 2.5,
                "is_direct": True,
                "from_title_q": True,
            })

    _ingest_batches(raw_batches)

    # Phân tích sắc thái sự kiện của bộ 5 từ khóa (để chặn gán 5/5 cho bài ngược nghĩa)
    event_kws = [k for k in selected_kws if any(h in _strip_accents(k) for h in _RESULT_EVENT_HINTS)]
    has_neg_defeat = any(_KW_NEG_DEFEAT_RE.search(_strip_accents(k)) for k in event_kws)
    has_neg_injury = any(_KW_NEG_INJURY_RE.search(_strip_accents(k)) for k in event_kws)
    has_pos_win = any(_KW_POS_WIN_RE.search(_strip_accents(k)) for k in event_kws)

    hint_tokens = {
        t for t in _norm_tokens(clean_title_hint) if len(t) >= 2 and t not in _STOP_MATCH_TOKENS
    } if clean_title_hint else set()
    all_kw_tokens = {
        t for kw in selected_kws for t in _norm_tokens(kw) if len(t) >= 2 and t not in _STOP_MATCH_TOKENS
    }
    total_kws = len(selected_kws)

    def _score_all() -> list[dict]:
        scored = []
        for m in merged:
            slug_text = re.sub(r"[-_/]+", " ", urlparse(m["href"]).path)
            combined = f"{m['title']} {m['body']} {slug_text}"
            norm_combined = _strip_accents(combined)
            combined_tokens = set(_norm_tokens(combined))

            # Kiểm tra sắc thái thực tế của bài báo (chặn bài thắng/vui khi từ khóa là thua ngược/bị loại)
            art_has_neg_defeat = bool(_ART_NEG_DEFEAT_RE.search(norm_combined))
            art_has_neg_injury = bool(_ART_NEG_INJURY_RE.search(norm_combined))
            art_has_pos_win = bool(_ART_POS_WIN_RE.search(norm_combined))

            contradicted = False
            if has_neg_defeat and not has_pos_win and art_has_pos_win and not art_has_neg_defeat:
                contradicted = True
            elif has_pos_win and not has_neg_defeat and art_has_neg_defeat and not art_has_pos_win:
                contradicted = True

            # Bước 1: Đếm từ khóa xuất hiện trực tiếp trong tiêu đề + trích đoạn + URL (kèm đồng nghĩa sự kiện)
            matched_kws, text_match_count = [], 0
            event_confirmed = 0
            for kw in selected_kws:
                is_event_kw = kw in event_kws
                if _keyword_matches_text(kw, norm_combined, combined_tokens):
                    if not (contradicted and is_event_kw):
                        matched_kws.append(kw)
                        text_match_count += 1
                        if is_event_kw:
                            event_confirmed = 1
                elif is_event_kw and not contradicted and _event_semantically_matches(kw, norm_combined):
                    matched_kws.append(kw)
                    text_match_count += 1
                    event_confirmed = 1

            # Kiểm tra trực tiếp bài có nhắc tên VĐV / giải đấu / môn thể thao trên tiêu đề-mô tả không
            has_visible_core = any(
                (k not in event_kws) and (k in matched_kws)
                for k in selected_kws
            )
            # Chặn bài y tế / thẩm mỹ / bạo lực học đường không hề nhắc tới VĐV hay môn thể thao
            if _NON_SPORTS_NOISE_RE.search(norm_combined) and not has_visible_core:
                continue
            # Nếu bài chỉ trùng từ khóa y tế/chấn thương mà không hề nhắc VĐV/môn thể thao và không phải truy vấn ngoặc kép tên VĐV -> loại
            if has_neg_injury and not has_visible_core and not m.get("quoted_verified") and not m["is_direct"]:
                continue

            # Bước 2: Cộng nhận khớp toàn văn từ truy vấn khóa chặt (chỉ cộng tên VĐV khi truy vấn thực sự khóa ngoặc kép)
            has_topic_overlap = (text_match_count >= 1) or bool(combined_tokens & all_kw_tokens)
            allow_fulltext_credit = (
                not contradicted
                and has_topic_overlap
                and m["best_verified_level"] >= 2
                and (has_visible_core or m.get("quoted_verified"))
            )
            if allow_fulltext_credit:
                for kw in m["best_verified_kws"]:
                    if kw not in selected_kws or kw in matched_kws:
                        continue
                    if _is_person_entity(kw) and not m.get("quoted_verified"):
                        continue
                    if len(matched_kws) < m["best_verified_level"]:
                        matched_kws.append(kw)

            # Kiểm tra khớp tiêu đề gốc từ hình ảnh
            m_title_clean = re.sub(r"\s+[|\-–—]\s+[^|\-–—]{2,35}$", "", m["title"]).strip() or m["title"]
            title_sim = _title_jaccard(m_title_clean, clean_title_hint) if clean_title_hint else 0.0
            m_title_tokens = set(_norm_tokens(m_title_clean))
            hint_cov = (len(hint_tokens & m_title_tokens) / len(hint_tokens)) if hint_tokens else 0.0
            is_exact_source = (
                m["is_direct"]
                or (not contradicted and ((title_sim >= 0.45) or (len(hint_tokens) >= 4 and hint_cov >= 0.60)))
            )

            if not matched_kws and not is_exact_source:
                continue

            # Thưởng lớn cho bài xác nhận rõ sự kiện (vd: thua ngược / thua sốc / dừng bước) trên tiêu đề
            event_bonus = 4.5 if (event_kws and event_confirmed) else 0.0
            if has_neg_defeat and not art_has_neg_defeat and not is_exact_source:
                event_bonus -= 2.0
            if has_neg_injury and not art_has_neg_injury and not is_exact_source:
                event_bonus -= 1.5
            if contradicted:
                event_bonus -= 5.0

            person_bonus = sum(1 for k in matched_kws if _is_person_entity(k)) * 0.65
            direct_bonus = 18.0 if m["is_direct"] else 0.0
            title_bonus = (8.0 + title_sim * 10.0) if is_exact_source else (title_sim * 3.0)

            final_score = (
                (len(matched_kws) * 2.5)
                + (text_match_count * 1.1)
                + person_bonus
                + event_bonus
                + m["rrf_score"]
                + direct_bonus
                + title_bonus
            )

            scored.append({
                "title": m["title"],
                "href": m["href"],
                "body": m["body"],
                "source": m["source"],
                "matched_keywords": matched_kws,
                "match_count": len(matched_kws),
                "total_keywords": total_kws,
                "_pin_source": 1 if m["is_direct"] else 0,
                "_exact_title_sim": (title_sim if is_exact_source else 0.0),
                "_event_ok": event_confirmed,
                "_not_contra": 0 if contradicted else 1,
                "_text_hits": text_match_count,
                "_score": final_score,
            })

        # Ghim ĐÚNG 1 bài có tiêu đề khớp sát nhất với tiêu đề hình ảnh lên vị trí #1
        best_idx, best_sim = -1, 0.0
        for idx, item in enumerate(scored):
            if item["_exact_title_sim"] > best_sim:
                best_sim = item["_exact_title_sim"]
                best_idx = idx
        if best_idx >= 0:
            scored[best_idx]["_pin_source"] = 1

        # Trong từng bậc: ưu tiên bài xác nhận rõ sự kiện & không trái nghĩa lên trên
        scored.sort(
            key=lambda x: (
                x["_pin_source"],
                x["match_count"],
                x["_event_ok"],
                x["_not_contra"],
                x["_text_hits"],
                x["_score"],
            ),
            reverse=True,
        )
        return scored

    scored_results = _score_all()

    # Dự phòng nhẹ nếu vẫn chưa đủ 12 bài
    if len(scored_results) < max_results:
        used_qs = {_strip_accents(t["query"]) for t in plan}
        fb_jobs = []
        for kw in selected_kws:
            q_cand = kw if _is_person_entity(kw) else f"{kw} thể thao"
            qk = _strip_accents(q_cand)
            if qk in used_qs:
                continue
            used_qs.add(qk)
            task = {
                "query": q_cand,
                "intent_kws": [kw],
                "weight": 0.85,
                "cascade_level": 1,
                "is_title_query": False,
                "strict_verified": False,
                "engines": ("google_news",),
                "per_query": 10,
            }
            fb_jobs.append((task, "google_news"))
            if len(fb_jobs) >= 3:
                break

        if fb_jobs:
            _ingest_batches(_execute_jobs(fb_jobs))
            scored_results = _score_all()

    final_list = _select_balanced_tiered_results(scored_results, max_results=max_results, total_kws=total_kws)
    # Dự phòng bằng tiêu đề sạch cho bài báo mới/ngoài bộ test nếu lượt tìm chính ra quá ít (< 3 bài)
    if len(final_list) < 3 and title_hint:
        clean_hint = " ".join(_sanitize_keyword(title_hint).split()[:10])
        if len(clean_hint.split()) >= 3:
            seen_u = {_normalize_url_key(x.get("href", "")) for x in final_list}
            seen_t = [x.get("title", "") for x in final_list]
            fb_items = _search_google_news_rss(f"{clean_hint} thể thao", max_items=max_results)
            for it in fb_items:
                u_key = _normalize_url_key(it.get("href", ""))
                if u_key in seen_u or any(_title_jaccard(it.get("title", ""), t) >= 0.72 for t in seen_t):
                    continue
                seen_u.add(u_key)
                seen_t.append(it.get("title", ""))
                final_list.append({
                    "title": it["title"],
                    "href": it["href"],
                    "body": it["body"],
                    "source": it["source"],
                    "matched_keywords": selected_kws[:1],
                    "match_count": 1 if selected_kws else 0,
                    "total_keywords": total_kws,
                })
                if len(final_list) >= max_results:
                    break
    for r in final_list:
        for tmp_key in ("_score", "_pin_source", "_exact_title_sim", "_event_ok", "_not_contra", "_text_hits"):
            r.pop(tmp_key, None)

    return selected_kws, final_list