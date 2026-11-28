import html
import re
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text)).replace("đ", "d").replace("Đ", "D").lower()
    nfkd = unicodedata.normalize("NFKD", text)
    clean = "".join(c for c in nfkd if not unicodedata.combining(c))
    clean = re.sub(r"[^\w\s]", " ", clean)
    return " ".join(clean.split())


def _clean_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", str(raw))
    return " ".join(html.unescape(txt).split())


def _fetch_google_news_rss(query: str, limit: int = 8) -> list[dict]:
    """Tìm kiếm bài báo tiếng Việt qua Google News RSS (nhanh, ổn định trên Streamlit Cloud)."""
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
            source_name = source_el.text.strip() if source_el is not None and source_el.text else "Google News"

            # Bỏ tên báo lặp lại ở cuối tiêu đề Google News (vd: "Tiêu đề - Dân trí")
            if " - " in raw_title:
                parts = raw_title.rsplit(" - ", 1)
                if len(parts[1]) <= 35:
                    raw_title = parts[0].strip()
                    if source_name == "Google News":
                        source_name = parts[1].strip()

            desc = _clean_html(item.findtext("description", ""))
            if raw_title and link:
                results.append({
                    "title": raw_title,
                    "href": link,
                    "body": "" if _norm(desc).startswith(_norm(raw_title)[:30]) else desc[:220],
                    "source": source_name,
                })
    except Exception:
        pass
    return results


def _fetch_ddg(query: str, limit: int = 6) -> list[dict]:
    """Công cụ dự phòng qua DuckDuckGo nếu Google News RSS trả về ít bài."""
    results = []
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            for item in ddgs.text(query, region="vn-vi", max_results=limit) or []:
                title = (item.get("title") or "").strip()
                href = (item.get("href") or "").strip()
                body = (item.get("body") or "").strip()
                if title and href:
                    domain = urllib.parse.urlparse(href).netloc.replace("www.", "")
                    results.append({
                        "title": title,
                        "href": href,
                        "body": body[:220],
                        "source": domain or "Báo điện tử",
                    })
    except Exception:
        pass
    return results


def _match_keyword_in_text(kw: str, norm_text: str, text_tokens: set[str]) -> bool:
    """Kiểm tra từ khóa khớp đúng theo ranh giới từ (tránh khớp nhầm kiểu 'Danh Hoa' -> 'Vinh danh Hoa khôi')."""
    kw_norm = _norm(kw)
    if not kw_norm:
        return False

    # 1. Khớp nguyên cụm theo ranh giới từ
    if re.search(rf"(?<!\w){re.escape(kw_norm)}(?!\w)", norm_text):
        return True

    # 2. Nếu từ khóa dài >= 3 từ, cho phép khớp nếu trùng >= 70% số từ quan trọng
    kw_words = [w for w in kw_norm.split() if len(w) >= 2]
    if len(kw_words) >= 3:
        hit = sum(1 for w in kw_words if w in text_tokens)
        if hit / len(kw_words) >= 0.7:
            return True

    return False


