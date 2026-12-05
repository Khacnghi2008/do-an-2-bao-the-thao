# Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh

**Đồ án 2 — Nhập môn Công nghệ Thông tin**  
*Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM*

Dự án xây dựng một hệ thống tìm kiếm tin tức thể thao khép kín đi từ một bức ảnh bài báo thực tế (báo in chụp điện thoại, ảnh chụp màn hình báo điện tử hoặc trang tạp chí nhiều cột):

**Hình ảnh đầu vào** $\rightarrow$ **Tiền xử lý & Trích xuất văn bản (OCR)** $\rightarrow$ **Làm sạch & Trích xuất 5 từ khóa trọng tâm** $\rightarrow$ **Tìm kiếm đa nguồn & Xếp hạng 12 bài báo liên quan**.

---

## 1. Cấu trúc thư mục dự án

```text
do-an-2-bao-the-thao/
├── data/
│   ├── images/                     # Bộ dữ liệu kiểm thử chuẩn gồm 30 ảnh báo thể thao (01.jpg -> 30.jpg)
│   ├── test_new/                   # Bộ ảnh báo thể thao mở rộng (báo điện tử, tạp chí nhiều cột) để kiểm thử tổng quát
│   └── ground_truth.csv            # Đáp án chuẩn: văn bản gốc, 5 từ khóa chuẩn, nhãn 5 tiêu chí (UTF-8)
├── modules/
│   ├── __init__.py                 # Đánh dấu thư mục là Python package
│   ├── ocr_tools.py                # Hiệu chỉnh hình học ngầm + Tesseract & EasyOCR 2 pha + nhận diện tiêu đề ẩn
│   ├── text_postprocess.py         # Làm sạch rác web/in ấn, đồng bộ chính tả nội bộ, mở rộng tên riêng & khử trùng lặp
│   ├── keyword_tools.py            # Phân tách cấu trúc bài báo + YAKE! & KeyBERT + phân loại 8 nhóm thực thể thể thao
│   └── search_tool.py              # Tìm kiếm song song 3 nguồn (Google News, Bing News, Web) & xếp hạng đa bậc 5/5 -> 1/5
├── evaluation/
│   ├── eval_ocr.py                 # Script đánh giá & so sánh Tesseract OCR vs. EasyOCR trên 30 ảnh
│   ├── eval_keywords.py            # Script đánh giá & so sánh YAKE! vs. KeyBERT trên 30 ảnh
│   ├── test_regression.py          # Script kiểm thử hồi quy bảo vệ độ chính xác trên 30 ảnh chuẩn
│   └── results/                    # Bảng kết quả chấm điểm chi tiết xuất ra file CSV
├── app.py                          # Giao diện Web Streamlit (cố định 5 từ khóa ưu tiên & 12 bài báo liên quan)
├── requirements.txt                # Danh sách các thư viện Python cần cài đặt
├── .gitignore                      # Loại trừ môi trường ảo (venv/), file cache (__pycache__/) khi đẩy GitHub
└── README.md                       # Tài liệu mô tả dự án, kiến trúc tích hợp và hướng dẫn chạy
```

---

## 2. Bộ dữ liệu kiểm thử (30 ảnh Báo thể thao)

Toàn bộ 30 hình ảnh chuẩn (`01.jpg` đến `30.jpg`) đều thuộc lĩnh vực **Báo thể thao có chứa chữ**, được phân bổ đều vào **5 tiêu chí đánh giá độ phức tạp** (6 ảnh/tiêu chí) với trọng số ngang nhau ($w_k = 0.20$, tổng bằng $1.0$):

| STT | Mã tiêu chí (`criterion`) | Mô tả độ phức tạp trên ảnh Báo thể thao | Số lượng ảnh | Trọng số ($w_k$) |
| :-: | :--- | :--- | :-: | :-: |
| 1 | `goc_chup` | Báo giấy chụp bị nghiêng, chụp xéo góc hoặc lật hướng | 6 ảnh | **0.20** |
| 2 | `nen_anh` | Nền phức tạp, có bóng đổ, ảnh minh họa tối màu chiếm diện tích lớn | 6 ảnh | **0.20** |
| 3 | `phong_chu` | Tiêu đề in đậm, chữ in nghiêng, chữ viết hoa nhiều màu, đa dạng kiểu chữ | 6 ảnh | **0.20** |
| 4 | `nhieu` | Chứa logo tòa soạn, ngày giờ in ấn, thanh công cụ web, đường link | 6 ảnh | **0.20** |
| 5 | `so_luong_chu` | Trang báo nhiều chữ dày đặc xen lẫn số liệu (tỉ số, năm, số huy chương) | 6 ảnh | **0.20** |

