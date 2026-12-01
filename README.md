# Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh

**Đồ án 2 — Nhập môn Công nghệ Thông tin**  
*Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM*

Dự án xây dựng một hệ thống tìm kiếm tin tức thể thao khép kín đi từ một bức ảnh bài báo thực tế:  
**Hình ảnh đầu vào $\rightarrow$ Tiền xử lý & Trích xuất văn bản (OCR) $\rightarrow$ Làm sạch & Trích xuất từ khóa $\rightarrow$ Tìm kiếm & Xếp hạng bài báo liên quan (Trang đầu tiên)**.

---

## 1. Cấu trúc thư mục dự án

```text
do-an-2-bao-the-thao/
├── data/
│   ├── images/                     # Bộ dữ liệu kiểm thử gồm 30 ảnh báo thể thao (01.jpg -> 30.jpg)
│   └── ground_truth.csv            # Đáp án chuẩn: văn bản gốc, 5 từ khóa chuẩn, nhãn 5 tiêu chí
├── modules/
│   ├── __init__.py                 # Đánh dấu thư mục là Python package
│   ├── ocr_tools.py                # Tiền xử lý hình học (chạy ngầm) + 2 công cụ OCR (Tesseract & EasyOCR)
│   ├── keyword_tools.py            # Phân tách cấu trúc bài báo + 2 công cụ từ khóa (YAKE! & KeyBERT)
│   ├── text_postprocess.py         # Làm sạch header in ấn, mở rộng tên riêng bị cắt cụt, khử trùng lặp mờ
│   └── search_tool.py              # Truy vấn tìm kiếm và xếp hạng bài báo liên quan (DuckDuckGo Search)
├── evaluation/
│   ├── eval_ocr.py                 # Script chạy thực nghiệm & chấm điểm so sánh Tesseract vs. EasyOCR
│   ├── eval_keywords.py            # Script chạy thực nghiệm & chấm điểm so sánh YAKE! vs. KeyBERT
│   └── results/                    # Kết quả chấm điểm chi tiết xuất ra file CSV
├── app.py                          # Giao diện Web hoàn chỉnh bằng Streamlit (tích hợp các công cụ tối ưu nhất)
├── requirements.txt                # Danh sách các thư viện Python cần cài đặt
├── .gitignore                      # Loại trừ môi trường ảo (venv/), file cache (__pycache__/) khi đẩy GitHub
└── README.md                       # Tài liệu mô tả dự án và hướng dẫn sử dụng
```

---

## 2. Bộ dữ liệu kiểm thử (30 ảnh Báo thể thao)

Toàn bộ 30 hình ảnh (`01.jpg` đến `30.jpg`) đều thuộc lĩnh vực **Báo thể thao có chứa chữ** (báo in chụp bằng điện thoại, ảnh chụp màn hình báo điện tử, bài viết có ảnh minh họa lớn, chữ in nghiêng, góc chụp xéo...).

Mỗi ảnh được gán nhãn vào **1 trong 5 tiêu chí đánh giá độ phức tạp**, chia đều 6 ảnh/tiêu chí với trọng số ngang nhau ($w_k = 0.20$, tổng bằng $1.0$):

| STT | Mã tiêu chí (`criterion`) | Mô tả độ phức tạp trên ảnh Báo thể thao | Số lượng ảnh | Trọng số ($w_k$) |
| :-: | :--- | :--- | :-: | :-: |
| 1 | `goc_chup` | Báo giấy chụp bị nghiêng, chụp xéo góc hoặc lật hướng | 6 ảnh | **0.20** |
| 2 | `nen_anh` | Nền phức tạp, có bóng đổ, ảnh minh họa tối màu chiếm diện tích lớn | 6 ảnh | **0.20** |
| 3 | `phong_chu` | Tiêu đề in đậm, chữ in nghiêng, đa dạng kiểu chữ và kích cỡ | 6 ảnh | **0.20** |
| 4 | `nhieu` | Chứa logo tòa soạn, ngày giờ in ấn của trình duyệt, đường link, khung nhiễu | 6 ảnh | **0.20** |
| 5 | `so_luong_chu` | Trang báo nhiều chữ dày đặc xen lẫn số liệu (tỉ số, năm, số huy chương) | 6 ảnh | **0.20** |

File `data/ground_truth.csv` (lưu chuẩn UTF-8) chứa 4 cột: `image_name`, `criterion`, `ground_truth_text` (nội dung chữ chuẩn trong ảnh) và `human_keywords` (5 từ khóa chuẩn do thành viên nhóm tự đọc ảnh và chọn lọc).

