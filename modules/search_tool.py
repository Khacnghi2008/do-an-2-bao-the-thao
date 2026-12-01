import html
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

TRUSTED_VN_NEWS_DOMAINS = {
    "dantri.com.vn": "Báo Dân trí",
    "vnexpress.net": "VnExpress",
    "tuoitre.vn": "Báo Tuổi Trẻ",
    "thanhnien.vn": "Báo Thanh Niên",
    "vietnamnet.vn": "VietNamNet",
    "laodong.vn": "Báo Lao Động",
    "tienphong.vn": "Báo Tiền Phong",
    "thethao247.vn": "Thể Thao 247",
    "bongdaplus.vn": "Bóng Đá+",
    "webthethao.vn": "Webthethao",
    "vtv.vn": "VTV News",
    "vov.vn": "VOV",
    "nhandan.vn": "Báo Nhân Dân",
    "nld.com.vn": "Báo Người Lao Động",
    "sggp.org.vn": "Báo SGGP",
    "plo.vn": "Báo Pháp Luật TP.HCM",
    "24h.com.vn": "24h",
    "thethaovanhoa.vn": "Thể thao & Văn hóa",
    "baotintuc.vn": "Báo Tin Tức",
    "znews.vn": "Znews",
    "tdtt.gov.vn": "Cục TDTT Việt Nam",
}

_DETAIL_ONLY_RE = re.compile(
    r"^(?:t[ỷỉ]\s+số\s+\d+-\d+|\d+-\d+|ngày\s+\d+/\d+|tháng\s+\d+|năm\s+\d{4}|\d+/\d+(?:/\d+)?|\d+\s+phút.*)$",
    re.IGNORECASE,
)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text)).replace("đ", "d").replace("Đ", "D").lower()
    nfkd = unicodedata.normalize("NFKD", text)
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    clean = re.sub(r"[^\w\s]", " ", clean)
    return " ".join(clean.split())


def _clean_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", str(raw))
    return " ".join(html.unescape(txt).split())


def _sanitize_source_label(source_name: str, href: str = "") -> str:
    """Đảm bảo nhãn nguồn hiển thị luôn là tên tòa soạn báo, không bao giờ lộ tên máy tìm kiếm."""
    domain = urllib.parse.urlparse(href).netloc.lower().replace("www.", "") if href else ""
    for dom_key, nice_name in TRUSTED_VN_NEWS_DOMAINS.items():
        if dom_key in domain:
            return nice_name

    src = str(source_name or "").strip()
    if src and not re.search(r"google|bing|duckduckgo|yahoo", src, flags=re.IGNORECASE):
        return src

    if domain and not re.search(r"google|bing|duckduckgo|yahoo", domain, flags=re.IGNORECASE):
        return domain

    return "Báo điện tử"


def _is_direct_publisher_url(href: str) -> bool:
    if not href:
        return False
    dom = urllib.parse.urlparse(href).netloc.lower()
    return bool(dom) and not re.search(r"google\.|bing\.|duckduckgo\.|yahoo\.", dom)


def _fetch_google_cse_api(query: str, limit: int = 8) -> list[dict]:
    """Chạy ngầm Google Custom Search JSON API nếu có cấu hình key trong môi trường."""
    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    cx = os.getenv("GOOGLE_CX", "").strip()
    if not api_key or not cx or not query.strip():
        return []
    results = []
    try:
        params = urllib.parse.urlencode({
            "key": api_key,
            "cx": cx,
            "q": query.strip(),
            "hl": "vi",
            "gl": "vn",
            "num": min(limit, 10),
        })
        url = f"https://www.googleapis.com/customsearch/v1?{params}"
        with urllib.request.urlopen(url, timeout=4.5) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for item in payload.get("items", []):
            title = _clean_html(item.get("title", ""))
            link = (item.get("link") or "").strip()
            snippet = _clean_html(item.get("snippet", ""))
            if title and link:
                results.append({
                    "title": title,
                    "href": link,
                    "body": snippet[:220],
                    "source": _sanitize_source_label("", link),
                })
    except Exception:
        pass
    return results


