import os
import tempfile
import cv2
import streamlit as st

from modules.ocr_tools import auto_correct_image, ocr_easyocr, ocr_tesseract
from modules.keyword_tools import (
    parse_article_structure,
    extract_keyword_groups,
    extract_keywords_keybert,
    extract_keywords_yake,
)
from modules.search_tool import search_related_articles

st.set_page_config(page_title="Tìm kiếm Báo Thể Thao qua Hình ảnh", layout="wide")

st.title("Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh")
st.caption("Đồ án 2 - Nhập môn Công nghệ Thông tin | Luồng xử lý: Hình ảnh -> Hiệu chỉnh & OCR -> Từ khóa trọng tâm -> Tìm kiếm xếp hạng")

with st.sidebar:
    st.header("Cấu hình Hệ thống")
    ocr_choice = st.selectbox("Công cụ OCR", ["Tesseract OCR", "EasyOCR"])
    kw_choice = st.selectbox("Công cụ Trích xuất Từ khóa", ["YAKE!", "KeyBERT"])
    num_kw_search = st.slider("Số từ khóa dùng để tìm kiếm", min_value=3, max_value=8, value=6)
    max_res = st.slider("Số bài báo hiển thị", min_value=5, max_value=12, value=8)
    show_deskew = st.checkbox("Hiển thị ảnh sau khi tự động hiệu chỉnh", value=True)

uploaded_file = st.file_uploader("Tải lên hình ảnh bài báo thể thao (.jpg, .png)", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    col1, col2 = st.columns([1, 1.35])

    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        tmp.write(uploaded_file.getbuffer())
        tmp_path = tmp.name

    with st.spinner("Đang kiểm tra góc chụp, hướng xoay, lật gương và hiệu chỉnh ảnh..."):
        corrected_bgr, angle, transform_notes = auto_correct_image(tmp_path)

    with col1:
        st.subheader("1. Hình ảnh đầu vào")
        st.image(uploaded_file, width="stretch")

        if show_deskew and transform_notes:
            corrected_rgb = cv2.cvtColor(corrected_bgr, cv2.COLOR_BGR2RGB)
            st.caption("Ảnh sau khi hiệu chỉnh tự động: " + " • ".join(transform_notes))
            st.image(corrected_rgb, width="stretch")

    with col2:
        with st.spinner(f"Đang nhận dạng văn bản ({ocr_choice})..."):
            if ocr_choice == "EasyOCR":
                raw_text = ocr_easyocr(tmp_path, precorrected_bgr=corrected_bgr)
            else:
                raw_text = ocr_tesseract(tmp_path, precorrected_bgr=corrected_bgr)

        st.subheader(f"2. Văn bản trích xuất ({ocr_choice})")

        if raw_text.strip():
            with st.spinner("Đang phân tách cấu trúc bài báo & lọc thông tin thừa..."):
                parsed = parse_article_structure(raw_text, fetch_url=True)

            if parsed["detected_title"]:
                st.info(f"Tiêu đề nhận diện: {parsed['detected_title']}")

            st.text_area("Nội dung bài báo đã làm sạch:", value=parsed["clean_body"] or raw_text, height=130)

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

            with st.spinner("Đang trích xuất các từ khóa trọng tâm..."):
                if kw_choice == "KeyBERT":
                    keywords = extract_keywords_keybert(raw_text, top_n=8, parsed=parsed)
                else:
                    keywords = extract_keywords_yake(raw_text, top_n=8, parsed=parsed)
                kw_groups = extract_keyword_groups(raw_text, parsed=parsed)

            st.subheader(f"3. Từ khóa trọng tâm ({kw_choice})")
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
                    used_kws, results = search_related_articles(
                        keywords=keywords,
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

    if os.path.exists(tmp_path):
        os.remove(tmp_path)