# Hệ thống Tìm kiếm Tin tức Thể thao dựa trên Hình ảnh

**Đồ án 2 — Nhập môn Công nghệ Thông tin**  
*Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM*

Dự án xây dựng một hệ thống tìm kiếm tin tức thể thao khép kín đi từ một bức ảnh bài báo thực tế:  
**Hình ảnh đầu vào $\rightarrow$ Tiền xử lý & Trích xuất văn bản (OCR) $\rightarrow$ Làm sạch & Trích xuất từ khóa $\rightarrow$ Tìm kiếm đa tầng & Xếp hạng bài báo liên quan (Trang đầu tiên)**.

---

## 1. Cấu trúc thư mục dự án

```text
do-an-2-bao-the-thao/
├── data/
│   ├── images/                     # Bộ dữ liệu kiểm thử gồm 30 ảnh báo thể thao (01.jpg -> 30.jpg)
│   └── ground_truth.csv            # Đáp án chuẩn: văn bản gốc, 5 từ khóa chuẩn, nhãn 5 tiêu chí
├── modules/
│   ├── __init__.py                 # Đánh dấu thư mục là Python package
│   ├── ocr_tools.py                # Tiền xử lý hình học ngầm + 2 công cụ OCR (Tesseract & EasyOCR)
│   ├── keyword_tools.py            # Phân tách cấu trúc bài báo + 2 công cụ từ khóa (YAKE! & KeyBERT)
│   ├── text_postprocess.py         # Lọc header in ấn, sửa lỗi OCR, mở rộng tên riêng & khử trùng lặp mờ
│   └── search_tool.py              # Tìm kiếm đa tầng song song (Google News RSS + DuckDuckGo ddgs) & xếp hạng RRF
├── evaluation/
│   ├── eval_ocr.py                 # Script chạy thực nghiệm & chấm điểm so sánh Tesseract vs. EasyOCR
│   ├── eval_keywords.py            # Script chạy thực nghiệm & chấm điểm so sánh YAKE! vs. KeyBERT
│   └── results/                    # Kết quả chấm điểm chi tiết xuất ra file CSV
├── app.py                          # Giao diện Web Streamlit (tích hợp toàn bộ pipeline tối ưu nhất)
├── requirements.txt                # Danh sách các thư viện Python cần cài đặt
├── .gitignore                      # Loại trừ môi trường ảo (venv/), file cache (__pycache__/) khi đẩy GitHub
└── README.md                       # Tài liệu mô tả dự án, kiến trúc tích hợp và hướng dẫn chạy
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

- **Công thức đo lường định lượng (`evaluation/eval_ocr.py`):**
  - Chuẩn hóa văn bản về chữ thường, loại bỏ dấu câu và tách từ. Dùng `Counter` giao nhau để đếm chính xác số từ nhận dạng đúng (có xét tần suất xuất hiện của từng từ):
    $$A_i = \frac{\text{Số từ nhận dạng đúng trong ảnh } i}{\text{Tổng số từ chuẩn Ground Truth trong ảnh } i}$$
  - Tính điểm trung bình $\bar{A}_k$ cho từng tiêu chí $k$, sau đó tính **Điểm tổng hợp có trọng số**:
    $$\text{Score}_{\text{OCR}} = \sum_{k=1}^{5} w_k \cdot \bar{A}_k$$

- **Kết quả thực nghiệm thực tế trên 30 ảnh:**

| Tiêu chí | Trọng số | Tesseract OCR | EasyOCR | Công cụ tốt hơn |
| :--- | :-: | :-: | :-: | :--- |
| Góc chụp (`goc_chup`) | 0.20 | 71.11% | **74.64%** | EasyOCR |
| Nền ảnh (`nen_anh`) | 0.20 | 62.85% | **74.12%** | EasyOCR |
| Thông tin nhiễu (`nhieu`) | 0.20 | 56.94% | **62.18%** | EasyOCR |
| Phông chữ (`phong_chu`) | 0.20 | 65.76% | **72.07%** | EasyOCR |
| Số lượng chữ (`so_luong_chu`) | 0.20 | 79.00% | **79.04%** | EasyOCR |
| **Điểm tổng hợp có trọng số** | **1.00** | **67.13%** | **72.41%** | **EasyOCR (+5.28%)** |

- **Kết luận chọn công cụ OCR:** Chọn **EasyOCR** để tích hợp vào ứng dụng web vì vượt trội trên cả 5/5 tiêu chí, đặc biệt cách biệt lớn ở các ảnh nền phức tạp (`+11.27%`), phông chữ nghiêng/khó (`+6.31%`) và ảnh nhiễu (`+5.24%`).

---

### 3.2. Công đoạn Trích xuất từ khóa: YAKE! vs. KeyBERT

- **Cách đánh giá & Công thức (`evaluation/eval_keywords.py`):**
  - Đầu vào là văn bản thực tế do **EasyOCR** trích xuất ở bước trên (phản ánh đúng điều kiện chạy thật của hệ thống).
  - Mỗi công cụ rút ra tối đa 10 từ khóa ($K_i$) và đối chiếu với **5 từ khóa chuẩn của con người** ($H_i$). Một từ khóa chuẩn được tính là **khớp** nếu trùng/bao hàm hoặc giao thoa từ $\ge 50\%$:
    $$R_i = \frac{\text{Số từ khóa trong } H_i \text{ khớp với } K_i}{5}$$
  - Tính trung bình theo từng tiêu chí và tổng hợp có trọng số ($w_k = 0.20$).

- **Kết quả thực nghiệm thực tế trên 30 ảnh:**

| Tiêu chí | Trọng số | YAKE! | KeyBERT | Công cụ tốt hơn |
| :--- | :-: | :-: | :-: | :--- |
| Góc chụp (`goc_chup`) | 0.20 | 80.00% | 80.00% | Hòa |
| Nền ảnh (`nen_anh`) | 0.20 | 76.00% | 76.00% | Hòa |
| Thông tin nhiễu (`nhieu`) | 0.20 | 60.00% | **63.33%** | KeyBERT |
| Phông chữ (`phong_chu`) | 0.20 | 93.33% | 93.33% | Hòa |
| Số lượng chữ (`so_luong_chu`) | 0.20 | 50.00% | 50.00% | Hòa |
| **Điểm tổng hợp có trọng số** | **1.00** | **71.87%** | **72.53%** | **KeyBERT (+0.66%)** |

- **Kết luận chọn công cụ Từ khóa:** Chọn **KeyBERT** (dùng mô hình đa ngôn ngữ `paraphrase-multilingual-MiniLM-L12-v2` kết hợp `use_mmr=True` để đa dạng hóa từ khóa) vì đạt điểm tổng hợp cao hơn và xử lý văn bản bị nhiễu OCR ổn định hơn nhờ hiểu ngữ nghĩa thay vì chỉ đếm tần suất bề mặt.

---

## 4. Kiến trúc chi tiết 3 bước xử lý trong hệ thống

### Bước 1: Tiền xử lý hình học (chạy ngầm) & Nhận dạng văn bản (`modules/ocr_tools.py`)
Trước khi đọc chữ, ảnh đầu vào đi qua hàm `auto_correct_image` (mã nguồn chia gọn thành 4 khối: cấu hình, hiệu chỉnh hình học, Tesseract và EasyOCR):
1. **Kéo phẳng góc xéo (`_try_perspective_unwrap`):** Phát hiện khung tứ giác của tờ báo khi chụp nghiêng góc máy để biến đổi phối cảnh về hình chữ nhật phẳng.
2. **Căn thẳng góc nghiêng chính xác $\pm 0.25^\circ$ (`_estimate_skew_angle`):** Dùng lọc hình thái học **Black-Hat** chỉ giữ lại nét chữ nhỏ (bỏ qua viền đen mặt bàn/bàn phím), sau đó quét **phương sai hình chiếu ngang** 2 pha (thô bước $2^\circ$, tinh bước $0.25^\circ$) để xoay ngang dòng chữ.
3. **Cắt gọn vùng giấy báo (`_crop_to_paper_region`):** Loại bỏ vùng nền tối thừa xung quanh để tập trung độ phân giải vào chữ.
4. **Chống lật gương & xoay ngược (`_detect_and_fix_flip_and_rotation`):** Quét nhanh trên ảnh thu nhỏ `640px` và thoát sớm ngay khi ảnh gốc đã đọc rõ tiếng Việt để tiết kiệm thời gian; tự động xử lý ảnh ngược $180^\circ$, xoay ngang $90^\circ$/$270^\circ$ hoặc lật gương.
5. **Đọc chữ bằng EasyOCR (`ocr_easyocr`):** Tối ưu tốc độ trên CPU với `canvas_size=1600`, `batch_size=8`, gom hộp chữ thành dòng chặt theo tọa độ dọc (ngưỡng `0.48` tránh trộn dòng tiêu đề với thân bài) và có lượt dự phòng đọc ảnh gốc nếu bản tiền xử lý đọc ra quá ít chữ.

### Bước 2: Làm sạch văn bản & Trích xuất từ khóa trọng tâm (`modules/text_postprocess.py` & `modules/keyword_tools.py`)
1. **Làm sạch văn bản OCR (`clean_ocr_raw_text`):**
   - Chuyển dấu gạch dưới rác (`_`) giữa các từ thành khoảng trắng.
   - Sửa các lỗi chính tả OCR tiếng Việt mang tính hệ thống (vd: *Việt năm* $\rightarrow$ *Việt Nam*, *Para Gamcs* $\rightarrow$ *Para Games*, *thể thaq* $\rightarrow$ *thể thao*, *cơ vua* $\rightarrow$ *cờ vua*, *Phvc* $\rightarrow$ *Phục*).
   - Tự động tách bỏ dòng header in ấn trình duyệt (dạng đầy đủ `11/22/26. 10-20 AM ...` lẫn dạng chỉ có giờ `10.20 AM ...`), ngày giờ xuất bản và dòng tiêu đề lặp bị cắt cụt ở mép giấy.
2. **Phân tách cấu trúc (`parse_article_structure(..., fetch_url=False)`):** Tách phần thân bài sạch khỏi siêu dữ liệu phụ (tên báo, tác giả, liên kết URL); tắt truy cập URL đồng bộ để web không bị treo chờ mạng.
3. **Trích xuất & Phân nhóm từ khóa (`extract_keywords_keybert` & `extract_keyword_groups`):** Rút dư `top_n=10` ứng viên từ khóa ngữ nghĩa bằng KeyBERT và phân loại vào 8 nhóm thực thể thể thao (Cầu thủ/VĐV, HLV, Đối thủ, Giải đấu, Môn thể thao/Đội tuyển, Kết quả, Tỉ số/Thành tích, Thời gian).
4. **Hậu xử lý chuẩn hóa từ khóa (`refine_keywords` & `refine_keyword_groups`):**
   - **Mở rộng tên riêng bị cắt cụt:** Đối chiếu ngược lại văn bản gốc để khôi phục trọn vẹn tên người 4+ chữ (*Trịnh Thị Bích* $\rightarrow$ *Trịnh Thị Bích Như*, *Nguyễn Thị Mỹ* $\rightarrow$ *Nguyễn Thị Mỹ Linh*), tên đội tuyển (*đội tuyển bóng chuyền nữ Việt* $\rightarrow$ *... Việt Nam*) và năm giải đấu.
   - **Khử trùng lặp mờ:** Loại bỏ các mảnh từ khóa bị cắt cụt ở mép giấy hoặc lệch 1 ký tự OCR (vd: *Para Gan*) khi đã có cụm đầy đủ hơn (*ASEAN Para Games 2023*).

### Bước 3: Tìm kiếm đa tầng song song & Xếp hạng bài báo (`modules/search_tool.py`)
Thay vì ghép toàn bộ 6 từ khóa vào 1 câu truy vấn dài (rất dễ ra 0 kết quả nếu dính 1 từ nhiễu OCR như `Premior`), bộ tìm kiếm thực hiện **Truy vấn đa tầng song song (Multi-Query Fan-out)**:
1. **Lập kế hoạch truy vấn (`_build_search_plan`):** Tự động cô lập từ đơn nghiễu OCR, tách bộ từ khóa thành **4–5 truy vấn gọn** ghép theo cặp thực thể **Tên VĐV/HLV** (đặt trong ngoặc kép `"..."`, tự bỏ chức danh như `HLV` để khớp rộng hơn) kết hợp với **Giải đấu / Môn thể thao / Đội tuyển**.
2. **Gọi song song 2 nguồn tìm kiếm (`ThreadPoolExecutor`):**
   - **Google News RSS** (`hl=vi&gl=VN&ceid=VN:vi`): truy xuất nhanh tin tức báo chí Việt Nam chính thống.
   - **DuckDuckGo Web (`ddgs`)**: tìm sâu trong toàn văn trang web để lấy đoạn trích nằm giữa bài báo (nơi thường xuất hiện tên VĐV).
3. **Hợp nhất, chống trang rác & Xếp hạng (RRF + Số từ khóa khớp):**
   - Khử trùng lặp theo URL chuẩn hóa và độ tương đồng tiêu đề (Jaccard $\ge 0.72$), ưu tiên giữ link báo gốc trực tiếp và đoạn trích dài nhất.
   - So khớp từ khóa có bỏ dấu và dung sai 1 ký tự OCR; **bắt buộc bài báo phải khớp trực tiếp ít nhất 1 từ khóa** trên tiêu đề/trích đoạn/URL mới được giữ lại (chặn tuyệt đối các trang rác không liên quan).
   - Xếp hạng ưu tiên bài khớp nhiều từ khóa nhất kết hợp điểm đồng thuận đa truy vấn (**RRF**) và điểm cộng thực thể VĐV, ưu tiên hiển thị các bài khớp từ 2 từ khóa trở lên.

---

## 5. Cách tích hợp các công cụ thành ứng dụng Web (`app.py`)

Ứng dụng web được xây dựng bằng **Streamlit** theo kiến trúc tách bạch rõ ràng giữa **tầng xử lý (`modules/`)** và **tầng hiển thị (`app.py`)**. Khi người dùng tải một bức ảnh lên web, dữ liệu chảy qua 4 điểm nối chính sau:

```text
Người dùng tải ảnh (.jpg/.png) trên trình duyệt (app.py)
        │
        ├──► [Khởi động 1 lần] warmup_models() [@st.cache_resource]
        │         └── Nạp sẵn EasyOCR + KeyBERT vào RAM khi mở web
        │
        ├──► [Xử lý ảnh & lưu đệm] process_uploaded_image(img_bytes) [@st.cache_data]
        │         ├── 1. modules/ocr_tools.py        : auto_correct_image() -> ocr_easyocr()
        │         ├── 2. modules/text_postprocess.py : clean_ocr_raw_text()
        │         ├── 3. modules/keyword_tools.py    : parse_article_structure() -> extract_keywords_keybert() -> extract_keyword_groups()
        │         └── 4. modules/text_postprocess.py : refine_keywords() & refine_keyword_groups()
        │
        ├──► [Tìm kiếm & lưu đệm 10 phút] cached_search(keywords, ...) [@st.cache_data(ttl=600)]
        │         └── 5. modules/search_tool.py      : search_related_articles() (Google News RSS + ddgs song song)
        │
        └──► [Hiển thị 4 mục giao diện tối giản]
                  ├── Cột trái  : 1. Hình ảnh đầu vào
                  └── Cột phải  : 2. Văn bản trích xuất (+ expander Thông tin phụ)
                                  3. Từ khóa trọng tâm (+ expander Phân loại nhóm thực thể)
                                  4. Bài báo liên quan (_render_search_results)
