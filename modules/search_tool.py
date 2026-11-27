import re
from duckduckgo_search import DDGS

def _is_valid_vietnamese_or_english(text: str) -> bool:
    """Loại bỏ các kết quả rác chứa chữ Trung/Nhật/Hàn không liên quan."""
    return not bool(re.search(r'[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]', text))

def search_related_articles(keywords: list[str], num_keywords: int = 4, max_results: int = 8) -> tuple[str, list[dict]]:
    """
    Ghép các từ khóa cốt lõi thành câu truy vấn, tìm kiếm trên DuckDuckGo
    và lọc kết quả tin tức thể thao liên quan.
    """
    clean_kws = [k.strip() for k in keywords if not k.strip().isdigit() and len(k.strip()) > 2]
    selected = clean_kws[:num_keywords]
    query = " ".join(selected)

    results = []
    with DDGS() as ddgs:
        search_gen = ddgs.text(f"{query} thể thao", region="vn-vi", max_results=max_results + 4)
        if search_gen:
            for item in search_gen:
                title = item.get("title", "Không có tiêu đề")
                body = item.get("body", "")
                if _is_valid_vietnamese_or_english(title + " " + body):
                    results.append({
                        "title": title,
                        "href": item.get("href", ""),
                        "body": body
                    })
                if len(results) >= max_results:
                    break

        # Nếu truy vấn quá dài ra ít kết quả, tự động rút gọn còn 2 từ khóa mạnh nhất
        if len(results) < 3 and len(selected) >= 2:
            short_query = " ".join(selected[:2]) + " báo thể thao"
            search_gen_fb = ddgs.text(short_query, region="vn-vi", max_results=max_results)
            if search_gen_fb:
                for item in search_gen_fb:
                    title = item.get("title", "Không có tiêu đề")
                    body = item.get("body", "")
                    if _is_valid_vietnamese_or_english(title + " " + body):
                        results.append({
                            "title": title,
                            "href": item.get("href", ""),
                            "body": body
                        })
                    if len(results) >= max_results:
                        break

    return query, results