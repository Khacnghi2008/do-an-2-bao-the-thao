import os
import re
import html
import json
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from duckduckgo_search import DDGS
except Exception:
    DDGS = None

def _load_env_vars():
    """Đọc biến môi trường từ file .env (nếu có cấu hình khóa API tìm kiếm)."""
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_load_env_vars()

def _norm(text: str) -> str:
    """Chuẩn hóa không dấu, chữ thường để đối sánh độ khớp từ khóa chính xác."""
    text = str(text).replace("đ", "d").replace("Đ", "D").lower()
    nfkd = unicodedata.normalize("NFKD", text)
    no_acc = "".join(c for c in nfkd if not unicodedata.combining(c))
    return " ".join(re.sub(r'[^\w\s]', ' ', no_acc).split())

def _is_valid_language(text: str) -> bool:
    """Loại bỏ hoàn toàn kết quả rác tiếng Trung/Nhật/Hàn."""
    return not bool(re.search(r'[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]', text))

def _query_google_cse(query: str, max_results: int = 8) -> list[dict]:
    """Nguồn 1 (nếu có GOOGLE_API_KEY & GOOGLE_CX trong .env): Google Custom Search API trực tiếp."""
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    cx = os.environ.get("GOOGLE_CX", "").strip()
    if not api_key or not cx:
        return []

    params = urllib.parse.urlencode({
        "key": api_key,
        "cx": cx,
        "q": query,
        "hl": "vi",
        "gl": "vn",
        "num": min(10, max_results)
    })
    url = f"https://www.googleapis.com/customsearch/v1?{params}"
    results = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            for item in data.get("items", []):
                title = item.get("title", "")
                body = item.get("snippet", "")
                href = item.get("link", "")
                source = item.get("displayLink", "")
                if _is_valid_language(title + " " + body):
                    results.append({
                        "title": title,
                        "href": href,
                        "body": body,
                        "source": source,
                        "direct_url": True
                    })
    except Exception:
        pass
    return results

def _query_news_index(query: str, max_results: int = 8) -> list[dict]:
    """Nguồn 2 (mặc định miễn phí): Truy vấn ngầm chỉ mục tin tức Google tiếng Việt."""
    q_enc = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q_enc}&hl=vi&gl=VN&ceid=VN:vi"
    results = []
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        for item in root.findall(".//item")[:max_results]:
            raw_title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            source = (item.findtext("source") or "").strip()
            raw_desc = (item.findtext("description") or "").strip()

            # Bóc tách sạch tên tòa soạn ở cuối tiêu đề (vd: "... - Dân trí")
            if source and raw_title.endswith(f" - {source}"):
                title = raw_title[: -len(f" - {source}")].strip()
            else:
                title = raw_title

            # Làm sạch thẻ HTML trong đoạn mô tả
            desc_clean = html.unescape(re.sub(r'<[^>]+>', ' ', raw_desc))
            desc_clean = " ".join(desc_clean.split())
            if desc_clean.lower().startswith(title.lower()):
                desc_clean = ""

            if title and link and _is_valid_language(title + " " + desc_clean):
                results.append({
                    "title": title,
                    "href": link,
                    "body": desc_clean,
                    "source": source or "Báo điện tử",
                    "direct_url": False
                })
    except Exception:
        pass
    return results

def _query_direct_web(query: str, max_results: int = 6) -> list[dict]:
    """Nguồn 3 (bổ sung đường link trực tiếp của báo)."""
    if DDGS is None:
        return []
    results = []
    try:
        with DDGS() as ddgs:
            gen = ddgs.text(query, region="vn-vi", max_results=max_results)
            if gen:
                for item in gen:
                    title = item.get("title", "")
                    body = item.get("body", "")
                    href = item.get("href", "")
                    if title and href and _is_valid_language(title + " " + body):
                        domain = urllib.parse.urlparse(href).netloc.replace("www.", "")
                        results.append({
                            "title": title,
                            "href": href,
                            "body": body,
                            "source": domain,
                            "direct_url": True
                        })
    except Exception:
        pass
    return results

def _run_single_query(query: str, max_results: int = 8) -> list[dict]:
    """Thực thi 1 câu truy vấn ưu tiên nguồn Google trực tiếp -> chỉ mục tin tức -> web trực tiếp."""
    res = _query_google_cse(query, max_results=max_results)
    if res:
        return res
    news_res = _query_news_index(query, max_results=max_results)
    return news_res

def _check_kw_in_text(kw: str, haystack_norm: str) -> bool:
    """Kiểm tra 1 từ khóa có xuất hiện trong văn bản hay không (hỗ trợ khớp cụm từ >= 70%)."""
    kw_n = _norm(kw)
    if not kw_n:
        return False
    if kw_n in haystack_norm:
        return True
    kw_words = [w for w in kw_n.split() if len(w) >= 2]
    if len(kw_words) >= 2:
        h_words = set(haystack_norm.split())
        matched = sum(1 for w in kw_words if w in h_words)
        return (matched / len(kw_words)) >= 0.7
    return False

