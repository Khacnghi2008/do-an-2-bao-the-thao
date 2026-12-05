import re
import unicodedata

VN_UPPER = "A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
VN_LOWER = "a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
VN_LETTERS = VN_UPPER + VN_LOWER

# Từ mở đầu câu phổ biến (không ghép ngược sang trái thành tên riêng)
_COMMON_SENTENCE_STARTERS = {
    "ở", "tại", "trong", "ngoài", "trên", "dưới", "từ", "đến", "về", "với",
    "theo", "sau", "trước", "khi", "nếu", "vì", "do", "nhưng", "tuy", "dù",
    "còn", "và", "hoặc", "hay", "là", "có", "đã", "đang", "sẽ", "cũng",
    "vẫn", "chỉ", "rất", "quá", "sang", "qua", "bằng", "của", "cho", "để",
    "đây", "đó", "này", "kia", "anh", "chị", "cô", "ông", "bà", "họ",
    "chúng", "tôi", "một", "hai", "ba", "bốn", "năm", "các", "những",
    "điều", "việc", "ngày", "tháng", "trận", "giải", "đội", "môn", "nữ",
    "nam", "vận", "kình", "cầu", "tay", "cơ", "thủ", "phục", "thắng", "thua",
}

# Dòng header in ấn trình duyệt (vd: "11/22/26. 10-20 AM Vận động viên...")
_BROWSER_PRINT_HEADER_RE = re.compile(
    r"^\s*\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\s*[,.\-|]?\s*\d{1,2}[:.\-]\d{2}\s*(?:AM|PM|SA|CH)\b",
    re.IGNORECASE,
)
_TIME_ONLY_PRINT_HEADER_RE = re.compile(r"^\s*\d{1,2}[:.\-]\d{2}\s*(?:AM|PM|SA|CH)\b", re.IGNORECASE)

_OCR_TYPO_FIXES = [
    (re.compile(r"\b([Vv])i[ệêe]t\s+năm\b"), r"\1iệt Nam"),
    (re.compile(r"\b([Vv])i[ệêe]t\s+Nar[mn]\b"), r"\1iệt Nam"),
    (re.compile(r"\bPara\s+Gam[ce]s?\b", re.IGNORECASE), "Para Games"),
    (re.compile(r"\b([Vv])an\s+động\s+viên\b"), r"\1ận động viên"),
    (re.compile(r"\b([Tt])hể\s+thaq\b"), r"\1hể thao"),
    (re.compile(r"\b([Cc])ơ\s+vua\b"), r"\1ờ vua"),
    (re.compile(r"\b([Pp])hvc\b"), r"\1hục"),
    (re.compile(r"\b([Bb])ong\s+chuyền\b"), r"\1óng chuyền"),
    # Sửa lỗi OCR đọc nhầm chữ 'l' thường thành 'I' hoa trước nguyên âm có dấu (vd: Iớn -> lớn, Iại -> lại)
    (re.compile(r"\bI([àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữự][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]*)\b"), r"l\1"),
]

# Dòng chỉ chứa ngày giờ xuất bản (hỗ trợ cả dạng có GMT+7 và chữ 'ngày')
_STANDALONE_DATE_RE = re.compile(
    r"^\s*(?:(?:thứ\s+(?:hai|ba|tư|năm|sáu|bảy|[2-7])|chủ\s+nhật)\s*[,|\-–]?\s*)?"
    r"(?:ngày\s+)?"
    r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}"
    r"(?:\s*[,|\-–]?\s*\d{1,2}[:.\-]\d{2}(?:\s*(?:AM|PM|SA|CH))?(?:\s*\(?GMT\s*[+\-]?\d+\)?)?)?\s*$",
    re.IGNORECASE,
)

