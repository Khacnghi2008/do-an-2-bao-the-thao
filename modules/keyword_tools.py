import re
import html
import urllib.request
import unicodedata
import yake

VN_UPPER = "A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
VN_LOWER = "a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
VN_WORD_CHARS = VN_UPPER + VN_LOWER + "0-9"

TRIM_PUNCT_RE = re.compile(rf"^[^{VN_WORD_CHARS}]+|[^{VN_WORD_CHARS}]+$")
MIXED_CASE_RE = re.compile(rf"[{VN_LOWER}][{VN_UPPER}]")
TITLE_CASE_NAME_WORD_RE = re.compile(rf"^[{VN_UPPER}][{VN_LOWER}]+$")
CAP_WORD_PAT = rf"[{VN_UPPER}][{VN_LOWER}]+"

# Quy tắc âm tiết tiếng Việt chuẩn (chặn từ lỗi/ngoại lai như Any, ares, atl, dhe, toma, Rah...)
VN_SYLLABLE_RE = re.compile(
    r"^(?:ngh|ng|nh|ch|tr|th|ph|kh|gh|gi|qu|[bcdghklmnprstvx])?"
    r"(?:[aeiouy]{1,3})"
    r"(?:ch|ng|nh|[cmnpt])?$"
)

VN_ACCENTED_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]"
)

VALID_VN_ALPHABET = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/-–:"
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)

KNOWN_SPORTS_ACRONYMS = {
    "HCV", "HCB", "HCĐ", "HCD", "HLV", "AVC", "ASEAN", "SEA", "BTC", "USD",
    "FPF", "RDFPF", "VĐV", "VDV", "CR7", "UEFA", "FIFA", "AFC", "NBA", "ATP",
    "WTA", "VN", "CLB", "ASIAD", "S4", "S6", "SB3", "SB5", "SM6", "B1", "B2B3",
    "U23", "U19", "U20", "F1",
}

# Các từ tiếng Anh/từ nhiễu thông thường không bao giờ là thành phần tên VĐV/HLV
ENGLISH_NON_NAME_WORDS = {
    "any", "the", "and", "for", "are", "but", "not", "you", "all", "can",
    "had", "her", "was", "one", "our", "out", "pit", "atl", "set", "top",
    "new", "old", "big", "day", "man", "way", "may", "now", "get", "has",
    "his", "how", "its", "let", "put", "say", "she", "too", "use", "who",
    "why", "via", "per", "pro", "live", "edit", "share", "print", "page",
    "home", "news", "view", "more", "next", "prev", "back", "link", "http",
    "https", "www", "com", "htm", "html", "press", "images", "getty",
    "ares", "toma", "dhe", "peace", "sports", "match", "score", "final",
    "round", "group", "stage", "world", "classic", "diamond", "talks",
    "matchroom", "cuetec", "wnt", "tv", "cambodia", "kazakhs"
}

BOUNDARY_STOPWORDS = {
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "hai", "ba", "bốn", "người", "này", "đó", "ấy", "kia",
    "đã", "đang", "ang", "sẽ", "tại", "khi", "lúc", "từ", "đến", "trên", "dưới",
    "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên", "bởi", "để",
    "tiếp", "tục", "nhanh", "chóng", "rất", "vẫn", "còn", "côn", "con", "từng", "thậm",
    "chí", "đáng", "chú", "ý", "tạo", "ra", "lên", "xuống", "vào", "lại",
    "qua", "tới", "sang", "nhờ", "dù", "tuy", "nhiên", "sao", "nếu", "ở",
    "cùng", "không", "chỉ", "bị", "làm", "họ", "anh", "cô", "ông", "chúng",
    "ta", "mình", "hơn", "nhất", "nhiều", "ít", "mọi", "cả", "đều", "rồi",
    "thì", "mà", "hay", "hoặc", "theo", "nêu", "rõ", "rằng", "thể", "hiện",
    "vượt", "kết", "thúc", "khép", "rút", "ngắn", "bảo", "vệ", "thành",
    "công", "nỗ", "lực", "cực", "ấn", "tượng", "tuyệt", "vời", "khởi", "đầu",
    "tiếc", "chắc", "chắn", "tổng", "cộng", "đồng", "nghĩa", "tính", "thời",
    "điểm", "quan", "trọng", "cách", "biệt", "lớn", "nhỏ", "dễ", "dàng",
    "bỏ", "xa", "dự", "kiến", "diễn", "mang", "phụ", "thuộc", "quyết", "định",
    "khai", "trích", "gay", "gắt", "so", "sánh", "trường", "hợp", "chấp",
    "hành", "hiệu", "liên", "an", "ủi", "thứ", "bậc", "trung", "bình",
    "tổ", "chức", "nhân", "tố", "sự", "xuất", "sắc", "sức", "mạnh", "thế",
    "trận", "điều", "bước", "phải", "mất", "vị", "trí", "lập", "đạt", "giành",
    "sở", "hữu", "vận", "động", "viên", "tấm", "ghi", "dấu", "áp", "chót",
    "án", "đời", "lôi", "gần", "thi", "đấu", "đoàn", "hội", "khu", "khuyết",
    "tật", "peace", "live", "sports", "press", "cats", "drts", "hi", "cv", "bằng",
    "link", "nội", "dung", "dân", "trí", "tác", "giả", "ảnh", "nguồn", "bài",
    "báo", "nay", "lần", "mới", "vừa", "tự", "tin", "cao", "biến", "hóa",
    "đối", "thủ", "chính", "phần", "thưởng", "quả", "giới", "hàng", "top",
    "gồm", "đề", "cập", "phạt", "khiến", "giải", "lâu", "gow", "nit", "ngw",
    "ae", "cá", "nhân", "môn", "hạng", "thương", "tích", "ếch", "bướm", "phụ",
    "any", "set", "pit", "ares", "toma"
}

VIETNAMESE_STOPWORDS = list(BOUNDARY_STOPWORDS)


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text))


def _remove_accents(text: str) -> str:
    text = _nfc(text).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


BOUNDARY_STOPWORDS_NORM = {_remove_accents(w).lower() for w in BOUNDARY_STOPWORDS}

SPORTS_DOMAIN_ANCHORS = {
    "bong", "chuyen", "boi", "loi", "vua", "chop", "pool",
    "cup", "league", "games", "para", "asean", "avc", "nations", "premier",
    "vo", "dich", "chung", "ket", "ban", "vong", "bang", "hcv",
    "hcb", "hcd", "huy", "chuong", "hlv", "tuyen", "kinh", "ngu",
    "billiards", "cam", "hon", "hop", "tiep", "suc", "cau", "long",
    "quan", "vot", "dien", "kazakhstan", "ronaldo", "bo", "dao", "nha",
    "campuchia", "florida", "thang", "thua", "that", "bai", "ty", "ti",
    "so", "dang", "quang", "phuc", "thu", "a", "quan", "tay", "co",
    "nam", "ngay"
}

VN_SURNAMES_NORM = {
    "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo",
    "dang", "bui", "do", "ho", "ngo", "duong", "ly", "trinh", "dao", "dinh",
    "lam", "mai", "to", "truong", "doan", "cao", "chu", "ta", "bach", "luong",
    "quach", "thai", "kieu", "nghiem", "ha", "mac", "chau", "luu", "tang",
    "vuong", "phung", "danh", "trieu", "ton", "tieu", "la", "khong", "thach",
    "son", "kim", "au", "giang", "ung", "tu", "vien", "dam",
}

# Bảng khôi phục dấu tiếng Việt toàn diện cho Họ -> Tên đệm -> Tên chính của VĐV/HLV Việt Nam
VN_SURNAME_ACCENT_FIX = {
    "nguyen": "Nguyễn", "tran": "Trần", "le": "Lê", "pham": "Phạm",
    "hoang": "Hoàng", "huynh": "Huỳnh", "vu": "Vũ", "vo": "Võ",
    "dang": "Đặng", "bui": "Bùi", "do": "Đỗ", "ho": "Hồ", "ngo": "Ngô",
    "duong": "Dương", "ly": "Lý", "trinh": "Trịnh", "dao": "Đào",
    "dinh": "Đinh", "lam": "Lâm", "truong": "Trương", "doan": "Đoàn",
    "ta": "Tạ", "luong": "Lương", "quach": "Quách", "thai": "Thái",
    "kieu": "Kiều", "nghiem": "Nghiêm", "ha": "Hà", "mac": "Mạc",
    "chau": "Châu", "luu": "Lưu", "tang": "Tăng", "vuong": "Vương",
    "phung": "Phùng", "trieu": "Triệu", "ton": "Tôn", "tieu": "Tiêu",
}

VN_MIDDLE_ACCENT_FIX = {
    "thi": "Thị", "van": "Văn", "quoc": "Quốc", "thanh": "Thành",
    "tien": "Tiến", "bich": "Bích", "ngoc": "Ngọc", "minh": "Minh",
    "my": "Mỹ", "le": "Lê", "tuan": "Tuấn", "hoang": "Hoàng",
    "quang": "Quang", "xuan": "Xuân", "duc": "Đức", "cong": "Công",
    "trung": "Trung", "huu": "Hữu", "anh": "Anh", "thu": "Thu",
    "hong": "Hồng", "khanh": "Khánh", "bao": "Bảo", "hoai": "Hoài",
    "dieu": "Diệu", "phuong": "Phương", "hai": "Hải", "nhat": "Nhật",
    "manh": "Mạnh", "trong": "Trọng", "duy": "Duy", "gia": "Gia",
}