def _fetch_google_web_direct(query: str, limit: int = 8) -> list[dict]:
    """Truy vấn ngầm trang tìm kiếm Google lấy link báo chí trực tiếp (tự bỏ qua nếu bị giới hạn IP)."""
    results = []
    if not query.strip():
        return results
    try:
        params = urllib.parse.urlencode({
            "q": query.strip(),
            "hl": "vi",
            "gl": "vn",
            "num": min(limit + 2, 10),
            "gbv": "1",
        })
        url = f"https://www.google.com/search?{params}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            page_html = resp.read(250000).decode("utf-8", errors="ignore")

        # Trích xuất link bài báo trực tiếp dạng /url?q=https://...
        matches = re.findall(
            r'<a[^>]+href="/url\?q=(https?://[^"&]+)[^"]*"[^>]*>(.*?)</a>',
            page_html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        for raw_href, raw_inner in matches:
            href = urllib.parse.unquote(raw_href).strip()
            if not _is_direct_publisher_url(href):
                continue
            title = _clean_html(raw_inner)
            if len(title) < 15:
                continue
            results.append({
                "title": title[:160],
                "href": href,
                "body": "",
                "source": _sanitize_source_label("", href),
            })
            if len(results) >= limit:
                break
    except Exception:
        pass
    return results


def _fetch_google_news_index(query: str, limit: int = 10) -> list[dict]:
    """Truy xuất chỉ mục tin tức báo chí tiếng Việt của Google (ổn định cao trên máy chủ đám mây)."""
    results = []
    if not query.strip():
        return results
    encoded_q = urllib.parse.quote(query.strip())
    url = f"https://news.google.com/rss/search?q={encoded_q}&hl=vi&gl=VN&ceid=VN:vi"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:limit]:
            raw_title = _clean_html(item.findtext("title", ""))
            link = (item.findtext("link", "") or "").strip()
            source_el = item.find("source")
            pub_url = source_el.attrib.get("url", "") if source_el is not None else ""
            raw_source = source_el.text.strip() if source_el is not None and source_el.text else ""

            if " - " in raw_title:
                parts = raw_title.rsplit(" - ", 1)
                if len(parts[1]) <= 40:
                    raw_title = parts[0].strip()
                    if not raw_source:
                        raw_source = parts[1].strip()

            source_label = _sanitize_source_label(raw_source, pub_url)
            desc = _clean_html(item.findtext("description", ""))
            body = "" if _norm(desc).startswith(_norm(raw_title)[:28]) else desc[:220]
            if raw_title and link:
                results.append({
                    "title": raw_title,
                    "href": link,
                    "body": body,
                    "source": source_label,
                })
    except Exception:
        pass
    return results


def _fetch_direct_news_feed(query: str, limit: int = 8) -> list[dict]:
    """Nguồn tin tức dự phòng trả về thẳng đường dẫn báo gốc tiếng Việt."""
    results = []
    if not query.strip():
        return results
    encoded_q = urllib.parse.quote(query.strip())
    url = f"https://www.bing.com/news/search?q={encoded_q}&format=rss&mkt=vi-VN"
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=4.5) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:limit]:
            title = _clean_html(item.findtext("title", ""))
            raw_link = (item.findtext("link", "") or "").strip()
            desc = _clean_html(item.findtext("description", ""))
            # Giải mã link báo gốc trực tiếp từ tham số url=
            parsed_qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_link).query)
            direct_link = parsed_qs.get("url", [raw_link])[0]
            if title and direct_link and _is_direct_publisher_url(direct_link):
                results.append({
                    "title": title,
                    "href": direct_link,
                    "body": desc[:220],
                    "source": _sanitize_source_label("", direct_link),
                })
    except Exception:
        pass
    return results


def _fetch_ddg_backup(query: str, limit: int = 6) -> list[dict]:
    """Công cụ dự phòng bổ sung link báo trực tiếp."""
    results = []
    try:
        from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            for item in ddgs.text(query, region="vn-vi", max_results=limit) or []:
                title = (item.get("title") or "").strip()
                href = (item.get("href") or "").strip()
                body = (item.get("body") or "").strip()
                if title and href and _is_direct_publisher_url(href):
                    results.append({
                        "title": title,
                        "href": href,
                        "body": body[:220],
                        "source": _sanitize_source_label("", href),
                    })
    except Exception:
        pass
    return results


