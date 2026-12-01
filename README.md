# Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh

**Đồ án 2 — Nhập môn Công nghệ Thông tin**  
Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên — ĐHQG-HCM

- **Ứng dụng trực tuyến (Streamlit Cloud):** [https://do-an-2-bao-the-thao.streamlit.app](https://do-an-2-bao-the-thao.streamlit.app)
- **Kho lưu trữ mã nguồn:** [https://github.com/khacnghi2008/do-an-2-bao-the-thao](https://github.com/khacnghi2008/do-an-2-bao-the-thao)

---

## 1. Giới thiệu đề tài

Hệ thống giải quyết bài toán truy xuất tin tức báo chí thể thao trực tiếp từ hình ảnh chụp (báo giấy, ảnh chụp màn hình bài báo điện tử, bản tin thể thao) theo quy trình khép kín 4 giai đoạn:

```text
Hình ảnh đầu vào ──▶ Tiền xử lý hình học & OCR ──▶ Phân tách cấu trúc & Từ khóa trọng tâm ──▶ Truy vấn & Xếp hạng bài báo
```

### Các tính năng cốt lõi đã hoàn thiện
1. **Tiền xử lý ảnh & Nhận dạng văn bản (`modules/ocr_tools.py`):**
   - Tự động kéo phẳng góc chụp xéo phối cảnh (`warpPerspective`), căn thẳng dòng chữ mọi góc nghiêng (`-88°` đến `+88°`), cắt gọn khung trang báo khỏi nền tối.
   - Tự động nhận diện và hiệu chỉnh ảnh bị **lật ngược qua gương**, **xoay ngược 180°** hoặc **xoay ngang 90°/270°**.
   - Che vùng ảnh minh họa tối đặc bằng *Morphological Closing* và cân bằng nền giấy để giữ nguyên dấu tiếng Việt ở chữ in nghiêng.
   - Hỗ trợ chuyển đổi trực tiếp giữa **Tesseract OCR** (`vie+eng`) và **EasyOCR** (học sâu, gom dòng theo tọa độ, cơ chế *lazy loading* tối ưu bộ nhớ).
2. **Phân tách cấu trúc & Trích xuất từ khóa trọng tâm (`modules/keyword_tools.py`):**
   - Tự động lọc bỏ siêu dữ liệu nhiễu (URL, ngày giờ in trình duyệt, tên tòa soạn, tên tác giả, chú thích nguồn ảnh, watermark chìm) và hỗ trợ lấy tiêu đề gốc từ đường dẫn trích dẫn trong ảnh.
   - Trích xuất và sắp xếp từ khóa theo **8 nhóm trọng tâm báo thể thao**: *Cầu thủ/VĐV chính, Huấn luyện viên (HLV), Đối thủ trực tiếp, Giải đấu, Môn thể thao/Đội tuyển, Kết quả thắng thua/Thành tích, Tỉ số trận đấu, và Thời gian sự kiện*.
   - Chuẩn hóa Unicode NFC, khôi phục dấu tiếng Việt cho tên riêng và thuật ngữ bị OCR mất dấu, kiểm tra quy tắc âm tiết và khử trùng lặp 5 tầng.
   - Tích hợp 2 thuật toán đối sánh: **YAKE!** (thống kê bề mặt) và **KeyBERT** (`paraphrase-multilingual-MiniLM-L12-v2`).
3. **Tìm kiếm & Xếp hạng kết quả (`modules/search_tool.py`):**
   - Xây dựng truy vấn đa tầng kết hợp các thực thể trọng tâm và ngữ cảnh thể thao, truy xuất song song đa nguồn tin tức tiếng Việt và chấm điểm xếp hạng theo ranh giới từ (ưu tiên bài khớp nhiều từ khóa nhất và khớp ngay trên tiêu đề).
4. **Bộ dữ liệu kiểm thử & Đánh giá định lượng (`data/`, `evaluation/`):**
   - Tập dữ liệu gồm **30 hình ảnh báo thể thao** (`01.jpg` – `30.jpg`) chia đều theo **5 tiêu chí** (Góc chụp, Nền ảnh, Phông chữ, Thông tin nhiễu, Bố cục & Số lượng chữ — mỗi tiêu chí 6 ảnh, trọng số `0.20`) kèm đáp án chuẩn `data/ground_truth.csv`.

---

## 2. Cấu trúc thư mục dự án

```text
do-an-2-bao-the-thao/
├── data/
│   ├── images/                     # Bộ 30 hình ảnh báo thể thao kiểm thử (01.jpg -> 30.jpg)
│   └── ground_truth.csv            # Dữ liệu chuẩn (văn bản gốc, 5 từ khóa chuẩn, nhãn tiêu chí)
├── modules/
│   ├── __init__.py
│   ├── ocr_tools.py                # Hiệu chỉnh hình học ảnh + Tesseract OCR & EasyOCR
│   ├── keyword_tools.py            # Phân tách cấu trúc bài báo + YAKE! & KeyBERT
│   └── search_tool.py              # Truy vấn đa nguồn & xếp hạng bài báo liên quan
├── evaluation/
│   ├── eval_ocr.py                 # Đánh giá trọng số 2 công cụ OCR trên 30 ảnh
│   ├── eval_keywords.py            # Đánh giá độ phủ từ khóa YAKE! vs KeyBERT
│   └── results/
│       ├── ocr_detailed_results.csv
│       └── keyword_detailed_results.csv
├── app.py                          # Giao diện web tương tác (Streamlit)
├── packages.txt                    # Gói thư viện hệ thống Linux (tesseract-ocr, tesseract-ocr-vie, libgl1)
├── requirements.txt                # Danh sách thư viện Python
├── .gitignore
└── README.md
```

---

## 3. Hướng dẫn cài đặt và chạy trên máy cá nhân

### Yêu cầu hệ thống
- Python 3.10 hoặc 3.11
- Phần mềm **Tesseract-OCR** đã cài gói ngôn ngữ tiếng Việt (`vie`) — trên Windows cài tại `C:\Program Files\Tesseract-OCR\tesseract.exe`.

### Các bước thực hiện

1. **Tải mã nguồn về máy:**
   ```bash
   git clone [https://github.com/khacnghi2008/do-an-2-bao-the-thao.git](https://github.com/khacnghi2008/do-an-2-bao-the-thao.git)
   cd do-an-2-bao-the-thao
   ```

2. **Tạo môi trường ảo và cài đặt thư viện:**
   ```bash
   python -m venv venv
   # Kích hoạt trên Windows:
   venv\Scripts\activate
   # Kích hoạt trên macOS / Linux:
   # source venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Khởi chạy ứng dụng web Streamlit:**
   ```bash
   streamlit run app.py
   ```
   Truy cập địa chỉ `http://localhost:8501` trên trình duyệt, tải lên hình ảnh bài báo thể thao và tùy chỉnh công cụ OCR / Keyword ở thanh cấu hình bên trái.

4. **Chạy kịch bản đánh giá thực nghiệm trên 30 ảnh (tùy chọn):**
   ```bash
   python evaluation/eval_ocr.py
   python evaluation/eval_keywords.py
   ```

---

## 4. Tóm tắt kết quả thực nghiệm (`evaluation/results/`)

| Thành phần | Công cụ / Thuật toán | Điểm đánh giá tổng hợp | Ghi chú triển khai |
| :--- | :--- | :---: | :--- |
| **OCR** | Tesseract OCR (`vie+eng`) | *Đang cập nhật* | Nhẹ, tốc độ cao, mặc định trên Streamlit Cloud |
| **OCR** | EasyOCR (`vi`, `en`) | *Đang cập nhật* | Mạng học sâu, đọc tốt chữ nghiêng/nền phức tạp |
| **Keyword** | YAKE! + Lọc thực thể | *Đang cập nhật* | Tốc độ tức thì, ưu tiên tốt tên VĐV/HLV/giải đấu |
| **Keyword** | KeyBERT (`MiniLM-L12-v2`) | *Đang cập nhật* | Xếp hạng ngữ nghĩa đa ngôn ngữ kết hợp MMR |