VN_GIVEN_NAME_ACCENT_FIX = {
    "hoang": "Hoàng", "nhu": "Như", "kiet": "Kiệt", "dat": "Đạt",
    "hai": "Hải", "tung": "Tùng", "hong": "Hồng", "huong": "Hương",
    "xuan": "Xuân", "tuan": "Tuấn", "viet": "Việt", "duc": "Đức",
    "hieu": "Hiếu", "ngoc": "Ngọc", "phuong": "Phương", "huyen": "Huyền",
    "thao": "Thảo", "son": "Sơn", "tien": "Tiến", "hung": "Hùng",
    "dung": "Dũng", "cuong": "Cường", "phuc": "Phúc", "nghia": "Nghĩa",
    "bao": "Bảo", "chau": "Châu", "manh": "Mạnh", "trong": "Trọng",
    "cong": "Công", "thang": "Thắng", "tri": "Trí", "khanh": "Khánh",
    "quyen": "Quyền", "duyen": "Duyên", "yen": "Yến", "tuyen": "Tuyền",
    "quynh": "Quỳnh", "hang": "Hằng", "loc": "Lộc", "phat": "Phát",
    "tai": "Tài", "truong": "Trường", "vu": "Vũ", "ha": "Hà", "tu": "Tú",
    "thanh": "Thành", "cuong": "Cường", "vinh": "Vinh", "nhat": "Nhật",
    "duong": "Dương", "luong": "Lương", "phuoc": "Phước", "thien": "Thiện",
}

# Các cặp tên gọi tắt 2 từ phổ biến trong thể thao Việt Nam khi OCR mất dấu
VN_SHORT_NAME_PAIR_FIX = {
    "danh hoa": "Danh Hòa",
    "bich thuy": "Bích Thủy",
    "thanh thuy": "Thanh Thúy",
    "tuan kiet": "Tuấn Kiệt",
    "quoc hoang": "Quốc Hoàng",
    "bich nhu": "Bích Như",
    "xuan son": "Xuân Son",
    "quang hai": "Quang Hải",
    "tien linh": "Tiến Linh",
    "hoang duc": "Hoàng Đức",
    "thanh hai": "Thanh Hải",
    "tien dat": "Tiến Đạt",
    "thanh trung": "Thành Trung",
    "thanh tung": "Thanh Tùng",
    "duc chung": "Đức Chung",
}

# Bảng khôi phục dấu tự động cho các cụm thuật ngữ báo thể thao khi OCR làm rớt dấu
SPORTS_PHRASE_ACCENT_FIXES = [
    (r"\bdoi\s+tuyen\s+bong\s+chuyen\s+nu\s+viet\s+nam\b", "đội tuyển bóng chuyền nữ Việt Nam"),
    (r"\bdoi\s+tuyen\s+bong\s+chuyen\s+nam\s+viet\s+nam\b", "đội tuyển bóng chuyền nam Việt Nam"),
    (r"\bbong\s+chuyen\s+nu\s+viet\s+nam\b", "bóng chuyền nữ Việt Nam"),
    (r"\bbong\s+chuyen\s+nam\s+viet\s+nam\b", "bóng chuyền nam Việt Nam"),
    (r"\bbong\s+chuyen\s+nu\b", "bóng chuyền nữ"),
    (r"\bbong\s+chuyen\s+nam\b", "bóng chuyền nam"),
    (r"\bbong\s+chuyen\b", "bóng chuyền"),
    (r"\blien\s+doan\s+bong\s+da\s+bo\s+dao\s+nha\b", "Liên đoàn bóng đá Bồ Đào Nha"),
    (r"\bdoi\s+tuyen\s+bo\s+dao\s+nha\b", "đội tuyển Bồ Đào Nha"),
    (r"\bdoi\s+tuyen\s+viet\s+nam\b", "đội tuyển Việt Nam"),
    (r"\btuyen\s+co\s+vua\s+viet\s+nam\b", "tuyển cờ vua Việt Nam"),
    (r"\bboi\s+loi\s+viet\s+nam\b", "bơi lội Việt Nam"),
    (r"\bboi\s+loi\b", "bơi lội"),
    (r"\bbong\s+da\b", "bóng đá"),
    (r"\bco\s+vua\b", "cờ vua"),
    (r"\bco\s+chop\b", "cờ chớp"),
    (r"\btay\s+co\s+viet\s+nam\b", "tay cơ Việt Nam"),
    (r"\bco\s+thu\s+viet\s+nam\b", "cơ thủ Việt Nam"),
    (r"\bnam\s+kinh\s+ngu\b", "nam kình ngư"),
    (r"\bnu\s+kinh\s+ngu\b", "nữ kình ngư"),
    (r"\bkinh\s+ngu\b", "kình ngư"),
    (r"\bviet\s+nam\b", "Việt Nam"),
    (r"\bbo\s+dao\s+nha\b", "Bồ Đào Nha"),
    (r"\btay\s+ban\s+nha\b", "Tây Ban Nha"),
    (r"\bhan\s+quoc\b", "Hàn Quốc"),
    (r"\bthai\s+lan\b", "Thái Lan"),
    (r"\bnhat\s+ban\b", "Nhật Bản"),
    (r"\btrung\s+quoc\b", "Trung Quốc"),
    (r"\bhang\s+ba\s+chau\s+a\b", "hạng ba châu Á"),
    (r"\btranh\s+hang\s+ba\b", "tranh hạng ba"),
    (r"\blen\s+ngoi\s+vo\s+dich\b", "lên ngôi vô địch"),
    (r"\bcup\s+vo\s+dich\b", "Cúp vô địch"),
    (r"\bvo\s+dich\b", "vô địch"),
    (r"\bdang\s+quang\b", "đăng quang"),
    (r"\ba\s+quan\b", "Á quân"),
    (r"\bchung\s+ket\b", "chung kết"),
    (r"\bban\s+ket\b", "bán kết"),
    (r"\bcam\s+thi\s+dau\b", "cấm thi đấu"),
    (r"\bcu\s+dup\s+hcv\b", "cú đúp HCV"),
    (r"\bhuy\s+chuong\s+vang\b", "huy chương vàng"),
    (r"\bhuy\s+chuong\s+bac\b", "huy chương bạc"),
    (r"\bhuy\s+chuong\s+dong\b", "huy chương đồng"),
    (r"\bchien\s+thang\b", "chiến thắng"),
    (r"\bthat\s+bai\b", "thất bại"),
    (r"\bphuc\s+thu\b", "phục thù"),
    (r"\bdong\s+doi\b", "đồng đội"),
    (r"\btu\s+do\b", "tự do"),
    (r"\bboi\s+ech\b", "bơi ếch"),
    (r"\bboi\s+buom\b", "bơi bướm"),
    (r"\bhon\s+hop\b", "hỗn hợp"),
    (r"\btiep\s+suc\b", "tiếp sức"),
    (r"\bti\s+so\b", "tỉ số"),
    (r"\bty\s+so\b", "tỷ số"),
    (r"\bthang\s+(\d{1,2}-\d{1,2})\b", r"thắng \1"),
    (r"\bngay\s+(\d{1,2}/\d{1,2})\b", r"ngày \1"),
    (r"\bthang\s+(\d{1,2}(?:/\d{4})?)\b", r"tháng \1"),
    (r"\bnam\s+(20\d{2})\b", r"năm \1"),
]

NON_ATHLETE_PROPER_NORMS = {
    "viet nam", "campuchia", "cambodia", "cambodia press", "press", "getty",
    "getty images", "reuters", "afp", "ttxvn", "kazakhstan", "kazakhs",
    "han quoc", "trung quoc", "nhat ban", "thai lan", "indonesia", "malaysia",
    "singapore", "philippines", "myanmar", "lao", "brunei", "bo dao nha",
    "tay ban nha", "phap", "duc", "ha lan", "brazil", "argentina", "florida",
    "paris", "london", "tokyo", "seoul", "bangkok", "phnom penh", "ha noi",
    "tp hcm", "dong nam a", "chau a", "chau au", "the gioi", "my",
    "lien doan", "hoi dong", "ban nghiep du", "luat ky luat", "dai hoi",
    "dan tri", "vnexpress", "tuoi tre", "thanh nien", "vietnamnet", "lao dong",
    "tien phong", "bong da", "bong chuyen", "boi loi", "co vua", "co chop",
    "viet", "kim anh", "h long", "thu hai", "thu ba", "thu tu", "thu nam",
    "thu sau", "thu bay", "chu nhat", "btc", "ban to chuc", "usd", "euro",
    "chung ta", "the nhung", "tuy nhien", "sang set", "toi set"
}

