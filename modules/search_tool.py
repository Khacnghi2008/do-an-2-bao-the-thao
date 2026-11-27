from duckduckgo_search import DDGS

def search_related_articles(keywords: list[str], num_keywords: int = 4, max_results: int = 8) -> tuple[str, list[dict]]:
    """
    Ghép các từ khóa top đầu thành câu truy vấn và tìm kiếm trên DuckDuckGo.
    Trả về: (chuỗi truy vấn, danh sách kết quả trang đầu).
    """
    selected = keywords[:num_keywords]
    query = " ".join(selected)

    results = []
    with DDGS() as ddgs:
        search_gen = ddgs.text(query, region="vn-vi", max_results=max_results)
        if search_gen:
            for item in search_gen:
                results.append({
                    "title": item.get("title", "Không có tiêu đề"),
                    "href": item.get("href", ""),
                    "body": item.get("body", "")
                })
    return query, results