# Dòng thanh điều hướng / nút chức năng / watermark trên báo điện tử
_WEB_UI_NOISE_RE = re.compile(
    r"^\s*(?:"
    r"Trang\s+chủ\b.*(?:Thể\s+thao|GMT|ngày|\d{1,2}[/.\-]\d{1,2})"
    r"|Sự\s+kiện\b.*(?:LUUBAI|LƯU\s*BÀI|CHIA\s*S[ẺE]|Thể\s+thao)"
    r"|.*(?:LUUBAI|LƯU\s*BÀI)\s+CHIA\s*S[ẺE]\b.*"
    r"|(?:THỂ\s+THAO|Thể\s+thao)(?:\s+Thể\s+thao\s+học\s+đường|\s+học\s+đường)?"
    r"|Q[DĐ]ND"
    r")\s*$",
    re.IGNORECASE,
)

_VN_SYLLABLE_POST_RE = re.compile(
    r"^(?:ngh|ng|nh|ch|tr|th|ph|kh|gh|gi|qu|[bcdghklmnprstvx])?"
    r"(?:[aeiouy]{1,3})"
    r"(?:ch|ng|nh|[cmnpt])?$"
)

_NO_EXPAND_RIGHT_WORDS = {
    "sự", "trang", "lưu", "chia", "tin", "ảnh", "nguồn", "tác", "xem",
    "đọc", "ngày", "thứ", "chủ", "thể", "thao", "video", "clip",
}

_NO_EXPAND_LEFT_WORDS = _COMMON_SENTENCE_STARTERS | {
    "lớn", "nhỏ", "mới", "cũ", "cao", "thấp", "mạnh", "yếu", "tốt",
    "đẹp", "nhanh", "chậm", "thêm", "hơn", "nhất", "ấy", "hẳn", "vừa",
    "được", "bị", "vào", "ra", "lên", "xuống", "qua", "lại",
}

def _strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text)).replace("đ", "d").replace("Đ", "D").lower()
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _norm_tokens(text: str) -> list[str]:
    clean = re.sub(r"[^\w\s]", " ", _strip_accents(text))
    return [t for t in clean.split() if t]