STRICT_NON_NAME_START = {
    "trong", "tren", "duoi", "tai", "theo", "voi", "cung", "nhung", "tuy",
    "du", "neu", "khi", "luc", "sau", "truoc", "tu", "den", "day", "do",
    "nay", "cac", "mot", "hai", "ba", "bon", "nam", "nhieu", "moi", "ca",
    "ket", "khoi", "doi", "hanh", "vong", "tran", "giai", "mon", "cup",
    "tuyen", "lien", "hoi", "ban", "luat", "chu", "thu", "ngay", "thang",
    "o", "la", "co", "da", "dang", "se", "bi", "duoc", "khong", "chi", "rat",
    "qua", "kha", "vua", "van", "con", "tung", "tham", "sang", "toi", "nho",
    "vi", "boi", "de", "phuc", "phu", "gianh", "hang", "tranh", "vo", "chung",
    "quoc", "chau", "dong", "tay", "bac", "nu", "anh", "nguon", "tac",
    "link", "dan", "bao", "set", "ty", "ti", "chien", "that", "thang",
    "thua", "khu", "doan", "kinh", "ky", "cau", "sieu", "va", "cua", "the"
}

HARD_NON_NAME_TAIL = {
    "va", "cua", "la", "co", "trong", "cho", "voi", "duoc", "cac", "nhung",
    "da", "dang", "se", "tai", "khi", "tu", "den", "ve", "sau", "truoc",
    "vi", "nen", "boi", "de", "khong", "bi", "nay", "do", "thi", "ma",
    "hay", "hoac", "tiep", "tuc", "rat", "van", "con", "qua", "toi", "sang",
    "nho", "du", "tuy", "nhien", "sao", "neu", "o", "cung", "chi", "lam",
    "hon", "nhat", "nhieu", "it", "ca", "deu", "roi", "press", "images",
    "gianh", "thu", "phu", "set", "ta"
}

ALLOWED_SPORTS_CODES = re.compile(
    r"^(?:u\d{2}|f1|cr7|s\d+|sb\d+|sm\d+|b\d+(?:b\d+)?|\d+x\d+m|\d+m|20\d{2}|"
    r"\d{1,2}[-–]\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|hcv|hcb|hcđ|hlv|avc|btc|fpf)$",
    re.IGNORECASE,
)

TOURNAMENT_PAT = re.compile(
    r"\b(?:ASEAN\s+Para\s+Games|Para\s+Games|SEA\s+Games|AVC\s+Nations\s+Cup|AVC\s+Cup|"
    r"Nations\s+League|Premier\s+League\s+Pool|Premier\s+League|Champions\s+League|"
    r"Europa\s+League|World\s+Cup|AFF\s+Cup|ASEAN\s+Cup|Asian\s+Cup|V-League|La\s+Liga|"
    r"Serie\s+A|Bundesliga|NBA|ATP|WTA|Olympic|ASIAD)(?:\s+20\d{2})?\b",
    re.IGNORECASE,
)

_keybert_model = None


def get_keybert_model():
    global _keybert_model
    if _keybert_model is None:
        from keybert import KeyBERT
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model


def _is_valid_vn_syllable(word: str) -> bool:
    """Kiểm tra 1 từ có tuân thủ cấu trúc âm tiết tiếng Việt chuẩn hay không."""
    s = _remove_accents(word).lower()
    if not s or len(s) > 8 or not s.isalpha():
        return False
    return bool(VN_SYLLABLE_RE.match(s))


def _decode_url_slug(url: str) -> str:
    path = re.sub(r"^https?://[^/]+/", "", url, flags=re.IGNORECASE)
    path = re.sub(r"\.(?:htm|html|chn|ldo|gpo).*$", "", path, flags=re.IGNORECASE)
    parts = [p for p in path.split("/") if p]
    if not parts:
        return ""
    slug = parts[-1]
    if slug.lower().startswith("print-"):
        return ""
    slug = re.sub(r"-\d{6,}$", "", slug)
    words = [w for w in slug.split("-") if w and not (w.isdigit() and len(w) >= 5)]
    return " ".join(words)


def _fetch_url_metadata(url: str) -> dict:
    info = {"url": url, "fetched_title": "", "fetched_desc": "", "valid": False}
    if not url.startswith("http"):
        url = "https://" + url
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            if resp.status == 200:
                raw_html = resp.read(120000).decode("utf-8", errors="ignore")
                title_m = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.IGNORECASE | re.DOTALL)
                desc_m = re.search(
                    r'<meta[^>]+(?:name="description"|property="og:description")[^>]+content="([^"]+)"',
                    raw_html,
                    re.IGNORECASE,
                )
                if title_m:
                    title_clean = _nfc(html.unescape(" ".join(title_m.group(1).split())))
                    title_clean = re.sub(
                        r"\s*[|\-–]\s*(?:Báo\s+)?(?:Dân trí|VnExpress|Tuổi Trẻ|Thanh Niên|VietNamNet|24h).*$",
                        "",
                        title_clean,
                        flags=re.IGNORECASE,
                    ).strip()
                    info["fetched_title"] = title_clean
                    info["url"] = resp.geturl()
                    info["valid"] = True
                if desc_m:
                    info["fetched_desc"] = _nfc(html.unescape(" ".join(desc_m.group(1).split())))
    except Exception:
        pass
    return info


def _is_corrupted_token(word: str) -> bool:
    w = _nfc(word).strip()
    if not w:
        return True
    if ALLOWED_SPORTS_CODES.match(w) or w.upper() in KNOWN_SPORTS_ACRONYMS:
        return False
    if any(ch not in VALID_VN_ALPHABET for ch in w):
        return True
    if len(w) > 15:
        return True
    if MIXED_CASE_RE.search(w):
        if w[0].islower() or len(w) <= 5:
            return True
    if w.isupper() and len(w) >= 2:
        return True
    if re.search(rf"[{VN_UPPER}{VN_LOWER}]", w) and re.search(r"\d", w):
        return True
    if re.search(r"(.)\1\1", w.lower()):
        return True

    if VN_ACCENTED_RE.search(w):
        if not _is_valid_vn_syllable(w):
            return True
    return False


def _segment_junk_ratio(segment: str) -> float:
    tokens = segment.split()
    if not tokens:
        return 1.0
    junk = 0
    for tok in tokens:
        core = TRIM_PUNCT_RE.sub("", tok)
        if not core:
            junk += 1
            continue
        if ALLOWED_SPORTS_CODES.match(core) or core.upper() in KNOWN_SPORTS_ACRONYMS or re.fullmatch(r"\d+(?:[.,:/-]\d+)*", core):
            continue
        if len(core) == 1 and core.lower() not in {"ở", "ý", "á", "à", "a", "b"}:
            junk += 1
            continue
        if core.lower() in {"ares", "atl", "dhe", "toma", "pit", "eos", "any"}:
            junk += 1
            continue
        if _is_corrupted_token(core):
            junk += 1
    return junk / len(tokens)


def _normalize_ocr_sports_text(text: str) -> str:
    """Sửa các lỗi nhận dạng OCR mang tính phổ quát trên báo thể thao."""
    text = _nfc(text)
    text = re.sub(
        r"\b(Para\s+Games|SEA\s+Games|AVC\s+(?:Nations\s+)?Cup|Premier\s+League(?:\s+Pool)?|World\s+Cup|AFF\s+Cup|Asian\s+Cup)\s+(?:\d\s+)?(20\d{2})\b",
        r"\1 \2",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"(?:^|(?<=\n))\s*[60oO]\s+(môn\s+)", r"Ở \1", text)
    text = re.sub(r"\b(bơi\s+ếch\s+)S[B8]S\b", r"\1SB5", text, flags=re.IGNORECASE)
    text = re.sub(r"\bS[B8]S\b", "SB5", text)
    text = re.sub(r"\bkinh\s+ngư\b", "kình ngư", text, flags=re.IGNORECASE)
    text = re.sub(r"\bgianh\s+(?=đến|\d|HCV|HCB|HCĐ|chiến|ngôi|hạng|chức)", "giành ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bđông\s+đội\b", "đồng đội", text, flags=re.IGNORECASE)
    return text


def _clean_ocr_noise_chars(text: str) -> str:
    text = _nfc(text)
    text = re.sub(r"\(\s*(?:Ảnh|Anh)\b[^)]{0,45}\)", " ", text, flags=re.IGNORECASE)
    text = re.sub(
        rf"\bTác\s+giả\s*:?\s*(?:[{VN_UPPER}][{VN_WORD_CHARS}.]*(?:\s+|$)){{1,4}}",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\b\d{1,2}/\d{1,2}/\d{2},?\s*\d{1,2}:\d{2}\s*(?:AM|PM)?\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\b[A-Z0-9*:\-]{2,12}\s*LIVE\s+(?:IN|TÝ|TY)?\s*PEACE\b[^\n]*", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[;:\-_~^*+=<>|\\\/]{1,3}(?=\s|$)", "", text)
    text = re.sub(rf"(?<=\s)[^{VN_WORD_CHARS}\s,.!?()\"'–/-]+(?=\s|$)", " ", text)
    return " ".join(text.split()).strip(" ,;:-_")