def _match_keyword_in_text(kw: str, norm_text: str, text_tokens: set[str]) -> bool:
    kw_norm = _norm(kw)
    if not kw_norm:
        return False

    # Với từ khóa kiểu "tỉ số 7-4", kiểm tra luôn phần "7 4"
    kw_core = re.sub(r"^(?:ty|ti)\s+so\s+", "", kw_norm)
    if re.search(rf"(?<!\w){re.escape(kw_core)}(?!\w)", norm_text):
        return True

    kw_words = [w for w in kw_core.split() if len(w) >= 2]
    if len(kw_words) >= 2:
        hit = sum(1 for w in kw_words if w in text_tokens)
        threshold = 0.65 if len(kw_words) >= 3 else 0.99
        if hit / len(kw_words) >= threshold:
            return True

    return False


def _is_trusted_source(source_label: str, href: str) -> bool:
    dom = urllib.parse.urlparse(href).netloc.lower().replace("www.", "") if href else ""
    if any(k in dom for k in TRUSTED_VN_NEWS_DOMAINS):
        return True
    s_norm = _norm(source_label)
    return any(_norm(v) in s_norm or s_norm in _norm(v) for v in TRUSTED_VN_NEWS_DOMAINS.values())


def search_related_articles(
    keywords: list[str],
    num_keywords: int = 6,
    max_results: int = 8,
    title_hint: str = "",
    direct_source: dict = None,
) -> tuple[list[str], list[dict]]:
    """
    Tìm kiếm bài báo liên quan qua chỉ mục tin tức tổng hợp (chạy ngầm, không lộ tên công cụ tìm kiếm)
    và xếp hạng theo độ khớp từ khóa từ cao xuống thấp.
    """
    used_kws = [k.strip() for k in keywords if k and k.strip()][:num_keywords]
    if not used_kws and not title_hint:
        return [], []

    # Tách từ khóa lõi (VĐV, giải đấu, môn, kết quả) khỏi từ khóa chi tiết hẹp (tỉ số, ngày ngắn)
    core_kws = [k for k in used_kws if not _DETAIL_ONLY_RE.match(k)]
    if not core_kws:
        core_kws = list(used_kws)

    # Xây dựng các truy vấn bổ trợ từ đặc hiệu đến mở rộng
    queries = []
    if title_hint and len(title_hint.strip()) >= 16:
        queries.append(title_hint.strip())

    if len(core_kws) >= 3:
        queries.append(" ".join(core_kws[:3]))
        queries.append(f"{core_kws[0]} {core_kws[1]}")
        queries.append(f"{core_kws[0]} {core_kws[2]}")
        queries.append(f"{core_kws[1]} {core_kws[2]}")
    elif len(core_kws) == 2:
        queries.append(f"{core_kws[0]} {core_kws[1]}")
        queries.append(f"{core_kws[0]} {core_kws[1]} thể thao")
    elif len(core_kws) == 1:
        queries.append(f"{core_kws[0]} thể thao")

    if len(core_kws) >= 4:
        queries.append(f"{core_kws[0]} {core_kws[3]}")

    # Truy vấn mở rộng cho 2 thực thể mạnh nhất phòng trường hợp 1 từ khóa bị lệch dấu OCR
    for kw in core_kws[:2]:
        if len(kw.split()) >= 2:
            queries.append(f"{kw} thể thao")

    unique_queries = list(dict.fromkeys(q.strip() for q in queries if q.strip()))[:6]

    raw_items = []

    if direct_source and direct_source.get("valid") and direct_source.get("url"):
        raw_items.append({
            "title": direct_source.get("fetched_title") or title_hint or "Bài báo gốc từ hình ảnh",
            "href": direct_source["url"],
            "body": direct_source.get("fetched_desc", ""),
            "source": _sanitize_source_label("Nguồn gốc trong ảnh", direct_source["url"]),
            "is_direct": True,
        })

    # Chạy song song: chỉ mục Google News + Google Web + Nguồn báo trực tiếp
    tasks = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for idx, q in enumerate(unique_queries):
            tasks.append(ex.submit(_fetch_google_news_index, q, 10))
            if idx < 2:
                tasks.append(ex.submit(_fetch_direct_news_feed, q, 8))
            if idx == 0:
                tasks.append(ex.submit(_fetch_google_cse_api, q, 8))
                tasks.append(ex.submit(_fetch_google_web_direct, q, 6))

        for fut in as_completed(tasks):
            try:
                raw_items.extend(fut.result())
            except Exception:
                pass

    # Bổ sung DuckDuckGo nếu số lượng bài còn ít
    if len(raw_items) < max_results and unique_queries:
        raw_items.extend(_fetch_ddg_backup(unique_queries[0], limit=6))

    # Gộp trùng theo tiêu đề chuẩn hóa — luôn ưu tiên giữ link báo gốc trực tiếp
    merged_by_title = {}
    for item in raw_items:
        t_norm = _norm(item.get("title", ""))
        if not t_norm or len(t_norm) < 10:
            continue
        existing = merged_by_title.get(t_norm)
        if existing is None:
            merged_by_title[t_norm] = item
        else:
            # Ưu tiên giữ bản có is_direct hoặc link báo gốc trực tiếp
            if item.get("is_direct"):
                merged_by_title[t_norm] = item
            elif not existing.get("is_direct") and _is_direct_publisher_url(item.get("href", "")) and not _is_direct_publisher_url(existing.get("href", "")):
                merged_by_title[t_norm] = item

    title_hint_tokens = {w for w in _norm(title_hint).split() if len(w) >= 2} if title_hint else set()
    all_kw_tokens = {w for kw in used_kws for w in _norm(kw).split() if len(w) >= 2}
    ranked = []

    for t_norm, item in merged_by_title.items():
        body = item.get("body", "")
        full_norm = f"{t_norm} {_norm(body)}"
        full_tokens = set(full_norm.split())
        title_tokens = set(t_norm.split())

        if item.get("is_direct"):
            matched = list(used_kws)
            title_hits = len(used_kws)
        else:
            matched = [kw for kw in used_kws if _match_keyword_in_text(kw, full_norm, full_tokens)]
            title_hits = sum(1 for kw in used_kws if _match_keyword_in_text(kw, t_norm, title_tokens))

        hint_overlap = len(title_tokens & title_hint_tokens) if title_hint_tokens else 0
        token_overlap = len(full_tokens & all_kw_tokens)
        is_trusted = 1 if _is_trusted_source(item.get("source", ""), item.get("href", "")) else 0
        is_direct_url = 1 if _is_direct_publisher_url(item.get("href", "")) else 0

        ranked.append({
            "title": item["title"],
            "href": item["href"],
            "body": body,
            "source": _sanitize_source_label(item.get("source", ""), item.get("href", "")),
            "matched_keywords": matched,
            "match_count": len(matched),
            "total_keywords": len(used_kws),
            "_score": (
                1 if item.get("is_direct") else 0,
                len(matched),
                title_hits,
                token_overlap,
                hint_overlap,
                is_trusted,
                is_direct_url,
            ),
        })

    ranked.sort(key=lambda x: x["_score"], reverse=True)

    # Phân tầng chất lượng: ưu tiên bài khớp >= 2 từ khóa, fallback >= 1, cuối cùng lấy theo token_overlap
    tier2 = [r for r in ranked if r["match_count"] >= 2 or r["_score"][0] == 1]
    tier1 = [r for r in ranked if r["match_count"] >= 1 or r["_score"][3] >= 3]
    if len(tier2) >= 3:
        final_list = tier2
    elif tier1:
        final_list = tier1
    else:
        final_list = [r for r in ranked if r["_score"][3] >= 2]

    for r in final_list:
        r.pop("_score", None)

    return used_kws, final_list[:max_results]