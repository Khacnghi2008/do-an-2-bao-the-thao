import os
import tempfile
import streamlit as st

from modules.ocr_tools import ocr_easyocr, ocr_tesseract
from modules.keyword_tools import extract_keywords_keybert, extract_keywords_yake
from modules.search_tool import search_related_articles

st.set_page_config(page_title="Tìm kiếm Báo Thể Thao qua Hình ảnh", layout="wide")

st.title("Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh")
st.caption("Đồ án 2 - Nhập môn Công nghệ Thông tin | Luồng xử lý: Ảnh -> OCR -> Từ khóa -> Search Engine")

# Thanh bên trái cho phép giảng viên chọn/đổi công cụ trực tiếp khi demo
with st.sidebar:
    st.header("Cấu hình Hệ thống")
    ocr_choice = st.selectbox("Công cụ OCR (Mặc định: tốt nhất)", ["EasyOCR", "Tesseract OCR"])
    kw_choice = st.selectbox("Công cụ Từ khóa (Mặc định: tốt nhất)", ["KeyBERT", "YAKE!"])
    num_kw_search = st.slider("Số từ khóa dùng để tìm kiếm", min_value=2, max_value=6, value=4)
    max_res = st.slider("Số kết quả hiển thị (Trang đầu)", min_value=5, max_value=10, value=8)

uploaded_file = st.file_uploader("Tải lên hình ảnh bài báo thể thao (.jpg, .png)", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    col1, col2 = st.columns([1, 1.2])

    with col1:
        st.subheader("1. Hình ảnh đầu vào")
        st.image(uploaded_file, use_container_width=True)

    # Lưu ảnh tạm để đưa vào thư viện OCR
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        tmp.write(uploaded_file.getbuffer())
        tmp_path = tmp.name

    with col2:
        with st.spinner("Đang đọc chữ từ ảnh (OCR)..."):
            if ocr_choice == "EasyOCR":
                extracted_text = ocr_easyocr(tmp_path)
            else:
                extracted_text = ocr_tesseract(tmp_path)

        st.subheader(f"2. Văn bản trích xuất ({ocr_choice})")
        st.text_area("Nội dung đọc được:", value=extracted_text, height=130)

        if extracted_text.strip():
            with st.spinner("Đang rút từ khóa cốt lõi..."):
                if kw_choice == "KeyBERT":
                    keywords = extract_keywords_keybert(extracted_text, top_n=8)
                else:
                    keywords = extract_keywords_yake(extracted_text, top_n=8)

            st.subheader(f"3. Từ khóa trích xuất ({kw_choice})")
            st.write(", ".join([f"**`{kw}`**" for kw in keywords]))

            with st.spinner("Đang tìm kiếm các bài báo liên quan..."):
                query, results = search_related_articles(keywords, num_keywords=num_kw_search, max_results=max_res)

            st.subheader("4. Kết quả tìm kiếm liên quan (Trang đầu)")
            st.info(f"Câu truy vấn gửi đi: **{query}**")

            if results:
                for idx, item in enumerate(results, start=1):
                    st.markdown(f"**{idx}. [{item['title']}]({item['href']})**")
                    st.caption(item["body"])
            else:
                st.warning("Không tìm thấy kết quả phù hợp. Hãy thử giảm số từ khóa ở thanh bên trái.")
        else:
            st.error("Không nhận dạng được chữ nào trong ảnh. Vui lòng chọn ảnh có chữ rõ hơn.")

    # Xóa file tạm sau khi xử lý xong
    if os.path.exists(tmp_path):
        os.remove(tmp_path)