```

### Các điểm thiết kế quan trọng trong `app.py`
- **Giao diện tối giản, tập trung vào kết quả:** Cố định bộ công cụ tốt nhất từ thực nghiệm (EasyOCR + KeyBERT + Google News/DuckDuckGo), ẩn toàn bộ bước xoay/cắt ảnh chạy ngầm; thanh bên trái (`st.sidebar`) chỉ giữ 2 thanh trượt thực dụng là **Số từ khóa dùng để tìm kiếm (3–8)** và **Số bài báo hiển thị (5–12)**.
- **Tối ưu tốc độ phản hồi bằng 2 lớp Cache:**
  - `@st.cache_resource` (`warmup_models`): nạp mô hình AI một lần duy nhất lúc mở web, giúp mỗi ảnh tải lên sau đó không tốn thêm 10–15 giây khởi động lại mô hình.
  - `@st.cache_data` (`process_uploaded_image` và `cached_search`): lưu đệm theo nội dung ảnh (`img_bytes`) và bộ từ khóa, giúp thao tác kéo thanh trượt đổi số lượng từ khóa/bài báo phản hồi tức thì (`< 0.1 giây`) mà không cần chạy lại OCR.
- **Tách hàm hiển thị rõ ràng:** Các khối giao diện được tách thành 3 hàm nhỏ (`_render_metadata_expander`, `_render_keyword_groups`, `_render_search_results`) giúp mã nguồn `app.py` ngắn gọn, dễ đọc và dễ bảo trì cho cả nhóm.

---

## 6. Công nghệ & Thư viện sử dụng

| Nhóm | Công cụ / Thư viện | Vai trò trong dự án |
| :--- | :--- | :--- |
| **Ngôn ngữ & Giao diện** | Python 3.10/3.11, Streamlit | Ngôn ngữ lập trình chính và xây dựng giao diện Web |
| **Xử lý ảnh & OCR** | OpenCV (`opencv-python`), Pillow, NumPy, EasyOCR, PyTorch, Tesseract OCR (`pytesseract`) | Tiền xử lý hình học ảnh, nhận dạng chữ tiếng Việt + tiếng Anh |
| **NLP & Từ khóa** | KeyBERT, `sentence-transformers`, YAKE! | Trích xuất từ khóa ngữ nghĩa và đối sánh thực nghiệm |
| **Tìm kiếm** | `ddgs`, `requests`, `xml.etree.ElementTree`, `concurrent.futures` | Tìm kiếm đa tầng song song (Google News RSS + DuckDuckGo Web) và xếp hạng RRF |
| **Đánh giá dữ liệu** | Pandas, OpenPyXL | Đọc `ground_truth.csv`, tính điểm định lượng và xuất bảng CSV |

---

## 7. Hướng dẫn cài đặt, chạy và kiểm thử toàn bộ dự án (đến tiến trình hiện tại)

### Bước 1: Chuẩn bị môi trường
1. Cài đặt **Python 3.10 hoặc 3.11** (tick *Add python.exe to PATH* khi cài trên Windows).
2. *(Chỉ cần nếu chạy lại kịch bản đánh giá `eval_ocr.py` có so sánh Tesseract)* Cài đặt **Tesseract-OCR** kèm gói ngôn ngữ tiếng Việt (`vie`) tại `C:\Program Files\Tesseract-OCR\tesseract.exe`.

### Bước 2: Tải mã nguồn và cài đặt đầy đủ thư viện
Mở Terminal (PowerShell trên Windows) tại thư mục muốn lưu dự án và chạy lần lượt:

```powershell
# 1. Clone dự án từ GitHub
git clone [https://github.com/](https://github.com/)<username>/do-an-2-bao-the-thao.git
cd do-an-2-bao-the-thao

# 2. Tạo và kích hoạt môi trường ảo
python -m venv venv
.\venv\Scripts\Activate.ps1
# (Nếu dùng macOS / Linux: source venv/bin/activate)

# 3. Cài đặt toàn bộ thư viện và cập nhật gói tìm kiếm ddgs mới nhất
pip install -r requirements.txt
pip install -U ddgs
```

### Bước 3: Kiểm tra cú pháp toàn hệ thống (tùy chọn)
Trước khi chạy web hoặc sau khi chỉnh sửa mã nguồn, kiểm tra nhanh toàn bộ các module để bảo đảm không có lỗi cú pháp:

```powershell
python -m py_compile app.py modules/ocr_tools.py modules/keyword_tools.py modules/text_postprocess.py modules/search_tool.py
```
*(Nếu lệnh chạy xong không in ra lỗi nghĩa là toàn bộ mã nguồn đều sạch cú pháp).*

### Bước 4: Khởi chạy ứng dụng Web hoàn chỉnh
```powershell
streamlit run app.py
```
- Trình duyệt sẽ tự động mở tại địa chỉ `http://localhost:8501`.
- Lần đầu mở web, hệ thống hiển thị *"Đang khởi tạo hệ thống lần đầu..."* khoảng 10–15 giây để nạp sẵn EasyOCR và KeyBERT vào RAM.
- Tải lên bất kỳ hình ảnh bài báo thể thao nào trong `data/images/` (hoặc ảnh chụp thực tế `.jpg`, `.png`) để xem đầy đủ 4 phần: **Hình ảnh đầu vào $\rightarrow$ Văn bản trích xuất đã làm sạch $\rightarrow$ Từ khóa trọng tâm & phân nhóm $\rightarrow$ Danh sách bài báo liên quan xếp hạng theo độ khớp**.
- Có thể kéo 2 thanh trượt ở thanh bên trái để thay đổi **Số từ khóa dùng để tìm kiếm** và **Số bài báo hiển thị** theo thời gian thực.

### Bước 5: Chạy lại bộ thực nghiệm đánh giá 30 ảnh (tùy chọn)
```powershell
# Đánh giá & so sánh Tesseract OCR vs. EasyOCR trên 30 ảnh
python evaluation/eval_ocr.py

# Đánh giá & so sánh YAKE! vs. KeyBERT trên 30 ảnh
python evaluation/eval_keywords.py
```
Kết quả chấm điểm chi tiết từng ảnh và bảng tổng hợp theo 5 tiêu chí sẽ được tự động lưu vào thư mục `evaluation/results/`.

### Bước 6: Đồng bộ cập nhật mã nguồn lên GitHub (dành cho thành viên nhóm)
```powershell
git status
git add .
git commit -m "docs: cap nhat README hoan chinh theo tien trinh hien tai"
git push
```