def search_related_articles(
    keywords: list[str],
    num_keywords: int = 5,
    max_results: int = 10,
    title_hint: str = "",
    direct_source: dict = None
) -> tuple[list[str], list[dict]]:
    """
    Tìm kiếm dựa trên TỪNG từ khóa riêng biệt kết hợp truy vấn trọng tâm,
    sau đó gộp kết quả và xếp hạng ưu tiên bài báo khớp NHIỀU từ khóa nhất lên đầu.
    """
    clean_kws = []
    seen_k = set()
    for k in keywords:
        k_s = str(k).strip()
        k_n = _norm(k_s)
        if k_s and len(k_s) >= 3 and not k_s.isdigit() and k_n not in seen_k:
            seen_k.add(k_n)
            clean_kws.append(k_s)
        if len(clean_kws) >= num_keywords:
            break

    if not clean_kws and title_hint:
        clean_kws = [title_hint]

    # Xây dựng danh sách truy vấn chạy song song:
    # 1. Truy vấn tiêu đề (nếu bắt được tiêu đề sạch)
    # 2. Truy vấn ghép 2 từ khóa mạnh nhất (để săn bài khớp tất cả)
    # 3. Truy vấn RIÊNG LẺ cho từng từ khóa
    queries_to_run = []
    if title_hint and len(title_hint.split()) >= 4:
        queries_to_run.append(("title", title_hint))
    if len(clean_kws) >= 2:
        queries_to_run.append(("combo", f"{clean_kws[0]} {clean_kws[1]}"))
    for kw in clean_kws:
        # Nếu từ khóa chỉ có 1 từ thì thêm ngữ cảnh "thể thao" để tránh lệch chủ đề
        q_kw = kw if len(kw.split()) >= 2 else f"{kw} thể thao"
        queries_to_run.append(("single", q_kw))

    raw_candidates = []

    # Nếu ảnh có in trực tiếp link bài báo gốc truy cập được -> đưa vào tập ứng viên
    if direct_source and direct_source.get("valid") and direct_source.get("fetched_title"):
        domain = urllib.parse.urlparse(direct_source["url"]).netloc.replace("www.", "")
        raw_candidates.append({
            "title": direct_source["fetched_title"],
            "href": direct_source["url"],
            "body": direct_source.get("fetched_desc", ""),
            "source": domain or "Bài báo gốc",
            "direct_url": True,
            "from_image_link": True
        })

    # Chạy song song toàn bộ truy vấn để tốc độ web vẫn nhanh (chỉ ~1.5 - 2.5 giây)
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(_run_single_query, q, 8) for _, q in queries_to_run]
        # Chạy kèm 1 truy vấn web trực tiếp cho cụm tốt nhất để lấy thêm đường link báo sạch
        if clean_kws:
            top_q = " ".join(clean_kws[:2]) + " thể thao"
            futures.append(executor.submit(_query_direct_web, top_q, 6))

        for fut in as_completed(futures):
            try:
                raw_candidates.extend(fut.result())
            except Exception:
                pass

    # Gộp trùng lặp theo tiêu đề chuẩn hóa (ưu tiên giữ link trực tiếp nếu trùng bài)
    dedup_map = {}
    for item in raw_candidates:
        t_key = _norm(item["title"])[:65]
        if not t_key:
            continue
        if t_key not in dedup_map:
            dedup_map[t_key] = item
        else:
            existing = dedup_map[t_key]
            # Ưu tiên bản có link trực tiếp (không qua trung gian) hoặc bản từ link gốc trong ảnh
            if item.get("from_image_link") or (item.get("direct_url") and not existing.get("direct_url")):
                if not item.get("body") and existing.get("body"):
                    item["body"] = existing["body"]
                dedup_map[t_key] = item

    # Chấm điểm từng bài báo theo số lượng từ khóa khớp
    scored = []
    for item in dedup_map.values():
        title_n = _norm(item["title"])
        full_n = _norm(f"{item['title']} {item.get('body', '')} {item.get('href', '')}")

        matched_kws = [kw for kw in clean_kws if _check_kw_in_text(kw, full_n)]
        title_matches = sum(1 for kw in clean_kws if _check_kw_in_text(kw, title_n))

        item["matched_keywords"] = matched_kws
        item["match_count"] = len(matched_kws)
        item["total_keywords"] = len(clean_kws)
        item["title_match_count"] = title_matches
        scored.append(item)

    # Xếp hạng:
    # 1. Bài gốc trích từ link trong ảnh (nếu có)
    # 2. Số lượng từ khóa khớp nhiều nhất (tất cả -> ít hơn)
    # 3. Số lượng từ khóa xuất hiện ngay trong tiêu đề
    # 4. Ưu tiên đường link trực tiếp của tòa soạn
    scored.sort(
        key=lambda x: (
            1 if x.get("from_image_link") else 0,
            x["match_count"],
            x["title_match_count"],
            1 if x.get("direct_url") else 0
        ),
        reverse=True
    )

    # Lọc ưu tiên bài khớp >= 1 từ khóa (chỉ lấy bài 0 khớp nếu tập kết quả quá ít)
    relevant = [x for x in scored if x["match_count"] > 0]
    final_results = relevant[:max_results] if relevant else scored[:max_results]

    return clean_kws, final_results