def parse_article_structure(raw_text: str, fetch_url: bool = True) -> dict:
    """Phân tách cấu trúc văn bản OCR: tách siêu dữ liệu/nhiễu và giữ trọn vẹn nội dung bài báo chính."""
    raw_text = _normalize_ocr_sports_text(raw_text)
    lines = [" ".join(l.split()) for l in raw_text.splitlines() if l.strip()]

    merged_lines = []
    i = 0
    while i < len(lines):
        curr = lines[i]
        if re.search(
            r"(?:https?://|www\.|dantri\.com\.vn|vnexpress\.net|tuoitre\.vn|thanhnien\.vn|link nội dung)",
            curr,
            re.IGNORECASE,
        ):
            while i + 1 < len(lines) and (
                curr.endswith("-")
                or curr.endswith("/")
                or re.search(r"(?:\.htm|\.html|^[a-z0-9\-]{10,})", lines[i + 1], re.IGNORECASE)
            ):
                nxt = lines[i + 1].strip()
                if " " not in nxt or nxt.endswith(".htm") or nxt.endswith(".html"):
                    curr = curr.rstrip() + nxt
                    i += 1
                else:
                    break
        merged_lines.append(curr)
        i += 1

    detected_urls = []
    noise_lines = []
    title_candidates = []
    body_lines = []
    publish_date = ""

    url_pattern = re.compile(
        r"(?:https?[:/]+|www\.)?(?:[a-z0-9\-]+\.)+(?:com\.vn|vn|com|net|org)/[^\s]+",
        re.IGNORECASE,
    )

    for idx, line in enumerate(merged_lines):
        u_match = url_pattern.search(line)
        if u_match or re.match(r"^link\s+nội\s+dung", line, re.IGNORECASE):
            noise_lines.append(line)
            if u_match:
                raw_url = u_match.group(0).strip(".,;)")
                raw_url = re.sub(r"^https?[:/]+", "https://", raw_url, flags=re.IGNORECASE)
                raw_url = re.sub(r"\.htrn$", ".htm", raw_url, flags=re.IGNORECASE)
                if not raw_url.startswith("http"):
                    raw_url = "https://" + raw_url
                detected_urls.append(raw_url)
            continue

        header_match = re.search(
            r"(.{15,})\s*[|]\s*(?:Dân\s*trí|VnExpress|Tuổi\s*Trẻ|Thanh\s*Niên|24h)",
            line,
            re.IGNORECASE,
        )
        if header_match:
            noise_lines.append(line)
            extracted_h = re.sub(
                r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{1,2}:\d{2}\s*(?:AM|PM)?\s*",
                "",
                header_match.group(1),
                flags=re.IGNORECASE,
            ).strip()
            extracted_h = _clean_ocr_noise_chars(extracted_h)
            if len(extracted_h) >= 15 and extracted_h[0].isupper() and _segment_junk_ratio(extracted_h) < 0.28:
                title_candidates.append(extracted_h)
            continue

        pub_m = re.search(r"^(?:thứ\s+\w+|chủ\s+nhật)\s+(\d{1,2}/\d{1,2}/20\d{2})", line, re.IGNORECASE)
        if pub_m:
            publish_date = pub_m.group(1)
            noise_lines.append(line)
            continue

        if (
            re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{0,2}:?\d{0,2}\s*(?:AM|PM)?", line, re.IGNORECASE)
            or re.fullmatch(r"(?:dân\s*trí|dantri|vnexpress|tuổi\s*trẻ|thanh\s*niên)", line, re.IGNORECASE)
            or re.match(r"^(?:tác\s*giả|thứ\s+\w+|chủ\s+nhật)\b", line, re.IGNORECASE)
            or re.fullmatch(r"\d+/\d+", line)
        ):
            noise_lines.append(line)
            continue

        if len(line.split()) >= 4 and _segment_junk_ratio(line) >= 0.45:
            noise_lines.append(line)
            continue

        cleaned_line = re.sub(r"^\(\s*(?:Dân|Dan)\s*(?:trí|tri)\s*\)\s*[-–]?\s*", "", line, flags=re.IGNORECASE)
        cleaned_line = re.sub(r"\b\d{1,2}:\d{2}\s*(?:AM|PM)?\b", " ", cleaned_line, flags=re.IGNORECASE)
        cleaned_line = _clean_ocr_noise_chars(cleaned_line)

        if not cleaned_line:
            continue

        if (
            idx <= 2
            and 22 <= len(cleaned_line) <= 115
            and cleaned_line[0].isupper()
            and not cleaned_line.endswith((".", ",", ";", ":"))
            and cleaned_line.count(",") <= 1
            and _segment_junk_ratio(cleaned_line) < 0.22
        ):
            title_candidates.append(cleaned_line)

        body_lines.append(cleaned_line)

    url_info = {"url": "", "fetched_title": "", "fetched_desc": "", "valid": False}
    url_slug_text = ""
    if detected_urls:
        best_url = max(detected_urls, key=len)
        url_slug_text = _decode_url_slug(best_url)
        if fetch_url:
            url_info = _fetch_url_metadata(best_url)

    detected_title = ""
    if url_info.get("fetched_title"):
        detected_title = _clean_ocr_noise_chars(url_info["fetched_title"])
    elif title_candidates:
        detected_title = max(title_candidates, key=len)

    clean_body_lines = []
    for ln in body_lines:
        ln = re.sub(r"\b\d{5,}\b", " ", ln)
        ln = re.sub(
            rf"\b(?!(?:100m|200m|50m|4x50m|s4|s6|sb3|sb5|sm6|b1|b2b3|u23|u19|f1|cr7)\b)(?:[{VN_UPPER}{VN_LOWER}]+\d+[{VN_WORD_CHARS}]*|\d+[{VN_UPPER}{VN_LOWER}]+)\b",
            " ",
            ln,
            flags=re.IGNORECASE,
        )
        ln = _clean_ocr_noise_chars(ln)
        if ln:
            clean_body_lines.append(ln)

    merged_clean = []
    for ln in clean_body_lines:
        if merged_clean and re.fullmatch(r"(?:\d\s+)?20\d{2}\.?", ln):
            yr = re.search(r"20\d{2}\.?", ln).group(0)
            merged_clean[-1] = f"{merged_clean[-1]} {yr}"
        else:
            merged_clean.append(ln)

    clean_body_str = _normalize_ocr_sports_text("\n".join(merged_clean))

    return {
        "detected_title": detected_title,
        "detected_urls": detected_urls,
        "url_info": url_info,
        "url_slug_text": url_slug_text,
        "noise_lines": noise_lines,
        "publish_date": publish_date,
        "clean_body": clean_body_str,
    }


def _restore_sports_phrase_accents(phrase: str) -> str:
    """Khôi phục dấu tiếng Việt cho các cụm thuật ngữ thể thao nếu OCR làm mất dấu."""
    p = _nfc(phrase).strip()
    if not p:
        return p
    # Nếu cụm đã có dấu đầy đủ ở phần lớn các từ thì chỉ kiểm tra bổ sung nhẹ
    p_norm = _remove_accents(p).lower()
    for pat, replacement in SPORTS_PHRASE_ACCENT_FIXES:
        if re.fullmatch(pat, p_norm, flags=re.IGNORECASE):
            return re.sub(pat, replacement, p_norm, flags=re.IGNORECASE)
    # Trường hợp một phần cụm bị mất dấu (vd: "boi loi Việt Nam")
    if not VN_ACCENTED_RE.search(p):
        fixed = p
        for pat, replacement in SPORTS_PHRASE_ACCENT_FIXES:
            fixed = re.sub(pat, replacement, fixed, flags=re.IGNORECASE)
        return fixed
    return p