File `data/ground_truth.csv` (lưu chuẩn UTF-8) gồm 4 cột: `image_name`, `criterion`, `ground_truth_text` (văn bản chuẩn) và `human_keywords` (5 từ khóa chuẩn do nhóm tự đọc ảnh và chọn lọc). Ngoài ra, thư mục `data/test_new/` được bổ sung để kiểm thử khả năng tổng quát hóa trên các bài báo mới ngoài tập 30 ảnh chuẩn.

---

## 3. Đánh giá công cụ & Kết quả thực nghiệm trên 30 ảnh

### 3.1. Công đoạn OCR: Tesseract OCR vs. EasyOCR

- **Công thức đo lường định lượng (`evaluation/eval_ocr.py`):**
  $$A_i = \frac{\text{Số từ nhận dạng đúng trong ảnh } i}{\text{Tổng số từ chuẩn Ground Truth trong ảnh } i}, \qquad \text{Score}_{\text{OCR}} = \sum_{k=1}^{5} w_k \cdot \bar{A}_k$$

- **Bảng kết quả thực nghiệm trên 30 ảnh:**

| Tiêu chí | Trọng số | Tesseract OCR | EasyOCR | Công cụ tốt hơn |
| :--- | :-: | :-: | :-: | :--- |
| Góc chụp (`goc_chup`) | 0.20 | 71.56% | **74.05%** | EasyOCR |
| Nền ảnh (`nen_anh`) | 0.20 | 63.75% | **74.18%** | EasyOCR |
| Thông tin nhiễu (`nhieu`) | 0.20 | **60.75%** | 60.39% | Tesseract OCR |
| Phông chữ (`phong_chu`) | 0.20 | 68.67% | **71.42%** | EasyOCR |
| Số lượng chữ (`so_luong_chu`) | 0.20 | **77.65%** | 77.33% | Tesseract OCR |
| **Điểm tổng hợp có trọng số** | **1.00** | **68.48%** | **71.47%** | **EasyOCR (+2.99%)** |

- **Kết luận chọn công cụ OCR:** Chọn **EasyOCR** để tích hợp vào ứng dụng web vì đạt điểm tổng hợp cao hơn (`+2.99%`), đặc biệt vượt trội ở các tiêu chí khó trên ảnh thực tế như nền ảnh phức tạp (`+10.43%`), phông chữ đa dạng (`+2.75%`) và góc chụp nghiêng (`+2.49%`).

---

### 3.2. Công đoạn Trích xuất từ khóa: YAKE! vs. KeyBERT

- **Công thức đo lường định lượng (`evaluation/eval_keywords.py`):** Đối chiếu đầu ra từ văn bản EasyOCR ($K_i$) với 5 từ khóa chuẩn của con người ($H_i$):
  $$R_i = \frac{\text{Số từ khóa trong } H_i \text{ khớp với } K_i}{5}, \qquad \text{Score}_{\text{KW}} = \sum_{k=1}^{5} w_k \cdot \bar{R}_k$$

- **Bảng kết quả thực nghiệm trên 30 ảnh:**

| Tiêu chí | Trọng số | YAKE! | KeyBERT | Công cụ tốt hơn |
| :--- | :-: | :-: | :-: | :--- |
| Góc chụp (`goc_chup`) | 0.20 | **80.00%** | 77.14% | YAKE! |
| Nền ảnh (`nen_anh`) | 0.20 | 76.00% | 76.00% | Hòa |
| Thông tin nhiễu (`nhieu`) | 0.20 | 60.00% | **80.00%** | KeyBERT |
| Phông chữ (`phong_chu`) | 0.20 | 90.00% | 90.00% | Hòa |
| Số lượng chữ (`so_luong_chu`) | 0.20 | 53.33% | 53.33% | Hòa |
| **Điểm tổng hợp có trọng số** | **1.00** | **71.87%** | **75.30%** | **KeyBERT (+3.43%)** |

