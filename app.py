import os
import tempfile
import streamlit as st

from modules.ocr_tools import auto_correct_image, ocr_easyocr
from modules.keyword_tools import (
    parse_article_structure,
    extract_keyword_groups,
    extract_keywords_keybert,
)
from modules.text_postprocess import (
    clean_ocr_raw_text,
    refine_keywords,
    refine_keyword_groups,
)
from modules.search_tool import search_related_articles

st.set_page_config(page_title="Tìm kiếm Báo Thể Thao qua Hình ảnh", layout="wide")

st.title("Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh")
st.caption("Đồ án 2 - Nhập môn Công nghệ Thông tin | Luồng xử lý: Hình ảnh -> Văn bản -> Từ khóa trọng tâm -> Tìm kiếm xếp hạng")


@st.cache_resource(show_spinner="Đang khởi tạo hệ thống lần đầu...")
def warmup_models():
    from modules.ocr_tools import get_easyocr_reader
    get_easyocr_reader()
    extract_keywords_keybert("bóng đá việt nam", top_n=1)
    return True


warmup_models()


@st.cache_data(show_spinner=False)
def process_uploaded_image(img_bytes: bytes, pipeline_version: str = "v3") -> dict:
    """Chạy ngầm hiệu chỉnh ảnh, OCR, làm sạch header in ấn và mở rộng tên riêng cho từ khóa."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        tmp.write(img_bytes)
        tmp_path = tmp.name

    try:
        corrected_bgr, _, _ = auto_correct_image(tmp_path)
        raw_text = ocr_easyocr(tmp_path, precorrected_bgr=corrected_bgr)
        if not raw_text.strip():
            return {"raw_text": "", "parsed": None, "keywords": [], "kw_groups": {}}

        # Bước 1: Loại bỏ dòng header in ấn (ngày giờ + tiêu đề cắt cụt) và dấu '_' rác trước khi phân tích
        cleaned_text, header_noise = clean_ocr_raw_text(raw_text)

        parsed = parse_article_structure(cleaned_text, fetch_url=False)
        existing_noise = list(parsed.get("noise_lines") or [])
        for nl in header_noise:
            if nl not in existing_noise:
                existing_noise.insert(0, nl)
        parsed["noise_lines"] = existing_noise

        # Bước 2: Rút từ khóa (lấy dư top_n=10 để sau khi khử trùng lặp mảnh cắt cụt vẫn đủ từ khóa chất lượng)
        raw_keywords = extract_keywords_keybert(cleaned_text, top_n=10, parsed=parsed)
        raw_groups = extract_keyword_groups(cleaned_text, parsed=parsed)

        # Bước 3: Tự động mở rộng tên riêng 4+ chữ bị cắt cụt và loại bỏ từ khóa mảnh/lỗi OCR bị bao hàm
        ref_source = (parsed.get("clean_body") or cleaned_text).strip()
        keywords = refine_keywords(raw_keywords, ref_source)
        kw_groups = refine_keyword_groups(raw_groups, ref_source)

        return {
            "raw_text": cleaned_text,
            "parsed": parsed,
            "keywords": keywords,
            "kw_groups": kw_groups,
        }
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@st.cache_data(show_spinner=False, ttl=600)
def cached_search(
    keywords_tuple: tuple[str, ...],
    num_keywords: int,
    max_results: int,
    title_hint: str,
    direct_source=None,
):
    """Lưu đệm kết quả tìm kiếm để thao tác đổi cấu hình trên web mượt hơn."""
    return search_related_articles(
        keywords=list(keywords_tuple),
        num_keywords=num_keywords,
        max_results=max_results,
        title_hint=title_hint,
        direct_source=direct_source,
    )


with st.sidebar:
    st.header("Cấu hình Hệ thống")
    num_kw_search = st.slider("Số từ khóa dùng để tìm kiếm", min_value=3, max_value=8, value=6)
    max_res = st.slider("Số bài báo hiển thị", min_value=5, max_value=12, value=8)

uploaded_file = st.file_uploader("Tải lên hình ảnh bài báo thể thao (.jpg, .png)", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    col1, col2 = st.columns([1, 1.35])

    with col1:
        st.subheader("1. Hình ảnh đầu vào")
        st.image(uploaded_file, width="stretch")

    with col2:
        with st.spinner("Đang nhận dạng văn bản và phân tích bài báo..."):
            data = process_uploaded_image(uploaded_file.getvalue(), pipeline_version="v3")

        raw_text = data["raw_text"]
        st.subheader("2. Văn bản trích xuất")

        if raw_text.strip():
            parsed = data["parsed"]
            keywords = data["keywords"]
            kw_groups = data["kw_groups"]

            st.text_area("Nội dung bài báo đã làm sạch:", value=parsed["clean_body"] or raw_text, height=150)

            if parsed["noise_lines"] or parsed["detected_urls"]:
                with st.expander("Thông tin phụ / siêu dữ liệu đã tự động tách lọc"):
                    if parsed["detected_urls"]:
                        st.write("**Liên kết trích dẫn phát hiện trong ảnh:**")
                        for u in parsed["detected_urls"]:
                            st.code(u, language=None)
                    if parsed["noise_lines"]:
                        st.write("**Dòng nhiễu đã bỏ qua (ngày giờ in, tên báo, tác giả...):**")
                        for nl in parsed["noise_lines"]:
                            st.caption(f"• {nl}")

            st.subheader("3. Từ khóa trọng tâm")
            if keywords:
                st.write(" • ".join([f"**`{kw}`**" for kw in keywords[:num_kw_search]]))

                group_labels = [
                    ("Cầu thủ / VĐV", kw_groups.get("athletes", [])),
                    ("Huấn luyện viên", kw_groups.get("coaches", [])),
                    ("Đối thủ", kw_groups.get("opponents", [])),
                    ("Giải đấu", kw_groups.get("tournaments", [])),
                    ("Môn thể thao / Đội tuyển", kw_groups.get("sports", [])),
                    ("Kết quả / Thắng thua", kw_groups.get("results", [])),
                    ("Tỉ số / Thành tích", kw_groups.get("scores", [])),
                    ("Thời gian", kw_groups.get("times", [])),
                ]
                non_empty_groups = [(lbl, vals) for lbl, vals in group_labels if vals]
                if non_empty_groups:
                    with st.expander("Phân loại chi tiết các nhóm từ khóa trọng tâm"):
                        for lbl, vals in non_empty_groups:
                            st.write(f"**{lbl}:** {', '.join(vals[:4])}")

                with st.spinner("Đang truy xuất và xếp hạng các bài báo thể thao liên quan..."):
                    used_kws, results = cached_search(
                        keywords_tuple=tuple(keywords),
                        num_keywords=num_kw_search,
                        max_results=max_res,
                        title_hint=parsed["detected_title"],
                        direct_source=parsed["url_info"],
                    )

                st.subheader("4. Bài báo liên quan (Ưu tiên khớp nhiều từ khóa nhất)")
                if results:
                    for idx, item in enumerate(results, start=1):
                        matched = item["matched_keywords"]
                        m_cnt = item["match_count"]
                        t_cnt = item["total_keywords"]
                        source_label = item.get("source", "Báo điện tử")

                        badge = f"Khớp {m_cnt}/{t_cnt} từ khóa"
                        if matched:
                            badge += f" ({', '.join(matched)})"

                        st.markdown(f"**{idx}. [{item['title']}]({item['href']})**")
                        st.caption(f"Nguồn: {source_label}  |  {badge}")
                        if item.get("body"):
                            st.write(item["body"])
                else:
                    st.warning("Chưa tìm thấy bài báo phù hợp. Bạn thử điều chỉnh số lượng từ khóa ở thanh bên trái.")
            else:
                st.warning("Không trích xuất được từ khóa nào từ văn bản.")
        else:
            st.error("Không nhận dạng được chữ nào trong ảnh. Vui lòng chọn ảnh có chữ rõ hơn.")