def _restore_vn_person_accents(name: str, reference_text: str) -> str:
    """
    Khôi phục dấu tiếng Việt cho ĐẦY ĐỦ Họ + Tên đệm + Tên chính của cầu thủ/VĐV/HLV:
    1) Kiểm tra cặp tên gọi tắt chuẩn (vd: Danh Hoa -> Danh Hòa, Bich Thuy -> Bích Thủy)
    2) Đối chiếu chính các lần xuất hiện có dấu đầy đủ trong bài báo / tiêu đề
    3) Khôi phục từ bảng họ, tên đệm và tên chính chuẩn tiếng Việt.
    """
    words = name.split()
    if not words:
        return name

    prefix = []
    core_words = words
    if words[0].upper() == "HLV":
        prefix = ["HLV"]
        core_words = words[1:]
    if not core_words:
        return name

    # Nếu không phải toàn âm tiết tiếng Việt (tên cầu thủ/HLV nước ngoài) thì giữ nguyên
    if not all(_is_valid_vn_syllable(w) for w in core_words):
        return name

    # Kiểm tra nhanh cặp tên ngắn 2 từ nếu bị rớt dấu
    core_norm = _remove_accents(" ".join(core_words)).lower()
    if core_norm in VN_SHORT_NAME_PAIR_FIX and not all(VN_ACCENTED_RE.search(w) for w in core_words):
        return " ".join(prefix + [VN_SHORT_NAME_PAIR_FIX[core_norm]])

    first_norm = _remove_accents(core_words[0]).lower()
    is_vn_full = len(core_words) >= 2 and first_norm in VN_SURNAMES_NORM

    # Thu thập từ điển từ viết hoa có dấu trong chính văn bản gốc để ưu tiên bản gốc trong bài
    accented_vocab = {}
    for m in re.finditer(rf"\b{CAP_WORD_PAT}\b", reference_text):
        tok = m.group(0)
        n_tok = _remove_accents(tok).lower()
        cur = accented_vocab.get(n_tok)
        if cur is None or len(VN_ACCENTED_RE.findall(tok)) > len(VN_ACCENTED_RE.findall(cur)):
            accented_vocab[n_tok] = tok

    fixed = []
    n_core = len(core_words)
    for idx, w in enumerate(core_words):
        if VN_ACCENTED_RE.search(w):
            fixed.append(w)
            continue

        w_norm = _remove_accents(w).lower()
        best_from_doc = accented_vocab.get(w_norm)
        if best_from_doc and VN_ACCENTED_RE.search(best_from_doc):
            fixed.append(best_from_doc)
        elif idx == 0 and is_vn_full and w_norm in VN_SURNAME_ACCENT_FIX:
            fixed.append(VN_SURNAME_ACCENT_FIX[w_norm])
        elif 0 < idx < n_core - 1 and w_norm in VN_MIDDLE_ACCENT_FIX:
            fixed.append(VN_MIDDLE_ACCENT_FIX[w_norm])
        elif idx == 0 and n_core == 2 and w_norm in VN_MIDDLE_ACCENT_FIX:
            # Tên gọi tắt 2 từ bắt đầu bằng tên đệm (vd: Quoc Hoang, Tuan Kiet, Bich Nhu)
            fixed.append(VN_MIDDLE_ACCENT_FIX[w_norm])
        elif idx == n_core - 1:
            # Khôi phục dấu cho tên chính ở vị trí cuối cùng
            prev_norms = [_remove_accents(x).lower() for x in core_words[:-1]]
            if w_norm == "hoa":
                # Tên nữ có "Thị/Thu/Ngọc" giữ "Hoa"; tên nam/VĐV như Danh Hòa khôi phục thành "Hòa"
                if any(p in {"thi", "thu", "thuy", "ngoc", "kim", "my"} for p in prev_norms):
                    fixed.append("Hoa")
                else:
                    fixed.append("Hòa")
            elif w_norm == "thuy":
                if "bich" in prev_norms:
                    fixed.append("Thủy")
                elif "thanh" in prev_norms:
                    fixed.append("Thúy")
                else:
                    fixed.append(w)
            elif w_norm in VN_GIVEN_NAME_ACCENT_FIX:
                fixed.append(VN_GIVEN_NAME_ACCENT_FIX[w_norm])
            else:
                fixed.append(w)
        else:
            fixed.append(w)

    return " ".join(prefix + fixed)


def _is_valid_person_word(word: str) -> bool:
    w = _nfc(word).strip()
    if len(w) < 2 or len(w) > 14:
        return False
    if not TITLE_CASE_NAME_WORD_RE.match(w):
        return False
    if _is_corrupted_token(w):
        return False
    no_acc = _remove_accents(w).lower()
    if no_acc in ENGLISH_NON_NAME_WORDS:
        return False
    if not re.search(r"[aeiouy]", no_acc):
        return False
    return True


def _is_coherent_person_name(check_words: list[str], has_role_cue: bool = False) -> bool:
    """
    Kiểm tra tính nhất quán ngôn ngữ của tên người (chặn triệt để tên giả từ OCR như 'Any Phụ', 'Rah ÔN'):
    - Hoặc là tên thuần Việt (100% các từ đúng luật âm tiết tiếng Việt)
    - Hoặc là tên thuần nước ngoài (0 từ có dấu tiếng Việt, không chứa từ tiếng Anh thông thường).
    """
    if not check_words or not all(_is_valid_person_word(w) for w in check_words):
        return False

    has_vn_accent = any(VN_ACCENTED_RE.search(w) for w in check_words)
    all_vn_syllables = all(_is_valid_vn_syllable(w) for w in check_words)

    # Cấm tuyệt đối việc trộn từ không phải âm tiết Việt (vd: 'Any', 'Rah') với từ có dấu tiếng Việt (vd: 'Phụ', 'ÔN')
    if has_vn_accent and not all_vn_syllables:
        return False

    if all_vn_syllables:
        return True

    # Tên cầu thủ/HLV nước ngoài (vd: Cristiano Ronaldo, Francisco Sanchez Ruiz, Albert Januarta, Jorge Jesus, Park Hang Seo)
    if has_vn_accent:
        return False
    allowed_particles = {"de", "da", "di", "el", "al", "le", "la", "van", "von"}
    for w in check_words:
        if len(w) < 3 and w.lower() not in allowed_particles:
            return False
    if not has_role_cue and max(len(w) for w in check_words) < 4:
        return False
    return True


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", _nfc(text))
    return [p.strip() for p in parts if len(p.strip()) >= 6]