- **Nhận xét & Lựa chọn triển khai:**
  - Về độ chính xác thực nghiệm trên 30 ảnh, **KeyBERT** đạt điểm tổng hợp cao hơn (**75.30%** so với **71.87%** của YAKE!, nổi bật ở tiêu chí ảnh có nhiều nhiễu `+20.00%`, và cả hai công cụ đều không có ảnh nào bị 0%).
  - Khi triển khai ứng dụng web (`app.py`) trên môi trường CPU và Streamlit Cloud (giới hạn RAM), hệ thống tích hợp **YAKE! kết hợp tầng phân loại 8 nhóm thực thể báo thể thao** (đạt tương đương KeyBERT ở 3/5 tiêu chí và cao hơn ở tiêu chí góc chụp `80.00%`) nhằm tối ưu tốc độ phản hồi gần như tức thì và tránh quá tải RAM khi nạp đồng thời hai mô hình học sâu.

---

## 4. Kiến trúc chi tiết 3 bước xử lý ở tiến trình hiện tại

### Bước 1: Tiền xử lý hình học, EasyOCR 2 pha & Nhận diện tiêu đề ẩn (`modules/ocr_tools.py`)
1. **Hiệu chỉnh hình học chạy ngầm (`auto_correct_image`):**
   - Kéo phẳng góc máy xéo (`_try_perspective_unwrap`) khi chụp tạo hình thang.
   - Căn thẳng góc nghiêng chính xác bằng lọc hình thái học **Black-Hat** kết hợp quét phương sai hình chiếu ngang 2 pha (bước thô $3.0^\circ$, bước tinh $0.5^\circ$).
   - Cắt gọn vùng giấy báo (`_crop_to_paper_region`) và dò xoay $180^\circ$/$90^\circ$/$270^\circ$ hoặc lật gương song song (`_detect_and_fix_flip_and_rotation`).
2. **EasyOCR 2 pha tối ưu cho báo điện tử & tạp chí (`_run_easyocr_on_array_with_title`):**
   - **Pha 1 (Dò khung chữ):** Chạy `reader.detect` trên ảnh $\le 960\text{px}$. Với trang tạp chí dày đặc ($> 55$ khung chữ), tự động lọc bỏ các khung chữ siêu nhỏ bị nhòe để tránh sinh ký tự giả.
   - **Pha 2 (Nhận dạng nét):** Chạy `reader.recognize` trên ảnh sắc nét $\le 1400\text{px}$, hỗ trợ tiêu đề tiếng Việt viết HOA có dấu (vd: *ĐẶNG VĂN LÂM*), tách cột thông minh theo trục X cho báo tạp chí nhiều cột và không trộn chữ tiêu đề lớn với cột chữ nhỏ bên cạnh.
3. **Nhận diện tiêu đề ẩn theo cỡ chữ (`_extract_visual_title_from_segments`):** Dựa vào chiều cao hộp chữ (`bbox`) ở nửa trên trang để trích xuất tiêu đề bài báo chạy ngầm sang bộ tìm kiếm (không chiếm suất trong 5 từ khóa hiển thị).

### Bước 2: Làm sạch văn bản & Trích xuất 5 từ khóa trọng tâm (`modules/text_postprocess.py` & `modules/keyword_tools.py`)
1. **Làm sạch & chuẩn hóa văn bản (`clean_ocr_raw_text`):**
   - Sửa lỗi OCR hệ thống (vd: *Iớn* $\rightarrow$ *lớn*, *Việt năm/Narn* $\rightarrow$ *Việt Nam*, *Para Gamcs* $\rightarrow$ *Para Games*).
   - Lọc dòng header in ấn trình duyệt, ngày giờ (`GMT+7`), dòng thanh công cụ báo điện tử (*Trang chủ, Sự kiện, LƯU BÀI, CHIA SẺ*), tên tác giả đứng trên dòng ngày giờ và dòng tiêu đề lặp bị cắt cụt ở mép giấy.
   - Nối lại tên quốc gia/khu vực bị gãy dòng (vd: *Bồ Đào* + `\nNha` $\rightarrow$ *Bồ Đào Nha*), chuẩn hóa dòng tiêu đề toàn chữ hoa và **đồng bộ chính tả nội bộ** cho tên riêng nước ngoài (vd: *Kazakhulan* $\rightarrow$ *Kazakhstan*, *YANGU* $\rightarrow$ *Yanggu*).