---

## 3. Đánh giá công cụ & Kết quả thực nghiệm trên 30 ảnh

### 3.1. Công đoạn OCR: Tesseract OCR vs. EasyOCR

* **Công thức đo lường định lượng (`evaluation/eval_ocr.py`):**
  * Chuẩn hóa văn bản về chữ thường, loại bỏ dấu câu và tách từ. Dùng `Counter` giao nhau để đếm chính xác số từ nhận dạng đúng (có xét tần suất xuất hiện của từng từ):
    $$A_i = \frac{\text{Số từ nhận dạng đúng trong ảnh } i}{\text{Tổng số từ chuẩn Ground Truth trong ảnh } i}$$
  * Tính điểm trung bình $\bar{A}_k$ cho từng tiêu chí $k$, sau đó tính **Điểm tổng hợp có trọng số**:
    $$\text{Score}_{\text{OCR}} = \sum_{k=1}^{5} w_k \cdot \bar{A}_k$$

* **Kết quả thực nghiệm thực tế trên 30 ảnh:**

| Tiêu chí | Trọng số | Tesseract OCR | EasyOCR | Công cụ tốt hơn |
| :--- | :-: | :-: | :-: | :--- |
| Góc chụp (`goc_chup`) | 0.20 | 71.11% | **74.64%** | EasyOCR |
| Nền ảnh (`nen_anh`) | 0.20 | 62.85% | **74.12%** | EasyOCR |
| Thông tin nhiễu (`nhieu`) | 0.20 | 56.94% | **62.18%** | EasyOCR |
| Phông chữ (`phong_chu`) | 0.20 | 65.76% | **72.07%** | EasyOCR |
| Số lượng chữ (`so_luong_chu`) | 0.20 | 79.00% | **79.04%** | EasyOCR |
| **Điểm tổng hợp có trọng số** | **1.00** | **67.13%** | **72.41%** | **EasyOCR (+5.28%)** |

* **Kết luận chọn công cụ OCR:** Chọn **EasyOCR** để tích hợp vào ứng dụng web vì vượt trội trên cả 5/5 tiêu chí, đặc biệt cách biệt lớn ở các ảnh nền phức tạp (`+11.27%`), phông chữ nghiêng/khó (`+6.31%`) và ảnh nhiễu (`+5.24%`).

---

### 3.2. Công đoạn Trích xuất từ khóa: YAKE! vs. KeyBERT

* **Cách đánh giá & Công thức (`evaluation/eval_keywords.py`):**
  * Đầu vào là văn bản thực tế do **EasyOCR** trích xuất ở bước trên (phản ánh đúng điều kiện chạy thật của hệ thống).
  * Mỗi công cụ rút ra tối đa 10 từ khóa ($K_i$) và đối chiếu với **5 từ khóa chuẩn của con người** ($H_i$). Một từ khóa chuẩn được tính là **khớp** nếu trùng/bao hàm hoặc giao thoa từ $\ge 50\%$:
    $$R_i = \frac{\text{Số từ khóa trong } H_i \text{ khớp với } K_i}{5}$$
  * Tính trung bình theo từng tiêu chí và tổng hợp có trọng số ($w_k = 0.20$).

* **Kết quả thực nghiệm thực tế trên 30 ảnh:**

| Tiêu chí | Trọng số | YAKE! | KeyBERT | Công cụ tốt hơn |
| :--- | :-: | :-: | :-: | :--- |
| Góc chụp (`goc_chup`) | 0.20 | 80.00% | 80.00% | Hòa |
| Nền ảnh (`nen_anh`) | 0.20 | 76.00% | 76.00% | Hòa |
| Thông tin nhiễu (`nhieu`) | 0.20 | 60.00% | **63.33%** | KeyBERT |
| Phông chữ (`phong_chu`) | 0.20 | 93.33% | 93.33% | Hòa |
| Số lượng chữ (`so_luong_chu`) | 0.20 | 50.00% | 50.00% | Hòa |
| **Điểm tổng hợp có trọng số** | **1.00** | **71.87%** | **72.53%** | **KeyBERT (+0.66%)** |