def _extract_coaches_and_athletes(text: str, title_text: str = "") -> tuple[list[str], list[str]]:
    """
    Trích xuất và XẾP HẠNG tách biệt 2 nhóm trọng tâm:
    1) Huấn luyện viên (HLV / Huấn luyện viên / ngữ cảnh 'đội bóng của...')
    2) Cầu thủ / Vận động viên chính & Đối thủ trực tiếp.
    """
    text = _nfc(text)
    sentences = _split_sentences(text)
    if not sentences:
        return [], []

    # Bắt HLV bằng cả chức danh rõ ràng lẫn ngữ cảnh (phòng khi OCR đọc mờ chữ 'HLV')
    coach_explicit_pat = re.compile(
        r"\b(?:HLV|[Hh]u[aấ]n\s+luy[eệ]n\s+vi[eê]n|[Cc]hi[eế]n\s+l[uư][oợ]c\s+gia|"
        r"[Tt]huy[eề]n\s+tr[uư][oở]ng|[Nn]h[aà]\s+c[aầ]m\s+qu[aâ]n)"
        r"(?:\s+(?:tr[uư][oở]ng|ng[uư][oờ]i\s+" + CAP_WORD_PAT + r"))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b"
    )
    coach_context_pat = re.compile(
        r"(?:đ[oộ]i\s+b[oó]ng\s+c[uủ]a|h[oọ]c\s+tr[oò]\s+c[uủ]a|d[uư][oớ]i\s+(?:th[oờ]i|s[uự]\s+d[aẫ]n\s+d[aắ]t\s+c[uủ]a))"
        r"(?:\s+(?:HLV|ông|bà|[a-zA-Z]{2,5}))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b",
        flags=re.IGNORECASE,
    )

    athlete_role_pat = re.compile(
        r"\b(?:(?:[Nn][uữ]|[Nn]am)?\s*[Kk][iì]nh\s+ng[uưw]|"
        r"(?:[Nn][uữ]|[Nn]am)?\s*[Vv][aậ]n\s+[dđ][oộ]ng\s+vi[eê]n|"
        r"VĐV|[Tt]ay\s+c[oơ]|[Cc][oơ]\s+th[uủ]|[Kk][yỳ]\s+th[uủ]|[Cc][aầ]u\s+th[uủ]|[Ss]i[eê]u\s+sao)"
        r"(?:\s+(?:s[oố]\s+m[oộ]t\s+Vi[eệ]t\s+Nam|Vi[eệ]t\s+Nam|tr[eẻ]\s+\d+\s+tu[oổ]i(?:\s+ng[uư][oờ]i\s+" + CAP_WORD_PAT + r")?\s+l[aà]))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b"
    )

    opponent_pat = re.compile(
        r"(?:đ[oố]i\s+th[uủ][^.,;]{0,40}\bl[aà]|đ[aá]nh\s+b[aạ]i|th[aắ]ng[^.,;]{0,20}\btr[uư][oớ]c|"
        r"th[aấ]t\s+b[aạ]i[^.,;]{0,20}\btr[uư][oớ]c|thua[^.,;]{0,20}\btr[uư][oớ]c|g[aặ]p[^.,;]{0,25}|"
        r"\bd[uù]\b|đ[oồ]ng\s+đ[oộ]i\s+l[aà]|c[uù]ng\s+v[oớ]i|nh[oờ]\s+s[uự]\s+xu[aấ]t\s+s[aắ]c\s+c[uủ]a)\s+"
        r"(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b",
        flags=re.IGNORECASE,
    )

    coach_stats = {}
    athlete_stats = {}

    def _register(target_dict: dict, cand: str, sent: str, sent_junk: float, bonus: float = 0.0, is_coach: bool = False, has_role_cue: bool = False):
        c = cand.strip(" ,.;:()-")
        words = c.split()
        if not words or len(c) < 5:
            return

        check_words = words[1:] if words[0].upper() == "HLV" else words
        if not _is_coherent_person_name(check_words, has_role_cue=has_role_cue):
            return

        first_norm = _remove_accents(check_words[0]).lower()
        last_norm = _remove_accents(check_words[-1]).lower()

        if first_norm in STRICT_NON_NAME_START and first_norm not in VN_SURNAMES_NORM:
            return
        if last_norm in HARD_NON_NAME_TAIL:
            return
        if TOURNAMENT_PAT.search(c):
            return

        core_norm = _remove_accents(" ".join(check_words)).lower()
        if core_norm in NON_ATHLETE_PROPER_NORMS:
            return
        if any(f" {p} " in f" {core_norm} " for p in NON_ATHLETE_PROPER_NORMS if len(p.split()) >= 2):
            return

        # Nếu là tên Việt 2 từ không có họ & không có chức danh -> phải thuộc tên cặp/tên đệm có nghĩa hoặc có dấu rõ ràng
        if not has_role_cue and len(check_words) == 2 and all(_is_valid_vn_syllable(w) for w in check_words):
            if first_norm not in VN_SURNAMES_NORM and first_norm not in VN_MIDDLE_ACCENT_FIX and core_norm not in VN_SHORT_NAME_PAIR_FIX:
                # Yêu cầu ít nhất 1 từ có dấu chuẩn và câu văn phải rất sạch (tránh bắt nhầm cụm chữ hoa ngẫu nhiên)
                if sent_junk >= 0.15 or not any(VN_ACCENTED_RE.search(w) for w in check_words):
                    return

        display_name = f"HLV {' '.join(check_words)}" if is_coach else " ".join(check_words)
        vn_surname_bonus = 9.0 if (len(check_words) >= 2 and first_norm in VN_SURNAMES_NORM) else 0.0
        len_bonus = 4.0 if len(check_words) >= 3 else (2.0 if len(check_words) == 2 else 0.0)

        is_clean_sent = (sent_junk < 0.25 and len(sent) >= 20)
        sent_score = 9.0 if is_clean_sent else (-5.0 if sent_junk >= 0.42 else 2.0)

        rec = target_dict.get(core_norm)
        if rec is None:
            target_dict[core_norm] = {
                "display": display_name,
                "mentions": 1,
                "score": 10.0 + sent_score + bonus + vn_surname_bonus + len_bonus,
                "clean_hits": 1 if is_clean_sent else 0,
            }
        else:
            rec["mentions"] += 1
            rec["score"] += 11.0 + bonus + (4.0 if is_clean_sent else 0.0)
            if is_clean_sent:
                rec["clean_hits"] += 1
            if len(VN_ACCENTED_RE.findall(display_name)) > len(VN_ACCENTED_RE.findall(rec["display"])):
                rec["display"] = display_name

    for sent in sentences:
        sent_junk = _segment_junk_ratio(sent)
        if sent_junk >= 0.48:
            continue

        # 1. Huấn luyện viên (ưu tiên chức danh tường minh & ngữ cảnh dẫn dắt đội bóng)
        for m in coach_explicit_pat.finditer(sent):
            _register(coach_stats, m.group("name").strip(), sent, sent_junk, bonus=16.0, is_coach=True, has_role_cue=True)
        for m in coach_context_pat.finditer(sent):
            _register(coach_stats, m.group("name").strip(), sent, sent_junk, bonus=12.0, is_coach=True, has_role_cue=True)

        # 2. VĐV / Cầu thủ đi kèm chức danh
        for m in athlete_role_pat.finditer(sent):
            _register(athlete_stats, m.group("name").strip(), sent, sent_junk, bonus=12.0, is_coach=False, has_role_cue=True)

        # 3. Đối thủ / Đồng đội trong ngữ cảnh trận đấu
        for m in opponent_pat.finditer(sent):
            _register(athlete_stats, m.group("name").strip(), sent, sent_junk, bonus=10.0, is_coach=False, has_role_cue=True)

        # 4. Tên riêng 2-4 từ chuẩn (bắt trọn kể cả khi không đi kèm chức danh)
        for m in re.finditer(rf"\b{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{1,3}}\b", sent):
            _register(athlete_stats, m.group(0).strip(), sent, sent_junk, bonus=0.0, is_coach=False, has_role_cue=False)

        # 5. Tên riêng quốc tế 1 từ nổi tiếng giữa câu (vd: Ronaldo, Messi)
        for m in re.finditer(rf"(?<=[{VN_LOWER},\(]\s)({CAP_WORD_PAT})\b", sent):
            w = m.group(1).strip()
            w_norm = _remove_accents(w).lower()
            if len(w) >= 6 and w_norm not in STRICT_NON_NAME_START and w_norm not in NON_ATHLETE_PROPER_NORMS:
                _register(athlete_stats, w, sent, sent_junk, bonus=-2.0, is_coach=False, has_role_cue=False)

    # Gộp tên ngắn vào tên đầy đủ trong từng nhóm
    def _finalize_group(g_stats: dict) -> tuple[list[str], set[str]]:
        norms_by_len = sorted(g_stats.keys(), key=lambda x: len(x.split()), reverse=True)
        merged_away = set()
        for short_n in list(g_stats.keys()):
            if short_n in merged_away:
                continue
            s_words = short_n.split()
            for long_n in norms_by_len:
                if long_n == short_n or long_n in merged_away:
                    continue
                l_words = long_n.split()
                if len(l_words) > len(s_words) and (
                    l_words[-len(s_words):] == s_words
                    or (len(s_words) >= 2 and all(w in l_words for w in s_words))
                ):
                    g_stats[long_n]["mentions"] += g_stats[short_n]["mentions"]
                    g_stats[long_n]["score"] += g_stats[short_n]["mentions"] * 10.0
                    g_stats[long_n]["clean_hits"] += g_stats[short_n]["clean_hits"]
                    merged_away.add(short_n)
                    break

        title_norm = _remove_accents(title_text).lower() if title_text else ""
        active = []
        for norm, rec in g_stats.items():
            if norm in merged_away:
                continue
            if title_norm and norm in title_norm:
                rec["score"] += 16.0
            rec["display"] = _restore_vn_person_accents(rec["display"], text)
            active.append((norm, rec))

        has_clean = any(rec["clean_hits"] >= 1 for _, rec in active)
        if has_clean:
            active = [(n, r) for n, r in active if r["clean_hits"] >= 1 or r["mentions"] >= 2]

        active.sort(key=lambda x: (x[1]["score"], x[1]["mentions"]), reverse=True)
        return [rec["display"] for _, rec in active], {n for n, _ in active}

    coaches, coach_norms = _finalize_group(coach_stats)

    # Loại tên HLV khỏi danh sách cầu thủ/VĐV để không bị trùng lặp 2 lần
    for cn in list(athlete_stats.keys()):
        if cn in coach_norms or any(cn in c_norm or c_norm in cn for c_norm in coach_norms):
            athlete_stats.pop(cn, None)

    athletes, _ = _finalize_group(athlete_stats)
    return coaches, athletes


def _extract_tournaments(text: str) -> list[str]:
    """Nhóm giải đấu thể thao."""
    text = _nfc(text)
    found = []
    seen = set()
    for m in TOURNAMENT_PAT.finditer(text):
        phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
        norm = _remove_accents(phrase).lower()
        if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
            seen.add(norm)
            found.append(phrase)
    found.sort(key=len, reverse=True)
    return found


def _extract_sports_and_teams(text: str) -> list[str]:
    """Nhóm môn thể thao, nội dung thi đấu và đội tuyển."""
    text = _nfc(text)
    patterns = [
        (rf"\b(?:Li[eê]n\s+đo[aà]n\s+)?(?:đ[oộ]i\s+tuy[eể]n\s+|tuy[eể]n\s+)?(?:b[oó]ng\s+chuy[eề]n(?:\s+(?:n[uữ]|nam))?|b[oó]ng\s+đ[aá](?:\s+(?:n[uữ]|nam))?|b[oơ]i\s+l[oộ]i|c[oờ]\s+vua|c[oờ]\s+ch[oớ]p|billiards|đi[eề]n\s+kinh|c[aầ]u\s+l[oô]ng|qu[aầ]n\s+v[oợ]t|b[oó]ng\s+r[oổ]|b[oó]ng\s+b[aà]n|v[oõ]\s+thu[aậ]t|c[uử]\s+t[aạ]|b[aắ]n\s+s[uú]ng|xe\s+đ[aạ]p|pickleball)(?:\s+{CAP_WORD_PAT}){{0,3}}\b", re.IGNORECASE),
        (rf"\bđ[oộ]i\s+tuy[eể]n(?:\s+{CAP_WORD_PAT}){{1,3}}\b", 0),
        (r"\b(?:tay\s+c[oơ]|c[oơ]\s+th[uủ]|k[iì]nh\s+ng[uư]|k[yỳ]\s+th[uủ])\s+(?:s[oố]\s+m[oộ]t\s+)?Vi[eệ]t\s+Nam\b", re.IGNORECASE),
        (r"\b(?:ti[eế]p\s+s[uứ]c\s+\d+x\d+m|\d+m\s+(?:t[uự]\s+do|b[oơ]i\s+[eế]ch|b[oơ]i\s+b[uư][oớ]m|h[oỗ]n\s+h[oợ]p)(?:\s+(?:nam|n[uữ]))?(?:\s+[A-Z]{1,2}\d)?)\b", re.IGNORECASE),
    ]
    found = []
    seen = set()
    for pat, flags in patterns:
        for m in re.finditer(pat, text, flags):
            phrase = _restore_sports_phrase_accents(" ".join(m.group(0).split()).strip(" ,.;:()"))
            norm = _remove_accents(phrase).lower()
            if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
                seen.add(norm)
                found.append(phrase)

    for place in ["Kazakhstan", "Hàn Quốc", "Bồ Đào Nha", "Tây Ban Nha", "Indonesia", "Thái Lan", "Campuchia", "Trung Quốc", "Nhật Bản"]:
        p_norm = _remove_accents(place).lower()
        if re.search(rf"\b{re.escape(place)}\b", text, flags=re.IGNORECASE) or re.search(rf"\b{re.escape(p_norm)}\b", _remove_accents(text).lower()):
            if p_norm not in seen and not any(p_norm in s for s in seen):
                seen.add(p_norm)
                found.append(place)
    return found