2. **Phân tách cấu trúc & 8 nhóm thực thể thể thao (`extract_keyword_groups`):**
   - Tự động trích xuất và xếp hạng theo 8 nhóm: **Cầu thủ/VĐV**, **Huấn luyện viên**, **Đối thủ**, **Giải đấu** (*Billiards Carom 3 băng World Cup*, *Đại hội Thể thao toàn quốc*, *V-League*, *J-League*...), **Môn thể thao/CLB/Đội tuyển** (*Pencak silat*, *Billiards Snooker/Carom*, *CLB...*), **Kết quả/Diễn biến** (*thua ngược, ngược dòng, bị loại, dừng bước, chấn thương, rạn xương bàn tay* và chặn bắt nhầm *vô địch* trong *ứng viên vô địch*), **Tỉ số/Thành tích** và **Thời gian**.
   - Khóa regex chỉ khớp trong cùng một dòng (chặn nối từ xuyên qua `\n`), chặn từ đơn cụt nghĩa (*chuyển, Bóng, rạn*) và cụm YAKE rời rạc.
3. **Mở rộng tên riêng & Chọn lọc 5 từ khóa ưu tiên (`refine_keywords` & `select_priority_keywords`):**
   - Khôi phục tên riêng/tổ chức bị cắt cụt theo từng dòng độc lập (lên tới 8 từ, tự động nâng cấp cụm đầy đủ như *Liên đoàn bóng đá Bồ Đào Nha* thay thế cụm con *Bồ Đào Nha*).
   - Tự động chọn đúng **5 từ khóa trọng tâm nhất** theo thứ tự trụ cột nhận diện trận đấu.

### Bước 3: Tìm kiếm song song 3 nguồn & Xếp hạng đa bậc (`modules/search_tool.py`)
1. **Lập kế hoạch truy vấn đa tầng song song (`_build_search_plan`):**
   - **Tầng 0 (Tiêu đề ẩn):** Luôn truy vấn theo tiêu đề nhận diện từ hình ảnh (cả dạng mở lẫn dạng ngoặc kép) để kéo chính xác và ghim **nguồn bài báo gốc ở vị trí #1**.
   - **Bậc thang `5/5 → 4/5 → 3/5 → 2/5 → 1/5`:** Kết hợp đồng thời truy vấn gom đủ 5 từ khóa, các tổ hợp 4–3 từ khóa khóa chặt nhân vật và sắc thái sự kiện (vd: `("thua ngược" OR "thua sốc" OR "dừng bước" OR "bị loại")`), cùng các truy vấn bậc 2 và bậc 1.
2. **Gọi song song 3 nguồn với Connection Pooling (`ThreadPoolExecutor` + `requests.Session`):**
   - **Google News RSS** (`hl=vi&gl=VN`): chỉ mục tin tức báo chí tiếng Việt.
   - **Bing News RSS** (`mkt=vi-VN`): tự giải mã URL gốc tòa soạn kèm đoạn trích thân bài đầy đủ.
   - **Web Search (`ddgs`)**: bổ sung bài gốc và trích đoạn toàn văn.
3. **Chống bài trái nghĩa, lọc nhiễu ngoài thể thao & Phân bổ 12 kết quả (`_select_balanced_tiered_results`):**
   - **Polarity Guard:** Chặn gán điểm khớp `5/5` cho các bài có sắc thái ngược nghĩa (vd: bài gốc nói *thua ngược* nhưng bài tìm được lại đưa tin *giành chiến thắng/tin vui*).
   - **Lọc bài lạc đề:** Chặn các bài y tế, thẩm mỹ, bạo lực học đường không liên quan thể thao khi gặp từ khóa chấn thương.
   - **Phân bổ 12 bài báo giảm dần:** Luôn ghim bài nguồn gốc trùng tiêu đề ở `#1`, phân bổ nhóm bài khớp `5/5` (từ 4–6 bài nếu có đủ bài xác thực) và xếp giảm dần đủ các bậc **`4/5 → 3/5 → 2/5 → 1/5`**.

---

## 5. Cách tích hợp thành ứng dụng Web (`app.py`)