* **Kết luận chọn công cụ Từ khóa:** Chọn **KeyBERT** (dùng mô hình đa ngôn ngữ `paraphrase-multilingual-MiniLM-L12-v2` kết hợp `use_mmr=True` để đa dạng hóa từ khóa) vì đạt điểm tổng hợp cao hơn và xử lý văn bản bị nhiễu OCR ổn định hơn nhờ hiểu ngữ nghĩa thay vì chỉ đếm tần suất bề mặt.

---

## 4. Kiến trúc & Cách hoạt động chi tiết của 3 bước trong hệ thống

Ứng dụng web (`app.py`) được thiết kế gọn gàng: cố định bộ công cụ tối ưu nhất (**EasyOCR $\rightarrow$ KeyBERT $\rightarrow$ DuckDuckGo Search**) và chạy ngầm toàn bộ các bước tiền xử lý hình ảnh để giao diện trực quan, dễ dùng.

### Bước 1: Tiền xử lý hình học (chạy ngầm) & Nhận dạng văn bản (`modules/ocr_tools.py`)
Trước khi đọc chữ, ảnh đầu vào đi qua hàm `auto_correct_image`:
1. **Kéo phẳng góc xéo (`_try_perspective_unwrap`):** Phát hiện khung tứ giác của tờ báo khi chụp nghiêng góc máy để biến đổi phối cảnh về hình chữ nhật phẳng.
2. **Căn thẳng góc nghiêng chính xác $\pm 0.25^\circ$ (`_estimate_skew_angle`):** Dùng lọc hình thái học **Black-Hat** chỉ giữ lại nét chữ nhỏ (bỏ qua viền đen mặt bàn/bàn phím), sau đó quét **phương sai hình chiếu ngang** 2 pha (thô bước $2^\circ$, tinh bước $0.25^\circ$) để xoay ngang dòng chữ.
3. **Cắt gọn vùng giấy báo (`_crop_to_paper_region`):** Loại bỏ vùng nền tối thừa xung quanh để tập trung độ phân giải vào chữ.
4. **Chống lật gương & xoay ngược (`_detect_and_fix_flip_and_rotation`):** Chấm điểm khả năng đọc tiếng Việt để tự phát hiện ảnh chụp ngược $180^\circ$, xoay ngang $90^\circ$ hoặc lật gương (có ngưỡng bảo vệ chặt để không xoay nhầm ảnh có hình minh họa lớn).
5. **Đọc chữ bằng EasyOCR (`ocr_easyocr`):** Chạy với `canvas_size=1600`, `batch_size=8` để cân bằng tốc độ CPU và độ sắc nét dấu tiếng Việt; gom các hộp chữ thành dòng theo tọa độ `y_mid` và có cơ chế dự phòng đọc lại ảnh gốc nếu bản tiền xử lý đọc ra quá ít chữ.

### Bước 2: Làm sạch văn bản & Trích xuất từ khóa trọng tâm (`modules/text_postprocess.py` & `modules/keyword_tools.py`)
1. **Làm sạch văn bản OCR (`clean_ocr_raw_text`):** Chuyển dấu gạch dưới rác thành khoảng trắng, tự động tách lọc dòng header in ấn trình duyệt (dạng `11/22/26, 10:20 AM ...`), ngày giờ xuất bản và các dòng tiêu đề lặp bị cắt cụt ở mép giấy.
2. **Phân tách cấu trúc (`parse_article_structure`):** Tách phần thân bài sạch khỏi các thông tin phụ (tên báo, tác giả, liên kết URL).
3. **Trích xuất & Phân nhóm từ khóa (`extract_keywords_keybert` & `extract_keyword_groups`):** Rút ra các cụm từ khóa đại diện bằng KeyBERT và phân loại theo các nhóm ngữ nghĩa thể thao (Cầu thủ/VĐV, HLV, Đối thủ, Giải đấu, Môn thể thao/Đội tuyển, Kết quả, Tỉ số/Thành tích, Thời gian).
4. **Hậu xử lý chuẩn hóa từ khóa (`refine_keywords`):**
   * **Mở rộng tên riêng bị cắt cụt:** Tự đối chiếu lại văn bản gốc để khôi phục trọn vẹn tên người 4 chữ tiếng Việt (vd: *Trịnh Thị Bích* $\rightarrow$ *Trịnh Thị Bích Như*), tên đội tuyển (*đội tuyển bóng chuyền nữ Việt* $\rightarrow$ *... Việt Nam*) và năm giải đấu.
   * **Khử trùng lặp mờ:** Tự động loại bỏ các mảnh từ khóa bị cắt cụt ở mép giấy hoặc sai 1 ký tự OCR (vd: *Para Gan*) khi đã có cụm đầy đủ hơn (*ASEAN Para Games 2023*).