def _extract_win_loss_results(text: str) -> list[str]:
    """Nhóm kết quả thắng thua, ngôi vô địch, huy chương, án phạt, thứ hạng."""
    text = _nfc(text)
    patterns = [
        r"\b(?:l[eê]n\s+ng[oô]i\s+v[oô]\s+đ[iị]ch|C[uú]p\s+v[oô]\s+đ[iị]ch|đ[aă]ng\s+quang|v[oô]\s+đ[iị]ch|[AÁ]\s+qu[aâ]n|gi[aà]nh\s+h[aạ]ng\s+ba\s+ch[aâ]u\s+[AÁ]|h[aạ]ng\s+ba\s+ch[aâ]u\s+[AÁ]|tranh\s+h[aạ]ng\s+ba|v[iị]\s+tr[ií]\s+th[uứ]\s+\d+|chung\s+k[eế]t|b[aá]n\s+k[eế]t)\b",
        rf"\b(?:chi[eế]n\s+th[aắ]ng\s+\d{{1,2}}[-–]\d{{1,2}}|th[aắ]ng\s+(?:k[iị]ch\s+t[ií]nh\s+)?\d{{1,2}}[-–]\d{{1,2}}|th[aấ]t\s+b[aạ]i\s+\d{{1,2}}[-–]\d{{1,2}}|thua\s+\d{{1,2}}[-–]\d{{1,2}}|ph[uụ]c\s+th[uù]\s+{CAP_WORD_PAT})\b",
        r"\b(?:c[aấ]m\s+thi\s+đ[aấ]u\s+\d+\s+ng[aà]y|c[uú]\s+đ[uú]p\s+HCV|\d+\s+HCV|huy\s+ch[uư][oơ]ng\s+(?:v[aà]ng|b[aạ]c|đ[oồ]ng)|ph[aạ]t\s+\d+\s+euro)\b",
    ]
    found = []
    seen = set()
    has_hcv = False
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            phrase = _restore_sports_phrase_accents(" ".join(m.group(0).split()).strip(" ,.;:()"))
            norm = _remove_accents(phrase).lower()
            if re.fullmatch(r"\d+\s+hcv", norm):
                if has_hcv:
                    continue
                has_hcv = True
            if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
                seen.add(norm)
                found.append(phrase)
    return found


def _extract_scores(text: str) -> list[str]:
    """Nhóm tỉ số trận đấu (ưu tiên tỉ số chung cuộc trước tỉ số tạm thời) và thành tích thời gian."""
    text = _nfc(text)
    scored = []
    seen = set()

    final_pat = re.finditer(
        r"\b(?:t[ỷỉ]\s+s[oố]\s+chung\s+cu[oộ]c|k[eế]t\s+th[uú]c\s+v[oớ]i\s+t[ỷỉ]\s+s[oố]|chi[eế]n\s+th[aắ]ng|th[aắ]ng(?:\s+k[iị]ch\s+t[ií]nh)?|th[aấ]t\s+b[aạ]i|thua|v[oớ]i\s+t[ỷỉ]\s+s[oố])\s+(\d{1,2}\s*[-–]\s*\d{1,2})\b",
        text,
        flags=re.IGNORECASE,
    )
    for m in final_pat:
        sc = re.sub(r"\s+", "", m.group(1)).replace("–", "-")
        if sc not in seen:
            seen.add(sc)
            scored.append((3, f"tỉ số {sc}"))

    mid_pat = re.finditer(
        r"\b(?:t[ỷỉ]\s+s[oố]|d[aẫ]n|c[aâ]n\s+b[aằ]ng\s+t[ỷỉ]\s+s[oố]|r[uú]t\s+ng[aắ]n\s+t[ỷỉ]\s+s[oố]\s+c[oò]n)\s+(\d{1,2}\s*[-–]\s*\d{1,2})\b",
        text,
        flags=re.IGNORECASE,
    )
    for m in mid_pat:
        sc = re.sub(r"\s+", "", m.group(1)).replace("–", "-")
        if sc not in seen:
            seen.add(sc)
            scored.append((1, f"tỉ số {sc}"))

    for m in re.finditer(r"\b\d{1,2}\s+ph[uú]t\s+\d{1,2}\s+gi[aâ]y(?:\s+\d{1,2})?\b", text, flags=re.IGNORECASE):
        val = " ".join(m.group(0).split())
        if val not in seen:
            seen.add(val)
            scored.append((2, val))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [label for _, label in scored]