def search_related_articles(
    keywords: list[str],
    num_keywords: int = 5,
    max_results: int = 8,
    title_hint: str = "",
    direct_source: dict = None,
) -> tuple[list[str], list[dict]]:
    """
    Truy vấn song song theo nhóm từ khóa kết hợp ngữ cảnh thể thao và xếp hạng từ cao xuống thấp.
    """
    used_kws = [k.strip() for k in keywords if k and k.strip()][:num_keywords]
    if not used_kws and not title_hint:
        return [], []

    # Xây dựng danh sách truy vấn thông minh (luôn ghép nhiều từ khóa hoặc neo chủ đề thể thao)
    queries = []
    if title_hint and len(title_hint.strip()) >= 15:
        queries.append(title_hint.strip())

    if len(used_kws) >= 3:
        queries.append(" ".join(used_kws[:4]))
        queries.append(" ".join(used_kws[:3]) + " thể thao")
        queries.append(f"{used_kws[0]} {used_kws[1]}")
        queries.append(f"{used_kws[0]} {used_kws[2]}")
        queries.append(f"{used_kws[1]} {used_kws[2]}")
    elif len(used_kws) == 2:
        queries.append(f"{used_kws[0]} {used_kws[1]}")
        queries.append(f"{used_kws[0]} {used_kws[1]} thể thao")
    elif len(used_kws) == 1:
        queries.append(f"{used_kws[0]} thể thao")

    # Loại bỏ truy vấn trùng lặp
    unique_queries = list(dict.fromkeys(q.strip() for q in queries if q.strip()))

    raw_items = []

    # Ưu tiên bài báo gốc nếu trích xuất được link thật từ ảnh
    if direct_source and direct_source.get("valid") and direct_source.get("url"):
        raw_items.append({
            "title": direct_source.get("fetched_title") or title_hint or "Bài báo gốc từ hình ảnh",
            "href": direct_source["url"],
            "body": direct_source.get("fetched_desc", ""),
            "source": "Nguồn gốc trong ảnh",
            "is_direct": True,
        })

    # Gọi song song Google News RSS
    with ThreadPoolExecutor(max_workers=5) as ex:
        futures = [ex.submit(_fetch_google_news_rss, q, 8) for q in unique_queries]
        for fut in as_completed(futures):
            raw_items.extend(fut.result())

    # Nếu kết quả còn ít, bổ sung từ DuckDuckGo bằng truy vấn tổng hợp chính
    if len(raw_items) < max_results and unique_queries:
        raw_items.extend(_fetch_ddg(unique_queries[0], limit=6))

    # Gộp trùng theo tiêu đề chuẩn hóa & URL, đồng thời chấm điểm khớp từ khóa
    title_hint_tokens = {w for w in _norm(title_hint).split() if len(w) >= 2} if title_hint else set()
    seen_keys = set()
    ranked = []

    for item in raw_items:
        t_norm = _norm(item["title"])
        if not t_norm or t_norm in seen_keys:
            continue
        seen_keys.add(t_norm)

        full_norm = f"{t_norm} {_norm(item.get('body', ''))}"
        full_tokens = set(full_norm.split())
        title_tokens = set(t_norm.split())

        if item.get("is_direct"):
            matched = list(used_kws)
            title_hits = len(used_kws)
        else:
            matched = [kw for kw in used_kws if _match_keyword_in_text(kw, full_norm, full_tokens)]
            title_hits = sum(1 for kw in used_kws if _match_keyword_in_text(kw, t_norm, title_tokens))

        hint_overlap = len(title_tokens & title_hint_tokens) if title_hint_tokens else 0

        # Loại bài hoàn toàn lạc đề (không khớp từ khóa nào và cũng không trùng tiêu đề)
        if not item.get("is_direct") and len(matched) == 0 and hint_overlap < 3:
            continue

        ranked.append({
            "title": item["title"],
            "href": item["href"],
            "body": item.get("body", ""),
            "source": item.get("source", "Báo điện tử"),
            "matched_keywords": matched,
            "match_count": len(matched),
            "total_keywords": len(used_kws),
            "_score": (
                1 if item.get("is_direct") else 0,
                len(matched),
                title_hits,
                hint_overlap,
            ),
        })

    # Sắp xếp ưu tiên khớp nhiều từ khóa nhất và khớp ngay trên tiêu đề bài báo
    ranked.sort(key=lambda x: x["_score"], reverse=True)

    # Nếu đã có đủ bài khớp >= 2 từ khóa thì bỏ các bài chỉ khớp mong manh 1 từ khóa
    strong = [r for r in ranked if r["match_count"] >= 2 or r["_score"][0] == 1]
    final_list = strong if len(strong) >= 3 else ranked

    for r in final_list:
        r.pop("_score", None)

    return used_kws, final_list[:max_results]