### Bước 3: Tìm kiếm & Xếp hạng bài báo liên quan (`modules/search_tool.py`)
* Ghép các từ khóa trọng tâm hàng đầu (mặc định 6 từ khóa, người dùng có thể chỉnh từ 3–8 từ khóa trên thanh bên trái) gửi tới **DuckDuckGo Search** (`region="vn-vi"`).
* Hệ thống chấm điểm và **xếp hạng lại các bài báo ở trang đầu tiên** theo số lượng từ khóa khớp nhiều nhất, hiển thị rõ nguồn báo, số từ khóa khớp và đoạn trích mô tả.

### Tối ưu tốc độ trên giao diện Web (`app.py`)
* **`@st.cache_resource` (`warmup_models`):** Nạp sẵn mô hình EasyOCR và KeyBERT một lần duy nhất ngay khi khởi động web, tránh nạp lại mỗi khi tải ảnh mới.
* **`@st.cache_data` (`process_uploaded_image`, `cached_search`):** Lưu đệm kết quả OCR, từ khóa và tìm kiếm; khi người dùng kéo thanh trượt thay đổi số từ khóa hoặc số bài báo hiển thị, giao diện phản hồi gần như tức thì mà không cần chạy lại OCR.

---

## 5. Công nghệ & Thư viện sử dụng

| Nhóm | Công cụ / Thư viện | Vai trò trong dự án |
| :--- | :--- | :--- |
| **Ngôn ngữ & Giao diện** | Python 3.10/3.11, Streamlit | Ngôn ngữ lập trình chính và xây dựng giao diện Web |
| **Xử lý ảnh & OCR** | OpenCV (`opencv-python`), Pillow, NumPy, EasyOCR, PyTorch, Tesseract OCR (`pytesseract`) | Tiền xử lý hình học ảnh, nhận dạng chữ tiếng Việt + tiếng Anh |
| **NLP & Từ khóa** | KeyBERT, `sentence-transformers`, YAKE! | Trích xuất từ khóa ngữ nghĩa và đối sánh thực nghiệm |
| **Tìm kiếm** | `duckduckgo-search` | Truy vấn bài báo thể thao liên quan ở trang đầu tiên |
| **Đánh giá dữ liệu** | Pandas, OpenPyXL | Đọc `ground_truth.csv`, tính điểm định lượng và xuất bảng CSV |

---

## 6. Hướng dẫn cài đặt và chạy dự án

### Bước 1: Chuẩn bị môi trường
1. Cài đặt **Python 3.10 hoặc 3.11** (tick *Add python.exe to PATH* khi cài trên Windows).
2. *(Chỉ cần nếu muốn chạy lại script đánh giá `eval_ocr.py`)* Cài đặt **Tesseract-OCR** kèm gói ngôn ngữ tiếng Việt (`vie`) tại `C:\Program Files\Tesseract-OCR\tesseract.exe`.

### Bước 2: Tải mã nguồn và cài thư viện
Mở Terminal tại thư mục muốn lưu dự án và chạy:

```bash
# 1. Clone dự án từ GitHub
git clone https://github.com/<username>/do-an-2-bao-the-thao.git
cd do-an-2-bao-the-thao

# 2. Tạo và kích hoạt môi trường ảo
python -m venv venv
# Windows (PowerShell/CMD):
venv\Scripts\activate
# macOS / Linux:
# source venv/bin/activate

# 3. Cài đặt toàn bộ thư viện
pip install -r requirements.txt
```

### Bước 3: Chạy ứng dụng Web
```bash
streamlit run app.py
```
Trình duyệt sẽ tự động mở tại `http://localhost:8501`. Tải lên bất kỳ ảnh bài báo thể thao nào (`.jpg`, `.png`) để xem văn bản trích xuất, từ khóa trọng tâm và danh sách bài báo liên quan.

### Bước 4: (Tùy chọn) Chạy lại toàn bộ kịch bản đánh giá 30 ảnh
```bash
# Chấm điểm & so sánh Tesseract OCR vs. EasyOCR
python evaluation/eval_ocr.py

# Chấm điểm & so sánh YAKE! vs. KeyBERT
python evaluation/eval_keywords.py
```
Kết quả chi tiết từng ảnh sẽ được lưu tại thư mục `evaluation/results/`.