def _extract_times(text: str, publish_date: str = "") -> list[str]:
    """Nhóm thời gian diễn ra sự kiện / trận đấu."""
    text = _nfc(text)
    found = []
    seen = set()

    patterns = [
        r"\bng[aà]y\s+\d{1,2}/\d{1,2}(?:/20\d{2})?(?:\s+đ[eế]n\s+\d{1,2}/\d{1,2})?\b",
        r"\bth[aá]ng\s+\d{1,2}(?:/20\d{2}|/\d{4})?\b",
        r"\bn[aă]m\s+20\d{2}\b",
        r"\b\d{1,2}/\d{1,2}/20\d{2}\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            val = _restore_sports_phrase_accents(" ".join(m.group(0).split()).strip(" ,.;:()"))
            norm = _remove_accents(val).lower()
            if val and norm not in seen:
                seen.add(norm)
                found.append(val)

    if not found and publish_date:
        found.append(publish_date)
    return found


def _extract_proper_nouns(text: str) -> list[str]:
    text = _nfc(text)
    multi = re.findall(rf"\b{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{1,3}}(?:\s+20\d{{2}})?\b", text)
    single = re.findall(rf"(?<=[{VN_LOWER},\(]\s)(?:{CAP_WORD_PAT}|CR7|U23|U19)\b", text)

    res = []
    seen = set()
    for m in multi + single:
        m_clean = m.strip(" ,.;:()-")
        words = m_clean.split()
        norm = _remove_accents(m_clean).lower()
        if not words or norm in NON_ATHLETE_PROPER_NORMS or len(m_clean) < 3 or m_clean.isdigit():
            continue
        if any(len(w) < 2 and not w.isdigit() for w in words):
            continue
        if any(_remove_accents(w).lower() in ENGLISH_NON_NAME_WORDS for w in words):
            continue
        if any(_is_corrupted_token(w) for w in words):
            continue
        first_n = _remove_accents(words[0]).lower()
        last_n = _remove_accents(words[-1]).lower()
        if first_n in STRICT_NON_NAME_START and first_n not in VN_SURNAMES_NORM:
            continue
        if last_n in HARD_NON_NAME_TAIL:
            continue
        if norm not in seen:
            seen.add(norm)
            res.append(m_clean)
    return res


def _restore_original_casing(phrase: str, reference_text: str) -> str:
    m = re.search(re.escape(phrase), reference_text, flags=re.IGNORECASE)
    return m.group(0) if m else phrase


def _is_sliced_entity(phrase: str, entities: list[str]) -> bool:
    p_norm = _remove_accents(phrase).lower()
    p_words = p_norm.split()
    if len(p_words) <= 1:
        for ent in entities:
            e_words = _remove_accents(ent).lower().split()
            if len(e_words) >= 2 and p_norm in e_words:
                return True
        return False

    for ent in entities:
        e_norm = _remove_accents(ent).lower()
        e_words = e_norm.split()
        if len(e_words) < 2 or p_norm == e_norm:
            continue
        overlap = set(p_words) & set(e_words)
        if 0 < len(overlap) < len(e_words):
            if p_words[0] in e_words[1:] or p_words[-1] in e_words[:-1]:
                return True
        if re.search(rf"(?<!\w){re.escape(e_norm)}(?!\w)", p_norm) and len(p_words) > len(e_words):
            return True
    return False


def _is_clean_meaningful_keyword(
    phrase: str,
    entities: list[str],
    require_domain_or_entity: bool = True,
    check_sliced: bool = True,
) -> bool:
    phrase = _nfc(phrase).strip(" ,.;:()\"'-")
    if not phrase or len(phrase) < 3 or phrase.isdigit():
        return False

    words = phrase.split()
    if len(words) > 6:
        return False
    if any(_is_corrupted_token(w) for w in words):
        return False
    if any(_remove_accents(w).lower() in ENGLISH_NON_NAME_WORDS for w in words):
        return False

    w0_norm = _remove_accents(words[0]).lower()
    wlast_norm = _remove_accents(words[-1]).lower()
    if check_sliced and (w0_norm in BOUNDARY_STOPWORDS_NORM or wlast_norm in BOUNDARY_STOPWORDS_NORM):
        return False
    if all(_remove_accents(w).lower() in BOUNDARY_STOPWORDS_NORM for w in words):
        return False
    if check_sliced and _is_sliced_entity(phrase, entities):
        return False

    p_norm = _remove_accents(phrase).lower()
    if p_norm in {"cambodia", "cambodia press", "press", "getty", "btc", "kazakhs"}:
        return False

    if require_domain_or_entity:
        p_norm_words = set(p_norm.split())
        ent_norms = [_remove_accents(e).lower() for e in entities]
        has_entity = any(e == p_norm or e in p_norm for e in ent_norms)
        has_sports_anchor = bool(p_norm_words & SPORTS_DOMAIN_ANCHORS)
        if not (has_entity or has_sports_anchor):
            return False

    return True


def _deduplicate_keywords(
    candidates: list[str],
    top_n: int,
    reference_text: str,
    entities: list[str],
    protected_norms: set[str] = None,
) -> list[str]:
    """
    Khử trùng lặp thông minh 4 lớp:
    1) Trùng nguyên cụm hoặc bao hàm 2 chiều theo ranh giới từ
    2) Trùng từ cụt tiền tố do OCR cắt mất đuôi (vd: 'Kazakhs' vs 'Kazakhstan')
    3) Trùng cùng một tỉ số trận đấu (vd: 'thắng 25-12' vs 'tỉ số 25-12')
    4) Trùng độ giao từ cao (>= 75%).
    """
    final = []
    final_norms = []
    seen_scores = set()
    protected_norms = protected_norms or set()

    for kw in candidates:
        kw_clean = TRIM_PUNCT_RE.sub("", _nfc(kw)).strip()
        kw_clean = _restore_sports_phrase_accents(kw_clean)
        kw_norm_raw = _remove_accents(kw_clean).lower()
        is_protected = kw_norm_raw in protected_norms

        if not _is_clean_meaningful_keyword(
            kw_clean,
            entities,
            require_domain_or_entity=not is_protected,
            check_sliced=not is_protected,
        ):
            continue

        if not is_protected:
            kw_clean = _restore_original_casing(kw_clean, reference_text)
            kw_clean = _restore_sports_phrase_accents(kw_clean)

        norm = _remove_accents(kw_clean).lower()
        words = norm.split()

        # Lớp 3: Chặn trùng lặp cùng 1 tỉ số (vd: đã có 'thắng 25-12' thì bỏ 'tỉ số 25-12')
        score_m = re.search(r"\b(\d{1,2}-\d{1,2})\b", norm)
        if score_m and score_m.group(1) in seen_scores:
            continue

        is_dup = False
        for fn in final_norms:
            fn_words = fn.split()
            if norm == fn:
                is_dup = True
                break
            # Lớp 1: Bao hàm 2 chiều theo ranh giới từ
            if re.search(rf"(?<!\w){re.escape(norm)}(?!\w)", fn) or re.search(rf"(?<!\w){re.escape(fn)}(?!\w)", norm):
                is_dup = True
                break
            # Lớp 2: Chặn từ cụt tiền tố (vd: 'kazakhs' là tiền tố của 'kazakhstan')
            if len(words) == 1 and len(words[0]) >= 5:
                if any(fw.startswith(words[0]) or words[0].startswith(fw) for fw in fn_words if len(fw) >= 5):
                    is_dup = True
                    break
            # Lớp 4: Độ giao từ >= 75%
            if len(words) >= 2 and len(fn_words) >= 2:
                inter = len(set(words) & set(fn_words))
                if inter / min(len(words), len(fn_words)) >= 0.75:
                    is_dup = True
                    break
        if is_dup:
            continue

        if score_m:
            seen_scores.add(score_m.group(1))
        final.append(kw_clean)
        final_norms.append(norm)
        if len(final) >= top_n:
            break

    return final


def extract_keyword_groups(text: str, parsed: dict = None) -> dict:
    """Trả về từ khóa trích xuất trực tiếp từ văn bản bài báo, phân theo 7 nhóm trọng tâm."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined = "\n".join(filter(None, [info["detected_title"], info["clean_body"]]))
    coaches, athletes = _extract_coaches_and_athletes(combined, title_text=info["detected_title"])
    return {
        "athletes": athletes,
        "coaches": coaches,
        "tournaments": _extract_tournaments(combined),
        "sports": _extract_sports_and_teams(combined),
        "results": _extract_win_loss_results(combined),
        "scores": _extract_scores(combined),
        "times": _extract_times(combined, publish_date=info.get("publish_date", "")),
    }


def _assemble_priority_keywords(
    groups: dict,
    algo_ranked: list[str],
    reference_text: str,
    all_entities: list[str],
    top_n: int,
) -> list[str]:
    """
    Sắp xếp từ khóa theo đúng thứ tự ưu tiên báo thể thao:
    1) Cầu thủ/VĐV chính -> 2) Huấn luyện viên (nếu có) -> 3) Đối thủ/VĐV thứ hai ->
    4) Giải đấu -> 5) Môn thể thao/Đội tuyển -> 6) Thắng thua/Thành tích -> 7) Tỉ số -> 8) Thời gian
    """
    all_priority = (
        groups["athletes"]
        + groups["coaches"]
        + groups["tournaments"]
        + groups["sports"]
        + groups["results"]
        + groups["scores"]
        + groups["times"]
    )
    protected = {_remove_accents(x).lower() for x in all_priority}

    c_ath = _deduplicate_keywords(groups["athletes"], top_n, reference_text, all_entities, protected)
    c_coa = _deduplicate_keywords(groups["coaches"], top_n, reference_text, all_entities, protected)
    c_tou = _deduplicate_keywords(groups["tournaments"], top_n, reference_text, all_entities, protected)
    c_spo = _deduplicate_keywords(groups["sports"], top_n, reference_text, all_entities, protected)
    c_res = _deduplicate_keywords(groups["results"], top_n, reference_text, all_entities, protected)
    c_sco = _deduplicate_keywords(groups["scores"], top_n, reference_text, all_entities, protected)
    c_tim = _deduplicate_keywords(groups["times"], top_n, reference_text, all_entities, protected)

    ordered = []
    if c_ath:
        ordered.append(c_ath[0])
    if c_coa:
        ordered.append(c_coa[0])
    if len(c_ath) > 1:
        ordered.append(c_ath[1])
    if c_tou:
        ordered.append(c_tou[0])
    if c_spo:
        ordered.append(c_spo[0])
    if c_res:
        ordered.append(c_res[0])
    if c_sco:
        ordered.append(c_sco[0])
    if c_tim:
        ordered.append(c_tim[0])

    ordered.extend(
        c_ath[2:] + c_coa[1:] + c_tou[1:] + c_spo[1:] + c_res[1:] + c_sco[1:] + c_tim[1:] + algo_ranked
    )
    return _deduplicate_keywords(ordered, top_n, reference_text, all_entities, protected)


def extract_keywords_yake(text: str, top_n: int = 8, parsed: dict = None) -> list[str]:
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined_text = "\n".join(filter(None, [info["detected_title"], info["clean_body"]]))
    if not combined_text.strip():
        return []

    groups = extract_keyword_groups(text, parsed=info)
    all_entities = groups["athletes"] + groups["coaches"] + groups["tournaments"] + _extract_proper_nouns(combined_text)

    kw_extractor = yake.KeywordExtractor(lan="vi", n=4, dedupLim=0.65, top=35)
    yake_raw = [kw for kw, _ in kw_extractor.extract_keywords(combined_text)]

    return _assemble_priority_keywords(groups, yake_raw, combined_text, all_entities, top_n)


def extract_keywords_keybert(text: str, top_n: int = 8, parsed: dict = None) -> list[str]:
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    rich_text = "\n".join(filter(None, [
        info["detected_title"],
        info["detected_title"],
        info["clean_body"],
    ]))
    if not rich_text.strip():
        return []

    groups = extract_keyword_groups(text, parsed=info)
    all_entities = groups["athletes"] + groups["coaches"] + groups["tournaments"] + _extract_proper_nouns(rich_text)
    protected = {
        _remove_accents(x).lower()
        for x in (
            groups["athletes"]
            + groups["coaches"]
            + groups["tournaments"]
            + groups["sports"]
            + groups["results"]
            + groups["scores"]
            + groups["times"]
        )
    }

    candidate_pool = _deduplicate_keywords(
        groups["athletes"] + groups["coaches"] + groups["tournaments"] + groups["sports"] + groups["results"] + all_entities,
        top_n=25,
        reference_text=rich_text,
        entities=all_entities,
        protected_norms=protected,
    )

    model = get_keybert_model()
    kb_ranked = []
    if candidate_pool:
        try:
            kb_raw = model.extract_keywords(
                rich_text,
                candidates=candidate_pool,
                keyphrase_ngram_range=(1, 5),
                stop_words=None,
                use_mmr=True,
                diversity=0.55,
                top_n=min(top_n + 4, len(candidate_pool)),
            )
            kb_ranked = [kw for kw, _ in kb_raw]
        except Exception:
            kb_ranked = candidate_pool

    if len(kb_ranked) < 3:
        try:
            kb_fallback = model.extract_keywords(
                rich_text,
                keyphrase_ngram_range=(1, 4),
                stop_words=VIETNAMESE_STOPWORDS,
                use_mmr=True,
                diversity=0.55,
                top_n=15,
            )
            kb_ranked.extend([kw for kw, _ in kb_fallback])
        except Exception:
            pass

    return _assemble_priority_keywords(groups, kb_ranked, rich_text, all_entities, top_n)