```text
Người dùng tải ảnh (.jpg/.png) trên trình duyệt (app.py)
        │
        ├──► [Khởi động 1 lần] warmup_models() [@st.cache_resource]
        │         └── Nạp sẵn mô hình EasyOCR vào RAM khi mở web
        │
        ├──► [Xử lý ảnh & lưu đệm] process_uploaded_image(img_bytes) [@st.cache_data]
        │         ├── 1. modules/ocr_tools.py        : auto_correct_image() -> ocr_easyocr_with_title()
        │         ├── 2. modules/text_postprocess.py : clean_ocr_raw_text()
        │         ├── 3. modules/keyword_tools.py    : parse_article_structure() -> extract_keywords_yake() & extract_keyword_groups()
        │         ├── 4. modules/text_postprocess.py : refine_keywords() & refine_keyword_groups()
        │         └── 5. app.py                      : select_priority_keywords() -> chốt 5 từ khóa ưu tiên + nối tiêu đề ẩn
        │
        ├──► [Tìm kiếm & lưu đệm 10 phút] cached_search(keywords, title_hint, direct_source)
        │         └── 6. modules/search_tool.py      : search_related_articles() (3 nguồn song song -> 12 bài báo)
        │
        └──► [Hiển thị 4 mục giao diện tối giản]
                  ├── Cột trái  : 1. Hình ảnh đầu vào
                  └── Cột phải  : 2. Văn bản trích xuất (+ expander Thông tin phụ)
                                  3. Từ khóa trọng tâm (5 từ khóa + expander Phân loại 8 nhóm)
                                  4. Bài báo liên quan (12 bài xếp hạng từ bài gốc & 5/5 -> 1/5)
```

---

## 6. Công nghệ & Thư viện sử dụng

| Nhóm | Công cụ / Thư viện | Vai trò trong dự án |
| :--- | :--- | :--- |
| **Ngôn ngữ & Giao diện** | Python 3.10/3.11, Streamlit | Ngôn ngữ lập trình chính và xây dựng giao diện Web |
| **Xử lý ảnh & OCR** | OpenCV (`opencv-python`), Pillow, NumPy, EasyOCR, PyTorch, Tesseract OCR (`pytesseract`) | Hiệu chỉnh hình học ảnh, nhận dạng chữ Việt–Anh và trích tiêu đề theo `bbox` |
| **NLP & Từ khóa** | YAKE!, KeyBERT, `sentence-transformers` | Trích xuất từ khóa và đối sánh thực nghiệm |
| **Tìm kiếm** | `requests`, `ddgs`, `xml.etree.ElementTree`, `concurrent.futures` | Tìm kiếm song song 3 nguồn (Google News RSS, Bing News RSS, Web) và xếp hạng đa bậc |
| **Đánh giá dữ liệu** | Pandas, OpenPyXL | Đọc `ground_truth.csv`, tính điểm định lượng, kiểm thử hồi quy và xuất CSV |

---

## 7. Hướng dẫn cài đặt, chạy và kiểm thử dự án

### Bước 1: Chuẩn bị môi trường
1. Cài đặt **Python 3.10 hoặc 3.11** (tick *Add python.exe to PATH* khi cài trên Windows).
2. *(Cần cho bước dò chiều ảnh và chạy lại `eval_ocr.py`)* Cài đặt **Tesseract-OCR** kèm gói ngôn ngữ tiếng Việt (`vie`) tại `C:\Program Files\Tesseract-OCR\tesseract.exe`.

### Bước 2: Tải mã nguồn và cài đặt thư viện
```bash
# 1. Clone dự án từ GitHub
git clone https://github.com/<username>/do-an-2-bao-the-thao.git
cd do-an-2-bao-the-thao

# 2. Tạo và kích hoạt môi trường ảo
python -m venv venv
.\venv\Scripts\Activate.ps1
# (macOS / Linux: source venv/bin/activate)

# 3. Cài đặt toàn bộ thư viện
pip install -r requirements.txt
pip install -U ddgs
```

### Bước 3: Kiểm tra cú pháp toàn hệ thống
```bash
python -m py_compile app.py modules/ocr_tools.py modules/text_postprocess.py modules/keyword_tools.py modules/search_tool.py
```

### Bước 4: Khởi chạy ứng dụng Web
```bash
streamlit run app.py
```
- Trình duyệt sẽ mở tại `http://localhost:8501`.
- Tải lên bất kỳ ảnh bài báo thể thao nào (`.jpg`, `.png`) trong `data/images/`, `data/test_new/` hoặc ảnh chụp thực tế để xem kết quả trích xuất văn bản, 5 từ khóa trọng tâm và 12 bài báo liên quan.

### Bước 5: Chạy lại thực nghiệm đánh giá & kiểm thử hồi quy (tùy chọn)
```bash
# Kiểm thử hồi quy đảm bảo 30 ảnh chuẩn không tụt điểm
python evaluation/test_regression.py

# Chạy lại bảng chấm điểm đầy đủ trên 30 ảnh
python evaluation/eval_ocr.py
python evaluation/eval_keywords.py
```