def _levenshtein_le1(a: str, b: str) -> bool:
    """Kiểm tra nhanh hai chuỗi ngắn chỉ lệch tối đa 1 ký tự."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        return sum(c1 != c2 for c1, c2 in zip(a, b)) <= 1
    short, long_ = (a, b) if la < lb else (b, a)
    i = j = diffs = 0
    while i < len(short) and j < len(long_):
        if short[i] == long_[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            j += 1
    return True


def _token_fuzzy_matches(tok_short: str, tok_long: str) -> bool:
    """
    Kiểm tra token ngắn có phải bản khớp, bản cắt cụt ở mép giấy, hoặc sai 1 ký tự OCR của token dài không.
    """
    if tok_short == tok_long:
        return True
    # Số liệu (năm, tỉ số, số huy chương) phải khớp tuyệt đối
    if tok_short.isdigit() or tok_long.isdigit():
        return False
    ls, ll = len(tok_short), len(tok_long)
    if ls < 2 or ll < 2:
        return False
    if tok_long.startswith(tok_short):
        return True
    # Tiền tố bị cắt cụt kèm lỗi OCR 1 ký tự ở chữ cuối (vd: 'gan' vs 'games')
    if ls >= 3 and ll >= ls:
        prefix = tok_long[:ls]
        if tok_short[0] == prefix[0] and _levenshtein_le1(tok_short, prefix):
            return True
    # Từ cùng cỡ sai 1 ký tự OCR (vd: 'thaq' vs 'thao', 'phvc' vs 'phuc')
    if ls >= 4 and ll >= 4 and tok_short[0] == tok_long[0] and _levenshtein_le1(tok_short, tok_long):
        return True
    return False


def _phrase_fuzzy_contained(short_phrase: str, long_phrase: str) -> bool:
    """Kiểm tra cụm ngắn có bị bao hàm (chính xác hoặc cắt cụt/mờ) trong cụm dài hơn không."""
    t_short = _norm_tokens(short_phrase)
    t_long = _norm_tokens(long_phrase)
    if not t_short or not t_long or len(t_short) > len(t_long):
        return False
    if len(t_short) == len(t_long) and t_short == t_long:
        return True

    matched = 0
    used_idx = set()
    for ts in t_short:
        for idx, tl in enumerate(t_long):
            if idx not in used_idx and _token_fuzzy_matches(ts, tl):
                used_idx.add(idx)
                matched += 1
                break
    return matched == len(t_short)


def _line_is_running_header_duplicate(cand_line: str, other_lines: list[str]) -> bool:
    """
    Phát hiện dòng tiêu đề in lặp/cắt cụt ở mép trang (cùng phần mở đầu và độ dài tương đương với dòng đầy đủ hơn).
    """
    t_cand = _norm_tokens(cand_line)
    if len(t_cand) < 4:
        return False
    for other in other_lines:
        t_other = _norm_tokens(other)
        if len(t_other) < len(t_cand) or len(t_other) > int(len(t_cand) * 1.6) + 2:
            continue
        if len(t_other) == len(t_cand) and len(other) <= len(cand_line):
            continue
        prefix_matches = sum(
            1 for a, b in zip(t_cand[:4], t_other[:4]) if _token_fuzzy_matches(a, b)
        )
        if prefix_matches < 3:
            continue
        hits = sum(1 for tc in t_cand if any(_token_fuzzy_matches(tc, to) for to in t_other))
        if hits / len(t_cand) >= 0.78:
            return True
    return False


def _levenshtein_dist(a: str, b: str, max_dist: int = 2) -> int:
    """Tính khoảng cách chỉnh sửa nhỏ giữa 2 chuỗi (dừng sớm nếu vượt max_dist)."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > max_dist:
        return max_dist + 1
    prev = list(range(lb + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        row_min = i
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            val = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
            curr.append(val)
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
        prev = curr
    return prev[lb]


def _harmonize_internal_proper_spelling(lines: list[str]) -> list[str]:
    """
    Đồng bộ chính tả nội bộ cho tên riêng nước ngoài bị OCR sai 1-2 ký tự ở dòng mờ
    (vd: Kazakhulan -> Kazakhstan, YANGU -> Yanggu) bằng phiên bản rõ hơn xuất hiện trong thân bài.
    Không đụng chạm âm tiết tiếng Việt để tránh gộp nhầm tên người Việt.
    """
    if len(lines) < 2:
        return lines

    token_stats = {}
    token_re = re.compile(rf"\b([{VN_UPPER}][{VN_LETTERS}]{{4,}})\b")

    for ln_idx, ln in enumerate(lines):
        for m in token_re.finditer(ln):
            word = m.group(1)
            norm = _strip_accents(word)
            if not norm.isalpha() or len(norm) < 5:
                continue
            # Bỏ qua âm tiết tiếng Việt chuẩn để không gộp nhầm tên Việt
            if _VN_SYLLABLE_POST_RE.match(norm):
                continue
            st = token_stats.setdefault(norm, {"forms": {}, "body_hits": 0, "total": 0})
            st["total"] += 1
            if ln_idx >= 1:
                st["body_hits"] += 1
            # Ưu tiên dạng viết hoa chữ cái đầu (Yanggu) hơn toàn chữ hoa (YANGU)
            form_weight = 2 if not word.isupper() else 1
            st["forms"][word] = st["forms"].get(word, 0) + form_weight

    norms = list(token_stats.keys())
    if len(norms) < 2:
        return lines

    def _quality(norm_key: str) -> tuple:
        st = token_stats[norm_key]
        geo_bonus = 1 if norm_key.endswith(("stan", "land", "sia", "nia", "ria", "lia", "gu", "kong", "pong")) else 0
        best_form = max(st["forms"].items(), key=lambda kv: kv[1])[0]
        mixed_bonus = 1 if not best_form.isupper() else 0
        return (st["body_hits"], geo_bonus, st["total"], mixed_bonus, len(norm_key))

    replacements = {}
    for i, a in enumerate(norms):
        for b in norms[i + 1:]:
            if a[:3] != b[:3] or abs(len(a) - len(b)) > 1:
                continue
            min_len = min(len(a), len(b))
            limit = 2 if min_len >= 7 else 1
            if _levenshtein_dist(a, b, max_dist=limit) <= limit:
                winner, loser = (a, b) if _quality(a) >= _quality(b) else (b, a)
                win_form = max(token_stats[winner]["forms"].items(), key=lambda kv: kv[1])[0]
                for bad_form in token_stats[loser]["forms"]:
                    replacements[bad_form] = win_form

    if not replacements:
        return lines

    out_lines = []
    for ln in lines:
        new_ln = ln
        for bad_form, good_form in replacements.items():
            new_ln = re.sub(rf"\b{re.escape(bad_form)}\b", good_form, new_ln)
        out_lines.append(new_ln)
    return out_lines


def clean_ocr_raw_text(raw_text: str) -> tuple[str, list[str]]:
    """
    Làm sạch tổng quát văn bản OCR trước khi tách cấu trúc và rút từ khóa:
    - Chuyển dấu gạch dưới rác thành khoảng trắng và sửa lỗi OCR hệ thống (gồm I -> l).
    - Lọc dòng header in ấn, ngày giờ GMT+7, dòng thanh công cụ web và tên tác giả ngay trước ngày giờ.
    - Loại bỏ dòng running-header lặp/cắt cụt ở mép trang và đồng bộ chính tả tên riêng nước ngoài nội bộ.
    """
    if not raw_text or not raw_text.strip():
        return "", []

    removed_noise = []
    lines = []
    for raw_ln in raw_text.splitlines():
        ln = unicodedata.normalize("NFC", raw_ln)
        ln = re.sub(rf"(?<=[{VN_LETTERS}0-9])_+(?=[{VN_LETTERS}0-9])", " ", ln)
        for pat, rep in _OCR_TYPO_FIXES:
            ln = pat.sub(rep, ln)
        ln = re.sub(r"\s+", " ", ln).strip()
        if ln:
            lines.append(ln)

    kept_stage1 = []
    total_lines = len(lines)
    for idx, ln in enumerate(lines):
        if (
            _BROWSER_PRINT_HEADER_RE.match(ln)
            or _TIME_ONLY_PRINT_HEADER_RE.match(ln)
            or _STANDALONE_DATE_RE.match(ln)
            or _WEB_UI_NOISE_RE.match(ln)
        ):
            removed_noise.append(ln)
            continue
        # Loại dòng chỉ chứa tên tác giả (2-3 từ viết hoa) nằm ngay phía trên dòng ngày giờ xuất bản
        if idx + 1 < total_lines and _STANDALONE_DATE_RE.match(lines[idx + 1]):
            words = ln.split()
            if 1 <= len(words) <= 3 and all(re.match(rf"^[{VN_UPPER}][{VN_LOWER}]+$", w) for w in words):
                removed_noise.append(ln)
                continue
        kept_stage1.append(ln)

    kept_stage2 = []
    n = len(kept_stage1)
    for idx, ln in enumerate(kept_stage1):
        is_edge = (idx < 3) or (idx >= n - 2)
        if is_edge and n >= 2:
            others = [kept_stage1[j] for j in range(n) if j != idx]
            if _line_is_running_header_duplicate(ln, others):
                removed_noise.append(ln)
                continue
        kept_stage2.append(ln)
    # Nối lại tên quốc gia/khu vực bị ngắt dòng ngay giữa cụm (vd: "...Bồ Đào\nNha." -> "...Bồ Đào Nha.")
    rejoined = []
    idx_r = 0
    while idx_r < len(kept_stage2):
        curr = kept_stage2[idx_r]
        if idx_r + 1 < len(kept_stage2):
            nxt = kept_stage2[idx_r + 1]
            if (
                (re.search(r"(?:Bồ\s+Đào|Tây\s+Ban)\s*$", curr, re.IGNORECASE) and re.match(r"^Nha\b", nxt, re.IGNORECASE))
                or (re.search(r"\bViệt\s*$", curr, re.IGNORECASE) and re.match(r"^Nam\b", nxt, re.IGNORECASE))
                or (re.search(r"\bĐông\s+Nam\s*$", curr, re.IGNORECASE) and re.match(r"^Á\b", nxt))
            ):
                rejoined.append(f"{curr} {nxt}")
                idx_r += 2
                continue
        rejoined.append(curr)
        idx_r += 1
    kept_stage2 = rejoined
    kept_stage2 = _harmonize_internal_proper_spelling(kept_stage2)
    _keep_acronyms = {
        "HCV", "HCB", "HCĐ", "HCD", "HLV", "CLB", "VĐV", "VDV", "AVC", "SEA",
        "ASEAN", "FIFA", "UEFA", "AFC", "NBA", "ATP", "WTA", "VPF", "BTC",
        "USD", "VN", "TP", "HCM", "TPHCM", "CR7", "U23", "U19", "U20", "F1",
    }
    norm_caps_lines = []
    for ln in kept_stage2:
        ws = ln.split()
        if 2 <= len(ws) <= 10 and all(w.isupper() or w.isdigit() for w in ws):
            norm_caps_lines.append(" ".join(w if w in _keep_acronyms else w.capitalize() for w in ws))
        else:
            norm_caps_lines.append(ln)
    kept_stage2 = norm_caps_lines

    cleaned = "\n".join(kept_stage2).strip()
    if not cleaned:
        return "\n".join(lines), []
    return cleaned, removed_noise
def _is_capitalized_proper_token(tok: str) -> bool:
    core = re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", tok)
    if not core:
        return False
    return bool(re.match(rf"^[{VN_UPPER}]", core))


def _is_year_token(tok: str) -> bool:
    core = re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", tok)
    return bool(re.fullmatch(r"(?:19|20)\d{2}", core))


def _strip_leading_junk_before_entity(kw: str) -> str:
    """Gọt từ thường/từ lỗi dính đầu tên riêng (vd: 'Iớn Dương Quốc Hoàng' -> 'Dương Quốc Hoàng')."""
    words = str(kw).split()
    while len(words) >= 3:
        first_clean = re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", words[0])
        if first_clean.lower() in _NO_EXPAND_LEFT_WORDS and _is_capitalized_proper_token(words[1]):
            words.pop(0)
        else:
            break
    return " ".join(words).strip()


def expand_truncated_proper_noun(keyword: str, source_text: str) -> str:
    """
    Khôi phục tên riêng/thực thể bị cắt cụt theo TỪNG DÒNG độc lập (tuyệt đối không nối xuyên qua \\n):
    - Mở rộng sang phải tối đa 2 từ viết hoa liền kề hoặc năm giải đấu (không nối từ giao diện web).
    - Mở rộng sang trái tối đa 1 từ nếu là tên riêng thiếu họ (chặn từ mở đầu câu/tính từ thường).
    """
    kw = _strip_leading_junk_before_entity(" ".join(str(keyword).split()).strip())
    if not kw or not source_text:
        return kw

    kw_words = kw.split()
    if not _is_capitalized_proper_token(kw_words[-1]):
        return kw

    norm_kw = [
        _strip_accents(re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", t))
        for t in kw_words
    ]
    klen = len(norm_kw)

    best_expansion = kw
    for line in source_text.splitlines():
        raw_tokens = line.split()
        if len(raw_tokens) < klen:
            continue
        norm_source = [
            _strip_accents(re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", t))
            for t in raw_tokens
        ]

        for i in range(len(norm_source) - klen + 1):
            if norm_source[i:i + klen] != norm_kw:
                continue

            matched_slice = raw_tokens[i:i + klen]
            if re.search(r"[,.;:!?)\]]$", matched_slice[-1]):
                continue

            # Mở rộng sang phải trong CÙNG MỘT DÒNG
            right_extra = []
            j = i + klen
            while j < len(raw_tokens) and len(right_extra) < 2:
                nxt = raw_tokens[j]
                if re.match(r"^[(\[\"'“]", nxt):
                    break
                nxt_core = re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", nxt)
                if not nxt_core or nxt_core.lower() in _NO_EXPAND_RIGHT_WORDS:
                    break
                if _is_capitalized_proper_token(nxt_core) or _is_year_token(nxt_core):
                    right_extra.append(nxt_core)
                    if re.search(r"[,.;:!?)\]]$", nxt):
                        break
                    j += 1
                else:
                    break

            # Mở rộng sang trái tối đa 1 từ trong CÙNG MỘT DÒNG nếu toàn cụm là tên riêng thiếu họ
            left_extra = []
            if all(_is_capitalized_proper_token(w) for w in kw_words) and i > 0:
                prev = raw_tokens[i - 1]
                if not re.search(r"[,.;:!?(\[\"'“]$", prev):
                    prev_core = re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", prev)
                    if (
                        len(prev_core) >= 2
                        and _is_capitalized_proper_token(prev_core)
                        and prev_core.lower() not in _NO_EXPAND_LEFT_WORDS
                    ):
                        left_extra.append(prev_core)

            clean_mid = [re.sub(rf"^[^{VN_LETTERS}0-9]+|[^{VN_LETTERS}0-9]+$", "", t) for t in matched_slice]
            candidate = _strip_leading_junk_before_entity(" ".join(left_extra + clean_mid + right_extra).strip())
            cand_len = len(candidate.split())
            if cand_len <= 5 and cand_len > len(best_expansion.split()):
                best_expansion = candidate

    return best_expansion


def refine_keywords(keywords: list[str], source_text: str) -> list[str]:
    """Mở rộng tên riêng bị cắt cụt an toàn và loại bỏ mảnh cắt cụt bị bao hàm."""
    if not keywords:
        return []

    expanded = [
        _strip_leading_junk_before_entity(expand_truncated_proper_noun(kw, source_text))
        for kw in keywords
        if str(kw).strip()
    ]
    expanded = [kw for kw in expanded if kw]

    keep = []
    for idx, cand in enumerate(expanded):
        cand_len = len(_norm_tokens(cand))
        is_subsumed = False
        for jdx, other in enumerate(expanded):
            if idx == jdx:
                continue
            other_len = len(_norm_tokens(other))
            if other_len > cand_len and (other_len <= 8 or cand_len <= 1) and _phrase_fuzzy_contained(cand, other):
                is_subsumed = True
                break
        if is_subsumed:
            continue

        duplicate_found = False
        for k_i, existing in enumerate(keep):
            if _phrase_fuzzy_contained(cand, existing):
                duplicate_found = True
                break
            if _phrase_fuzzy_contained(existing, cand):
                if len(_norm_tokens(cand)) > len(_norm_tokens(existing)) and len(_norm_tokens(cand)) <= 8:
                    keep[k_i] = cand
                duplicate_found = True
                break
        if not duplicate_found:
            keep.append(cand)

    return keep

def refine_keyword_groups(kw_groups: dict, source_text: str) -> dict:
    """Áp dụng chuẩn hóa mở rộng tên riêng & khử mảnh cắt cụt cho toàn bộ nhóm từ khóa phân loại."""
    if not isinstance(kw_groups, dict):
        return {}
    out = {}
    for k, vals in kw_groups.items():
        out[k] = refine_keywords(vals, source_text) if isinstance(vals, list) else vals
    return out