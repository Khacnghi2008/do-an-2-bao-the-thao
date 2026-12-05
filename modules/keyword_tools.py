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

# Quy tắc âm tiết tiếng Việt chuẩn (chặn từ lỗi/ngoại lai như Any, Rah, ares, atl, dhe, toma)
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
    "matchroom", "cuetec", "wnt", "tv", "cambodia", "kazakhs", "dantrei"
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
    "any", "set", "pit", "ares", "toma", "nhận", "bước","cuốn", "hút", "luubai", "qdnd", "gdtd", "chia", "sẻ",
}

VIETNAMESE_STOPWORDS = list(BOUNDARY_STOPWORDS)


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text))


def _remove_accents(text: str) -> str:
    text = _nfc(text).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


BOUNDARY_STOPWORDS_NORM = {_remove_accents(w).lower() for w in BOUNDARY_STOPWORDS}

# Các động từ / hư từ lơ lửng cấm dính ở đầu hoặc cuối cụm từ khóa đã rút ra
DANGLING_LEAD_VERBS_NORM = {
    "gianh", "dat", "lap", "nhan", "da", "dang", "se", "bi", "phai",
    "duoc", "co", "la", "va", "cua", "cho", "voi", "tai", "o", "mang",
    "so", "huu", "buoc", "mat", "khien", "tao", "ghi", "bo"
}
DANGLING_TAIL_VERBS_NORM = {
    "gianh", "dat", "lap", "nhan", "da", "dang", "se", "bi", "phai",
    "duoc", "co", "la", "va", "cua", "cho", "voi", "tai", "o", "truoc",
    "sau", "khi", "ma", "thi", "len", "xuong", "vao", "ra", "qua", "toi",
    "so", "huu", "mang", "tiep", "tuc", "cung", "nhu", "nhung", "vi", "de"
}

SPORTS_DOMAIN_ANCHORS = {
    "bong", "chuyen", "boi", "loi", "vua", "chop", "pool",
    "cup", "league", "games", "para", "asean", "avc", "nations", "premier",
    "vo", "dich", "chung", "ket", "ban", "vong", "bang", "hcv",
    "hcb", "hcd", "huy", "chuong", "hlv", "tuyen", "kinh", "ngu",
    "billiards", "snooker", "carom", "cam", "hon", "hop", "tiep", "suc",
    "cau", "long", "quan", "vot", "dien", "kazakhstan", "ronaldo",
    "bo", "dao", "nha", "campuchia", "florida", "thang", "thua", "that",
    "bai", "ty", "ti", "so", "dang", "quang", "phuc", "thu", "a", "quan",
    "tay", "co", "nam", "ngay", "hang", "ba", "chau",
    "pencak", "silat", "karate", "taekwondo", "judo", "vovinam", "wushu",
    "boxing", "quyen", "anh", "dau", "kiem", "cung", "duc", "dung", "cu",
    "dai", "hoi", "toan", "quoc", "v-league", "j-league", "clb",
    "nguoc", "dong", "loai", "buoc", "tu", "ap", "dao", "chan", "thuong", "ran", "xuong",
}

# Các từ đơn chung chung KHÔNG được phép đứng một mình làm từ khóa (tránh ra 'chuyển', 'Bóng'...)
GENERIC_SINGLE_WORDS_NORM = {
    "chuyen", "bong", "vo", "dich", "dau", "nam", "nu", "ngay", "thang",
    "ban", "vong", "bang", "so", "ti", "ty", "tay", "co", "thu", "hang",
    "ba", "chau", "mon", "hoi", "dai", "toan", "quoc", "tu", "ket", "ap",
    "dao", "nguoc", "dong", "loai", "buoc", "chan", "thuong", "ran", "xuong",
    "giai", "doi", "tuyen", "clb", "tran", "san", "tin", "su", "kien",
    "anh", "duc", "dung", "cu", "cung", "quyen", "kiem", "phuc", "dang",
}
VN_SURNAMES_NORM = {
    "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo",
    "dang", "bui", "do", "ho", "ngo", "duong", "ly", "trinh", "dao", "dinh",
    "lam", "mai", "to", "truong", "doan", "cao", "chu", "ta", "bach", "luong",
    "quach", "thai", "kieu", "nghiem", "ha", "mac", "chau", "luu", "tang",
    "vuong", "phung", "danh", "trieu", "ton", "tieu", "la", "khong", "thach",
    "son", "kim", "au", "giang", "ung", "tu", "vien", "dam",
}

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
    "thanh": "Thành", "vinh": "Vinh", "nhat": "Nhật", "duong": "Dương",
    "luong": "Lương", "phuoc": "Phước", "thien": "Thiện",
}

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

# Danh sách quốc gia / đội tuyển chuẩn dùng để nhận diện đội nhà và đội đối thủ
KNOWN_COUNTRIES_CANONICAL = {
    "viet nam": "Việt Nam",
    "kazakhstan": "Kazakhstan",
    "han quoc": "Hàn Quốc",
    "trung quoc": "Trung Quốc",
    "nhat ban": "Nhật Bản",
    "thai lan": "Thái Lan",
    "indonesia": "Indonesia",
    "campuchia": "Campuchia",
    "malaysia": "Malaysia",
    "singapore": "Singapore",
    "philippines": "Philippines",
    "myanmar": "Myanmar",
    "bo dao nha": "Bồ Đào Nha",
    "tay ban nha": "Tây Ban Nha",
    "phap": "Pháp",
    "duc": "Đức",
    "ha lan": "Hà Lan",
    "brazil": "Brazil",
    "argentina": "Argentina",
    "iran": "Iran",
    "australia": "Australia",
    "dai loan": "Đài Loan",
    "an do": "Ấn Độ",
}

# Bảng khôi phục dấu tiếng Việt theo cụm con (áp dụng được cả khi cụm bị thiếu dấu một phần như 'hạng ba chau A')
SPORTS_SUBPHRASE_ACCENT_MAP = [
    ("doi tuyen bong chuyen nu viet nam", "đội tuyển bóng chuyền nữ Việt Nam"),
    ("doi tuyen bong chuyen nam viet nam", "đội tuyển bóng chuyền nam Việt Nam"),
    ("bong chuyen nu viet nam", "bóng chuyền nữ Việt Nam"),
    ("bong chuyen nam viet nam", "bóng chuyền nam Việt Nam"),
    ("bong chuyen nu", "bóng chuyền nữ"),
    ("bong chuyen nam", "bóng chuyền nam"),
    ("bong chuyen", "bóng chuyền"),
    ("lien doan bong da bo dao nha", "Liên đoàn bóng đá Bồ Đào Nha"),
    ("doi tuyen bo dao nha", "đội tuyển Bồ Đào Nha"),
    ("doi tuyen viet nam", "đội tuyển Việt Nam"),
    ("tuyen co vua viet nam", "tuyển cờ vua Việt Nam"),
    ("boi loi viet nam", "bơi lội Việt Nam"),
    ("boi loi", "bơi lội"),
    ("bong da", "bóng đá"),
    ("co vua", "cờ vua"),
    ("co chop", "cờ chớp"),
    ("tay co viet nam", "tay cơ Việt Nam"),
    ("co thu viet nam", "cơ thủ Việt Nam"),
    ("nam kinh ngu", "nam kình ngư"),
    ("nu kinh ngu", "nữ kình ngư"),
    ("kinh ngu", "kình ngư"),
    ("hang ba chau a", "hạng ba châu Á"),
    ("tranh hang ba", "tranh hạng ba"),
    ("hang ba", "hạng ba"),
    ("chau a", "châu Á"),
    ("dong nam a", "Đông Nam Á"),
    ("len ngoi vo dich", "lên ngôi vô địch"),
    ("cup vo dich", "Cúp vô địch"),
    ("vo dich", "vô địch"),
    ("dang quang", "đăng quang"),
    ("a quan", "Á quân"),
    ("chung ket", "chung kết"),
    ("ban ket", "bán kết"),
    ("tu ket", "tứ kết"),
    ("vong bang", "vòng bảng"),
    ("cam thi dau", "cấm thi đấu"),
    ("cu dup hcv", "cú đúp HCV"),
    ("huy chuong vang", "huy chương vàng"),
    ("huy chuong bac", "huy chương bạc"),
    ("huy chuong dong", "huy chương đồng"),
    ("chien thang", "chiến thắng"),
    ("that bai", "thất bại"),
    ("phuc thu", "phục thù"),
    ("dong doi", "đồng đội"),
    ("tu do", "tự do"),
    ("boi ech", "bơi ếch"),
    ("boi buom", "bơi bướm"),
    ("hon hop", "hỗn hợp"),
    ("tiep suc", "tiếp sức"),
    ("ti so", "tỉ số"),
    ("ty so", "tỷ số"),
    ("viet nam", "Việt Nam"),
    ("bo dao nha", "Bồ Đào Nha"),
    ("tay ban nha", "Tây Ban Nha"),
    ("han quoc", "Hàn Quốc"),
    ("thai lan", "Thái Lan"),
    ("nhat ban", "Nhật Bản"),
    ("trung quoc", "Trung Quốc"),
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
    "dan tri", "dantrei", "vnexpress", "tuoi tre", "thanh nien", "vietnamnet",
    "lao dong", "tien phong", "bong da", "bong chuyen", "boi loi", "co vua",
    "co chop", "viet", "kim anh", "h long", "thu hai", "thu ba", "thu tu",
    "thu nam", "thu sau", "thu bay", "chu nhat", "btc", "ban to chuc",
    "usd", "euro", "chung ta", "the nhung", "tuy nhien", "sang set", "toi set",
    "dau bang", "nhi bang","tphcm", "nha thi dau nguyen du", "nguyen du", "san binh duong", "binh duong",
    "nhu yen", "qdnd", "gdtd", "vpf", "luubai", "chia se", "trang chu",
    "su kien", "tin the thao", "the thao", "the thao hoc duong",
    "xuan nham dan", "mua xuan", "ket qua tran dau","ban nghiep", "ban nghiep du",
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
    r"\b(?:ASEAN[ \t]+Para[ \t]+Games|Para[ \t]+Games|SEA[ \t]+Games|AVC[ \t]+Nations[ \t]+Cup|AVC[ \t]+Cup|"
    r"Nations[ \t]+League|Premier[ \t]+League[ \t]+Pool|Hanoi[ \t]+Open[ \t]+Pool|Premier[ \t]+League|Champions[ \t]+League|"
    r"Europa[ \t]+League|(?:Billiards[ \t]+Carom(?:[ \t]+3[ \t]+băng)?[ \t]+)?World[ \t]+Cup(?:[ \t]+[A-Z][a-z]{3,})?|"
    r"AFF[ \t]+Cup|ASEAN[ \t]+Cup|Asian[ \t]+Cup|FA[ \t]+Cup|Copa[ \t]+America|"
    r"US[ \t]+Open|Wimbledon|Roland[ \t]+Garros|Australian[ \t]+Open|Grand[ \t]+Slam|"
    r"V[\-.]?League|J[\-.]?League|La[ \t]+Liga|Serie[ \t]+A|Bundesliga|NBA|ATP|WTA|Olympic|ASIAD|"
    r"[ĐDd][aạ]i[ \t]+h[oộ]i[ \t]+Th[eểế][ \t]+thao[ \t]+(?:to[aà]n[ \t]+qu[oố]c|[ĐDd]ông[ \t]+Nam[ \t]+Á|châu[ \t]+Á)|"
    r"Gi[aả]i[ \t]+v[oô][ \t]+đ[iị]ch[ \t]+(?:qu[oố]c[ \t]+gia|Đông[ \t]+Nam[ \t]+Á|châu[ \t]+Á|th[eế][ \t]+gi[oớ]i))"
    r"(?:[ \t]+20\d{2})?\b",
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
    # Cho phép từ viết HOA toàn bộ nếu là âm tiết tiếng Việt chuẩn (ĐẶNG, VĂN, LÂM, ĐẠI, HỘI...)
    if w.isupper() and len(w) >= 2:
        if not _is_valid_vn_syllable(w):
            return True
    if re.search(rf"[{VN_UPPER}{VN_LOWER}]", w) and re.search(r"\d", w):
        return True
    if re.search(r"(.)\1\1", w.lower()):
        return True
    no_acc = _remove_accents(w).lower()
    if no_acc.isalpha():
        if not re.search(r"[aeiouy]", no_acc):
            return True
        if re.search(r"[bcdfghjklmnpqrstvwxz]{4,}", no_acc):
            return True
        if re.search(r"(?:nb|bd|bp|dn|tn|kn|ln|mr|nl)$", no_acc):
            return True
        if re.match(r"^I[ir]", w) and no_acc not in {"iran", "iraq"}:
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
        if core.lower() in {"ares", "atl", "dhe", "toma", "pit", "eos", "any", "dantrei"}:
            junk += 1
            continue
        if _is_corrupted_token(core):
            junk += 1
    return junk / len(tokens)


def _normalize_ocr_sports_text(text: str) -> str:
    """Sửa các lỗi nhận dạng OCR phổ quát trên báo thể thao."""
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
    text = re.sub(rf"\b(HLV|CLB|VĐV)(?=[{VN_UPPER}])", r"\1 ", text)
    text = re.sub(r"\bJ\.League\b", "J-League", text, flags=re.IGNORECASE)
    text = re.sub(r"\bV\.League\b", "V-League", text, flags=re.IGNORECASE)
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
    """Phân tách cấu trúc văn bản OCR: lọc sạch dòng tiêu đề in/tòa soạn/nhiễu và giữ trọn nội dung bài báo."""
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

        # Bắt dòng header trang in (có hoặc không có dấu '|' trước tên báo, vd: "11/22/26, ... Dân trí")
        header_match = re.search(
            r"(.{15,})\s*(?:[|]\s*)?(?:Dân\s*tr[ií]|VnExpress|Tuổi\s*Trẻ|Thanh\s*Niên|24h)\s*$",
            line,
            re.IGNORECASE,
        )
        if header_match and (
            "|" in line or re.match(r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", line) or idx == 0
        ):
            noise_lines.append(line)
            extracted_h = re.sub(
                r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*(?:\d{1,2}:\d{2}\s*(?:AM|PM)?\s*)?",
                "",
                header_match.group(1),
                flags=re.IGNORECASE,
            ).strip()
            extracted_h = _clean_ocr_noise_chars(extracted_h)
            if len(extracted_h) >= 15 and extracted_h[0].isupper() and _segment_junk_ratio(extracted_h) < 0.28:
                title_candidates.append(extracted_h)
            continue

        # Bắt dòng chứa tên báo viết hoa (DANTRI / DANTREI) hoặc ngày đăng báo (Chủ nhật 14/06/2026)
        pub_m = re.search(r"(?:thứ\s+\w+|chủ\s+nhật)\s+(\d{1,2}/\d{1,2}/20\d{2})", line, re.IGNORECASE)
        if pub_m and len(line) <= 65:
            publish_date = pub_m.group(1)
            noise_lines.append(line)
            continue

        if (
            re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4},?\s*\d{0,2}:?\d{0,2}\s*(?:AM|PM)?", line, re.IGNORECASE)
            or re.fullmatch(r"(?:dân\s*tr[ií]|dantr[iíe1l]+|vnexpress|tuổi\s*trẻ|thanh\s*niên)", line, re.IGNORECASE)
            or (len(line) <= 45 and re.search(r"\bdantr[iíe1l]+\b", line, re.IGNORECASE))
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
            idx <= 3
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
        # Ưu tiên ứng viên tiêu đề có nhiều dấu tiếng Việt chuẩn hơn (tránh lấy bản header OCR lỗi)
        detected_title = max(
            title_candidates,
            key=lambda s: (len(VN_ACCENTED_RE.findall(s)) * 2 + len(s) - int(_segment_junk_ratio(s) * 100)),
        )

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


def _strip_dangling_boundary_words(phrase: str, allow_leading_actions: bool = False) -> str:
    """
    Gọt sạch các động từ / hư từ lơ lửng bám ở đầu hoặc cuối cụm từ khóa
    (vd: 'bóng chuyền nữ Việt Nam giành' -> 'bóng chuyền nữ Việt Nam', 'giành hạng ba châu Á' -> 'hạng ba châu Á').
    """
    words = _nfc(phrase).split()
    if not words:
        return ""

    # Bảo vệ các cụm đầu chuẩn có nghĩa (HLV ..., tỉ số ..., ngày ..., tháng ..., năm ..., thắng 3-0, thua 0-3, cấm thi đấu ...)
    p_norm = _remove_accents(" ".join(words)).lower()
    keep_lead = (
        allow_leading_actions
        or words[0].upper() in {"HLV", "CLB"}
        or bool(re.match(
            r"^(?:ti\s+so|ty\s+so|ngay|thang|nam|thang\s+\d|thua\s+\d|thua\s+nguoc|"
            r"nguoc\s+dong|loi\s+nguoc\s+dong|bi\s+loai|dung\s+buoc|chan\s+thuong|"
            r"ran\s+xuong|ap\s+dao|thang\s+ap\s+dao|vao\s+(?:tu|ban|chung)\s+ket|"
            r"cam\s+thi\s+dau|len\s+ngoi|vo\s+dich|dang\s+quang|phuc\s+thu|phat\s+\d|cu\s+dup|tranh\s+hang)",
            p_norm,
        ))
    )

    while len(words) > 1 and not keep_lead:
        if _remove_accents(words[0]).lower() in DANGLING_LEAD_VERBS_NORM:
            words.pop(0)
        else:
            break

    while len(words) > 1:
        if words[-1].lower() != "xương" and _remove_accents(words[-1]).lower() in DANGLING_TAIL_VERBS_NORM:
            words.pop()
        else:
            break

    return " ".join(words).strip(" ,.;:()\"'-")


def _build_doc_accent_map(reference_text: str) -> dict:
    """Xây dựng từ điển cụm 1-3 từ có dấu tiếng Việt đầy đủ nhất từ chính bài báo đang xét."""
    tokens = [TRIM_PUNCT_RE.sub("", t) for t in _nfc(reference_text).split()]
    tokens = [t for t in tokens if t]
    doc_map = {}
    for n in (3, 2, 1):
        for i in range(len(tokens) - n + 1):
            span = " ".join(tokens[i:i + n])
            acc_cnt = len(VN_ACCENTED_RE.findall(span))
            if acc_cnt == 0:
                continue
            key = _remove_accents(span).lower()
            cur = doc_map.get(key)
            if cur is None or acc_cnt > len(VN_ACCENTED_RE.findall(cur)):
                doc_map[key] = span
    return doc_map


def _restore_accents_smart(phrase: str, reference_text: str = "", doc_accent_map: dict = None) -> str:
    """
    Khôi phục dấu tiếng Việt tổng quát (hoạt động cả với cụm thiếu dấu một phần như 'hạng ba chau A' -> 'hạng ba châu Á'):
    1) Đối chiếu từng mảnh với bảng cụm thể thao chuẩn SPORTS_SUBPHRASE_ACCENT_MAP
    2) Đối chiếu n-gram có dấu đầy đủ từ chính bài báo (doc_accent_map).
    """
    p = _nfc(phrase).strip()
    if not p:
        return p

    words = p.split()
    if not words:
        return p

    # Bước 1: Vá từng mảnh khớp với bảng thuật ngữ thể thao chuẩn (từ dài đến ngắn)
    norm_words = [_remove_accents(w).lower() for w in words]
    i = 0
    out_words = []
    while i < len(words):
        replaced = False
        for key_norm, canon in SPORTS_SUBPHRASE_ACCENT_MAP:
            k_parts = key_norm.split()
            k_len = len(k_parts)
            if i + k_len <= len(words) and norm_words[i:i + k_len] == k_parts:
                orig_span = " ".join(words[i:i + k_len])
                # Chỉ thay khi bản chuẩn có nhiều dấu hơn hoặc sửa đúng hoa/thường tên riêng quốc gia
                if len(VN_ACCENTED_RE.findall(canon)) > len(VN_ACCENTED_RE.findall(orig_span)) or (
                    key_norm in KNOWN_COUNTRIES_CANONICAL and orig_span != canon
                ):
                    out_words.extend(canon.split())
                else:
                    out_words.extend(words[i:i + k_len])
                i += k_len
                replaced = True
                break
        if not replaced:
            out_words.append(words[i])
            i += 1

    # Bước 2: Vá thêm từ/cụm thiếu dấu dựa trên chính văn bản bài báo (vd: 'chau A' -> 'châu Á', 'Danh Hoa' -> 'Danh Hòa')
    if doc_accent_map is None and reference_text:
        doc_accent_map = _build_doc_accent_map(reference_text)

    if doc_accent_map:
        words2 = out_words
        norm2 = [_remove_accents(w).lower() for w in words2]
        final_words = []
        j = 0
        while j < len(words2):
            matched_doc = False
            for n in (3, 2, 1):
                if j + n <= len(words2):
                    sub_key = " ".join(norm2[j:j + n])
                    orig_sub = " ".join(words2[j:j + n])
                    cand = doc_accent_map.get(sub_key)
                    if cand and len(VN_ACCENTED_RE.findall(cand)) > len(VN_ACCENTED_RE.findall(orig_sub)):
                        # Không tự ý đổi chữ hoa đầu câu cho từ thường giữa cụm
                        cand_parts = cand.split()
                        for idx_c, (ow, cw) in enumerate(zip(words2[j:j + n], cand_parts)):
                            if ow[0].islower() and cw[0].isupper() and sub_key not in KNOWN_COUNTRIES_CANONICAL:
                                cand_parts[idx_c] = cw.lower()
                        final_words.extend(cand_parts)
                        j += n
                        matched_doc = True
                        break
            if not matched_doc:
                final_words.append(words2[j])
                j += 1
        out_words = final_words

    res = " ".join(out_words)
    # Chuẩn hóa tiền tố tỉ số / ngày / tháng / năm
    res = re.sub(r"^ti\s+so\b", "tỉ số", res, flags=re.IGNORECASE)
    res = re.sub(r"^ngay\s+(?=\d)", "ngày ", res, flags=re.IGNORECASE)
    res = re.sub(r"^nam\s+(?=20\d{2}\b)", "năm ", res, flags=re.IGNORECASE)
    return res


def _restore_vn_person_accents(name: str, reference_text: str, doc_accent_map: dict = None) -> str:
    """Khôi phục dấu tiếng Việt đầy đủ cho Họ + Tên đệm + Tên chính của cầu thủ/VĐV/HLV."""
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

    if not all(_is_valid_vn_syllable(w) for w in core_words):
        return name

    core_norm = _remove_accents(" ".join(core_words)).lower()
    if core_norm in VN_SHORT_NAME_PAIR_FIX and not all(VN_ACCENTED_RE.search(w) for w in core_words):
        return " ".join(prefix + [VN_SHORT_NAME_PAIR_FIX[core_norm]])

    first_norm = _remove_accents(core_words[0]).lower()
    is_vn_full = len(core_words) >= 2 and first_norm in VN_SURNAMES_NORM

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
            fixed.append(VN_MIDDLE_ACCENT_FIX[w_norm])
        elif idx == n_core - 1:
            prev_norms = [_remove_accents(x).lower() for x in core_words[:-1]]
            if w_norm == "hoa":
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
    """Chặn tên giả từ OCR như 'Any Phụ', 'Rah ÔN' bằng kiểm tra đồng nhất âm tiết tiếng Việt / ngoại ngữ."""
    if not check_words or not all(_is_valid_person_word(w) for w in check_words):
        return False

    has_vn_accent = any(VN_ACCENTED_RE.search(w) for w in check_words)
    all_vn_syllables = all(_is_valid_vn_syllable(w) for w in check_words)

    if has_vn_accent and not all_vn_syllables:
        return False
    if all_vn_syllables:
        return True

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


def _extract_opponents(text: str, title_text: str = "", doc_accent_map: dict = None) -> list[str]:
    """
    Nhóm ưu tiên độc lập: Trích xuất & xếp hạng Đối thủ (cả đội tuyển/quốc gia/CLB lẫn VĐV đối kháng).
    Ưu tiên cao cho đối thủ xuất hiện trên tiêu đề, gắn với ngữ cảnh đối đầu và được nhắc nhiều lần.
    """
    text = _nfc(text)
    sentences = _split_sentences(text)
    if not sentences:
        return []

    opp_name_pat = rf"(?:{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{0,3}})"
    # Các mẫu ngữ cảnh đối đầu (chỉ dùng cờ không phân biệt hoa/thường cho từ dẫn, giữ chặt viết hoa cho tên đối thủ)
    opp_patterns = [
        re.compile(rf"(?:[Pp]h[uụ]c\s+th[uù]|[Đđ][aá]nh\s+b[aạ]i|[Hh][aạ]\s+g[uụ]c|[Vv][uư][oợ]t\s+qua|[Đđ][oố]i\s+đ[aầ]u(?:\s+v[oớ]i)?|[Cc]h[aạ]m\s+tr[aá]n(?:\s+v[oớ]i)?)\s+(?:đ[oộ]i\s+tuy[eể]n\s+|tuy[eể]n\s+|CLB\s+)?(?P<opp>{opp_name_pat})\b"),
        re.compile(rf"(?:[Tt]h[aắ]ng|[Cc]hi[eế]n\s+th[aắ]ng|[Tt]h[aấ]t\s+b[aạ]i|[Tt]hua|[Hh][oò]a)[^.,;\n]{{0,28}}\btr[uư][oớ]c\s+(?:đ[oộ]i\s+tuy[eể]n\s+|tuy[eể]n\s+|CLB\s+)?(?P<opp>{opp_name_pat})\b"),
        re.compile(rf"(?:tr[aậ]n\s+(?:chung\s+k[eế]t|b[aá]n\s+k[eế]t|t[uứ]\s+k[eế]t|tranh\s+h[aạ]ng\s+ba|đ[aấ]u))[^.,;\n]{{0,28}}\bv[oớ]i\s+(?:ch[ií]nh\s+)?(?:đ[oộ]i\s+tuy[eể]n\s+|tuy[eể]n\s+|CLB\s+)?(?P<opp>{opp_name_pat})\b", flags=0),
        re.compile(rf"[Đđ][oố]i\s+th[uủ][^.,;\n]{{0,45}}\bl[aà]\s+(?:đ[oộ]i\s+tuy[eể]n\s+|tuy[eể]n\s+|CLB\s+)?(?P<opp>{opp_name_pat})\b"),
        re.compile(rf"[Gg][aặ]p\s+(?:tay\s+c[oơ][^.,;\n]{{0,30}}\bl[aà]\s+|đ[oố]i\s+th[uủ]\s+|đ[oộ]i\s+tuy[eể]n\s+|tuy[eể]n\s+)?(?P<opp>{opp_name_pat})\b"),
        re.compile(rf"\b[Dd][uù]\s+(?P<opp>{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{1,3}})\s+r[aấ]t\s+n[oỗ]\s+l[uự]c\b"),
        re.compile(rf"\btr[uư][oớ]c\s+(?:(?:c[oơ]\s+th[uủ]|tay\s+v[oợ]t|k[yỳ]\s+th[uủ]|v[oõ]\s+s[iĩ]|k[iì]nh\s+ng[uư]|c[aầ]u\s+th[uủ]|đ[oố]i\s+th[uủ])(?:\s+(?:s[oố]\s+\d+|h[aạ]ng\s+\d+)\s+th[eế]\s+gi[oớ]i)?\s+)(?P<opp>{opp_name_pat})\b"),
        re.compile(rf"(?:so\s+t[aà]i|đ[oọ]\s+s[uứ]c|đ[oố]i\s+đ[aầ]u|ch[aạ]m\s+tr[aá]n)\s+gi[uữ]a[^.,;\n]{{2,45}}\bv[aà]\s+(?:(?:c[oơ]\s+th[uủ]|tay\s+v[oợ]t|k[yỳ]\s+th[uủ]|v[oõ]\s+s[iĩ]|c[aầ]u\s+th[uủ]|đ[oộ]i\s+tuy[eể]n|tuy[eể]n|CLB)(?:\s+(?:s[oố]\s+\d+|h[aạ]ng\s+\d+)\s+th[eế]\s+gi[oớ]i)?\s+)?(?P<opp>{opp_name_pat})\b"),
    ]

    opp_stats = {}
    full_norm = _remove_accents(text).lower()
    title_norm = _remove_accents(title_text).lower() if title_text else ""
    is_vn_article = "viet nam" in full_norm

    def _add_opp(cand: str, bonus: float, is_country: bool = False):
        c = _strip_dangling_boundary_words(cand.strip(" ,.;:()-"))
        if not c or len(c) < 3:
            return
        words = c.split()
        norm = _remove_accents(c).lower()

        if TOURNAMENT_PAT.search(c):
            return
        if is_vn_article and norm == "viet nam":
            return
        if any(w in ENGLISH_NON_NAME_WORDS for w in norm.split()):
            return

        if norm in KNOWN_COUNTRIES_CANONICAL:
            c = KNOWN_COUNTRIES_CANONICAL[norm]
            is_country = True
        else:
            # Nếu không phải tên quốc gia chuẩn thì bắt buộc phải hợp lệ như tên VĐV/CLB (ít nhất 2 từ chuẩn)
            if len(words) < 2 or norm in NON_ATHLETE_PROPER_NORMS:
                return
            if not _is_coherent_person_name(words, has_role_cue=True):
                return
            if _remove_accents(words[0]).lower() in STRICT_NON_NAME_START and _remove_accents(words[0]).lower() not in VN_SURNAMES_NORM:
                return
            if _remove_accents(words[-1]).lower() in HARD_NON_NAME_TAIL:
                return
            c = _restore_vn_person_accents(c, text, doc_accent_map)

        rec = opp_stats.get(norm)
        if rec is None:
            # Đếm tổng số lần xuất hiện thực tế trong toàn bài báo
            mentions = len(re.findall(rf"(?<!\w){re.escape(norm)}(?!\w)", full_norm))
            title_bonus = 22.0 if (title_norm and re.search(rf"(?<!\w){re.escape(norm)}(?!\w)", title_norm)) else 0.0
            opp_stats[norm] = {
                "display": c,
                "mentions": max(1, mentions),
                "score": bonus + (max(1, mentions) * 10.0) + title_bonus + (4.0 if is_country else 6.0),
            }
        else:
            rec["score"] += bonus * 0.6

    for sent in sentences:
        if _segment_junk_ratio(sent) >= 0.48:
            continue
        for pat in opp_patterns:
            for m in pat.finditer(sent):
                _add_opp(m.group("opp").strip(), bonus=16.0)

    # Bổ sung đội tuyển/quốc gia đối thủ có nhắc tới trong bối cảnh thi đấu (tránh bỏ sót nếu OCR làm vỡ động từ đứng trước)
    if re.search(r"\b(?:thắng|thua|thất\s+bại|tranh|bán\s+kết|chung\s+kết|vòng\s+bảng|đối\s+thủ|set|t[ỷỉ]\s+số)\b", text, flags=re.IGNORECASE):
        for c_norm, c_disp in KNOWN_COUNTRIES_CANONICAL.items():
            if c_norm == "viet nam" or c_norm in {"campuchia", "florida"}:
                continue
            hits = len(re.findall(rf"(?<!\w){re.escape(c_norm)}(?!\w)", full_norm))
            if hits >= 2 or (hits >= 1 and c_norm in title_norm):
                _add_opp(c_disp, bonus=8.0, is_country=True)

    ranked = sorted(opp_stats.values(), key=lambda r: (r["score"], r["mentions"]), reverse=True)
    return [r["display"] for r in ranked]


def _extract_coaches_and_athletes(
    text: str,
    title_text: str = "",
    opponent_norms: set[str] = None,
    doc_accent_map: dict = None,
) -> tuple[list[str], list[str]]:
    """Trích xuất và xếp hạng tách biệt Huấn luyện viên và Cầu thủ/VĐV chính."""
    text = _nfc(text)
    sentences = _split_sentences(text)
    if not sentences:
        return [], []
    opponent_norms = opponent_norms or set()

    coach_explicit_pat = re.compile(
        r"\b(?:HLV|[Hh]u[aấ]n\s+luy[eệ]n\s+vi[eê]n|[Cc]hi[eế]n\s+l[uư][oợ]c\s+gia|"
        r"[Tt]huy[eề]n\s+tr[uư][oở]ng|[Nn]h[aà]\s+c[aầ]m\s+qu[aâ]n)"
        r"(?:\s+(?:tr[uư][oở]ng|ng[uư][oờ]i\s+" + CAP_WORD_PAT + r"))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b"
    )
    coach_context_pat = re.compile(
        r"(?:[Đđ][oộ]i\s+b[oó]ng\s+c[uủ]a|[Hh][oọ]c\s+tr[oò]\s+c[uủ]a|[Dd][uư][oớ]i\s+(?:th[oờ]i|s[uự]\s+d[aẫ]n\s+d[aắ]t\s+c[uủ]a))"
        r"(?:\s+(?:HLV|[oô]ng|b[aà]))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b"
    )

    athlete_role_pat = re.compile(
        r"\b(?:(?:[Nn][uữ]|[Nn]am)?\s*[Kk][iì]nh\s+ng[uưw]|"
        r"(?:[Nn][uữ]|[Nn]am)?\s*[Vv][aậ]n\s+[dđ][oộ]ng\s+vi[eê]n|"
        r"VĐV|[Tt]ay\s+c[oơ]|[Cc][oơ]\s+th[uủ]|[Kk][yỳ]\s+th[uủ]|[Cc][aầ]u\s+th[uủ]|[Ss]i[eê]u\s+sao)"
        r"(?:\s+(?:s[oố]\s+m[oộ]t\s+Vi[eệ]t\s+Nam|Vi[eệ]t\s+Nam|tr[eẻ]\s+\d+\s+tu[oổ]i(?:\s+ng[uư][oờ]i\s+" + CAP_WORD_PAT + r")?\s+l[aà]))?"
        r"\s+(?P<name>" + CAP_WORD_PAT + r"(?:\s+" + CAP_WORD_PAT + r"){1,3})\b"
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

        if not has_role_cue and len(check_words) == 2 and all(_is_valid_vn_syllable(w) for w in check_words):
            if first_norm not in VN_SURNAMES_NORM and first_norm not in VN_MIDDLE_ACCENT_FIX and core_norm not in VN_SHORT_NAME_PAIR_FIX:
                if sent_junk >= 0.15 or not any(VN_ACCENTED_RE.search(w) for w in check_words):
                    return

        display_name = f"HLV {' '.join(check_words)}" if is_coach else " ".join(check_words)
        vn_surname_bonus = 9.0 if (len(check_words) >= 2 and first_norm in VN_SURNAMES_NORM) else 0.0
        len_bonus = 4.0 if len(check_words) >= 3 else (2.0 if len(check_words) == 2 else 0.0)

        is_clean_sent = (sent_junk < 0.25 and len(sent) >= 8)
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

        for m in coach_explicit_pat.finditer(sent):
            _register(coach_stats, m.group("name").strip(), sent, sent_junk, bonus=16.0, is_coach=True, has_role_cue=True)
        for m in coach_context_pat.finditer(sent):
            _register(coach_stats, m.group("name").strip(), sent, sent_junk, bonus=12.0, is_coach=True, has_role_cue=True)

        for m in athlete_role_pat.finditer(sent):
            _register(athlete_stats, m.group("name").strip(), sent, sent_junk, bonus=12.0, is_coach=False, has_role_cue=True)

        for m in re.finditer(rf"\b{CAP_WORD_PAT}(?:\s+{CAP_WORD_PAT}){{1,3}}\b", sent):
            _register(athlete_stats, m.group(0).strip(), sent, sent_junk, bonus=0.0, is_coach=False, has_role_cue=False)

        for m in re.finditer(rf"(?<=[{VN_LOWER},\(]\s)({CAP_WORD_PAT})\b", sent):
            w = m.group(1).strip()
            w_norm = _remove_accents(w).lower()
            if len(w) >= 6 and w_norm not in STRICT_NON_NAME_START and w_norm not in NON_ATHLETE_PROPER_NORMS:
                _register(athlete_stats, w, sent, sent_junk, bonus=-2.0, is_coach=False, has_role_cue=False)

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
            rec["display"] = _restore_vn_person_accents(rec["display"], text, doc_accent_map)
            active.append((norm, rec))

        has_clean = any(rec["clean_hits"] >= 1 for _, rec in active)
        if has_clean:
            active = [
                (n, r) for n, r in active
                if r["clean_hits"] >= 1 or r["mentions"] >= 2 or (title_norm and n in title_norm)
            ]
        active.sort(key=lambda x: (x[1]["score"], x[1]["mentions"]), reverse=True)
        return [rec["display"] for _, rec in active], {n for n, _ in active}

    coaches, coach_norms = _finalize_group(coach_stats)

    # Loại tên HLV và tên đối thủ đã nằm trong nhóm Opponents khỏi Athletes để không bị lặp
    exclude_norms = coach_norms | opponent_norms
    for an in list(athlete_stats.keys()):
        if an in exclude_norms or any(an in en or en in an for en in exclude_norms):
            athlete_stats.pop(an, None)

    athletes, _ = _finalize_group(athlete_stats)
    return coaches, athletes


def _extract_tournaments(text: str) -> list[str]:
    """Nhóm giải đấu thể thao (chuẩn hóa chữ hoa WORLD CUP và gộp trọn tên giải khi bị OCR rớt chữ Cup)."""
    text = _nfc(text)
    found = []
    seen = set()
    for m in TOURNAMENT_PAT.finditer(text):
        phrase = " ".join(m.group(0).split()).strip(" ,.;:()")
        phrase = re.sub(r"\bWORLD\s+CUP\b", "World Cup", phrase)
        phrase = re.sub(r"\bĐ[aạ]i\s+h[oộ]i\s+Th[eể]\s+thao\s+to[aà]n\s+qu[oố]c\b", "Đại hội Thể thao toàn quốc", phrase, flags=re.IGNORECASE)
        norm = _remove_accents(phrase).lower()
        if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
            seen.add(norm)
            found.append(phrase)

    # Nếu bài có "Billiards Carom 3 băng" đứng ngay trước "World ... <City>" trong khi giải là "World Cup <City> <Year>"
    # thì khôi phục đúng tên giải đầy đủ (vd: Billiards Carom 3 băng World Cup Yanggu 2026)
    for idx, t in enumerate(list(found)):
        if re.match(r"^World\s+Cup\b", t, re.IGNORECASE):
            if re.search(r"\bBilliards\s+Carom(?:\s+3\s+băng)?\s+World\b", text, re.IGNORECASE):
                full_t = f"Billiards Carom 3 băng {t}"
                if _remove_accents(full_t).lower() not in seen:
                    found[idx] = full_t
                    seen.add(_remove_accents(full_t).lower())

    found.sort(key=len, reverse=True)
    return found


def _extract_sports_and_teams(text: str, doc_accent_map: dict = None) -> list[str]:
    """
    Nhóm môn thể thao, nội dung thi đấu, CLB và đội tuyển.
    Dùng [ \\t]+ thay vì \\s+ để tuyệt đối không ghép xuyên dòng.
    """
    text = _nfc(text)
    patterns = [
        rf"\b(?:[Ll]i[eê]n[ \t]+đo[aà]n[ \t]+)?(?:[Đđ][oộ]i[ \t]+tuy[eể]n[ \t]+|[Tt]uy[eể]n[ \t]+)?(?:[Bb][oó]ng[ \t]+[Cc]huy[eề]n(?:[ \t]+(?:n[uữ]|nam))?|[Bb][oó]ng[ \t]+đ[aá](?:[ \t]+(?:n[uữ]|nam))?|[Bb][oơ]i[ \t]+l[oộ]i|[Cc][oờ][ \t]+vua|[Cc][oờ][ \t]+ch[oớ]p|[Bb]illiards(?:[ \t]+(?:&[ \t]+)?(?:Snooker|Carom(?:[ \t]+3[ \t]+băng)?))?|[Pp]ool[ \t]+\d+[ \t]+bi|[Đđ]i[eề]n[ \t]+kinh|[Cc][aầ]u[ \t]+l[oô]ng|[Qq]u[aầ]n[ \t]+v[oợ]t|[Bb][oó]ng[ \t]+r[oổ]|[Bb][oó]ng[ \t]+b[aà]n|[Vv][oõ][ \t]+thu[aậ]t|[Cc][uử][ \t]+t[aạ]|[Bb][aắ]n[ \t]+s[uú]ng|[Xx]e[ \t]+đ[aạ]p|[Pp]ickleball|[Pp]encak[ \t]+[Ss]ilat|[Kk]arate|[Tt]aekwondo|[Jj]udo|[Vv]ovinam|[Ww]ushu|[Bb]oxing|[Qq]uy[eề]n[ \t]+anh|[Tt]h[eể][ \t]+d[uụ]c[ \t]+d[uụ]ng[ \t]+c[uụ]|[Bb][aắ]n[ \t]+cung|[Đđ][aấ]u[ \t]+ki[eế]m)(?:[ \t]+(?!(?:World|Cup|League|Games|Open|Tour|Master|Grand|Slam|ASEAN|SEA|AVC|AFF|Asian|Premier|Champions|Europa|Olympic|ASIAD)\b){CAP_WORD_PAT}){{0,3}}\b",
        rf"\bCLB(?:[ \t]+(?:Công[ \t]+an[ \t]+)?{CAP_WORD_PAT}){{1,4}}(?:[ \t]+(?:TPHCM|TP\.?HCM))?\b",
        rf"\b[Đđ][oộ]i[ \t]+tuy[eể]n(?:[ \t]+{CAP_WORD_PAT}){{1,3}}\b",
        r"\b(?:[Tt]ay[ \t]+c[oơ]|[Cc][oơ][ \t]+th[uủ]|[Kk][iì]nh[ \t]+ng[uư]|[Kk][yỳ][ \t]+th[uủ])[ \t]+(?:s[oố][ \t]+m[oộ]t[ \t]+)?Vi[eệ]t[ \t]+Nam\b",
        r"\b(?:[Tt]i[eế]p[ \t]+s[uứ]c[ \t]+\d+x\d+m|\d+m[ \t]+(?:t[uự][ \t]+do|b[oơ]i[ \t]+[eế]ch|b[oơ]i[ \t]+b[uư][oớ]m|(?:b[oơ]i[ \t]+)?ng[uử]a|h[oỗ]n[ \t]+h[oợ]p)(?:[ \t]+(?:nam|n[uữ]))?(?:[ \t]+[A-Z]{1,2}\d)?|[Bb][oơ]i[ \t]+ng[uử]a)\b",
    ]
    found = []
    seen = set()
    for pat in patterns:
        for m in re.finditer(pat, text):
            raw_p = " ".join(m.group(0).split()).strip(" ,.;:()")
            phrase = _strip_dangling_boundary_words(raw_p)
            phrase = _restore_accents_smart(phrase, text, doc_accent_map)
            norm = _remove_accents(phrase).lower()
            if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
                seen.add(norm)
                found.append(phrase)

    found.sort(key=len, reverse=True)
    return found


def _extract_win_loss_results(text: str, doc_accent_map: dict = None) -> list[str]:
    """
    Nhóm kết quả trận đấu, diễn biến bất ngờ (thua ngược, ngược dòng, bị loại, chấn thương),
    ngôi vô địch, huy chương, án phạt. Chặn bắt nhầm 'vô địch' trong 'ứng viên vô địch'.
    """
    text = _nfc(text)
    patterns = [
        # Ưu tiên diễn biến / kết quả cụ thể của trận đấu & sự kiện
        r"\b(?:[Tt]hua[ \t]+ng[uư][oợ]c|[Ll][oộ]i[ \t]+ng[uư][oợ]c[ \t]+d[oò]ng|[Nn]g[uư][oợ]c[ \t]+d[oò]ng|[Bb][iị][ \t]+lo[aạ]i|[Dd][uừ]ng[ \t]+b[uư][oớ]c|[Tt]h[aắ]ng[ \t]+[aá]p[ \t]+đ[aả]o|[Vv][aà]o[ \t]+(?:t[uứ]|b[aá]n|chung)[ \t]+k[eế]t|[Rr][aạ]n[ \t]+x[uư][oơ]ng(?:[ \t]+b[aà]n[ \t]+tay)?|[Cc]h[aấ]n[ \t]+th[uư][oơ]ng(?:[ \t]+(?:b[aả][ \t]+vai|vai|đ[aầ]u[ \t]+g[oố]i))?)\b",
        r"\b(?:[Ll][eê]n[ \t]+ng[oô]i[ \t]+v[oô][ \t]+đ[iị]ch|[Cc][uú]p[ \t]+v[oô][ \t]+đ[iị]ch|[Đđ][aă]ng[ \t]+quang|[Vv][oô][ \t]+đ[iị]ch|[AÁ][ \t]+qu[aâ]n|[Hh][aạ]ng[ \t]+ba[ \t]+ch[aâ]u[ \t]+[AÁaá]|[Tt]ranh[ \t]+h[aạ]ng[ \t]+ba|[Vv][iị][ \t]+tr[ií][ \t]+th[uứ][ \t]+\d+|[Cc]hung[ \t]+k[eế]t|[Bb][aá]n[ \t]+k[eế]t|[Tt][uứ][ \t]+k[eế]t)\b",
        r"\b(?:[Cc][aấ]m[ \t]+thi[ \t]+đ[aấ]u[ \t]+\d+[ \t]+ng[aà]y|[Cc][uú][ \t]+đ[uú]p[ \t]+HCV|\d+[ \t]+HCV|[Hh]uy[ \t]+ch[uư][oơ]ng[ \t]+(?:v[aà]ng|b[aạ]c|đ[oồ]ng)|[Pp]h[aạ]t[ \t]+\d+[ \t]+euro)\b",
        r"\b(?:[Cc]hi[eế]n[ \t]+th[aắ]ng[ \t]+\d{1,2}[-–]\d{1,2}|[Tt]h[aắ]ng[ \t]+(?:k[iị]ch[ \t]+t[ií]nh[ \t]+)?\d{1,2}[-–]\d{1,2}|[Tt]h[aấ]t[ \t]+b[aạ]i[ \t]+\d{1,2}[-–]\d{1,2}|[Tt]hua[ \t]+\d{1,2}[-–]\d{1,2})\b",
        r"\b(?:[Pp]h[aá][ \t]+k[yỷ][ \t]+l[uụ]c|[Xx][oô][ \t]+đ[oổ][ \t]+k[yỷ][ \t]+l[uụ]c|k[yỷ][ \t]+l[uụ]c|h[oợ]p[ \t]+đ[oồ]ng[ \t]+\d+[ \t]+n[aă]m|\d+(?:[.,]\d+)?[ \t]+t[yỷ][ \t]+đ[oồ]ng)\b",
    ]
    found = []
    seen = set()
    has_hcv = False
    for pat in patterns:
        for m in re.finditer(pat, text):
            raw_p = " ".join(m.group(0).split()).strip(" ,.;:()")
            phrase = _strip_dangling_boundary_words(raw_p)
            phrase = _restore_accents_smart(phrase, text, doc_accent_map)
            norm = _remove_accents(phrase).lower()

            # Không bắt 'vô địch' nếu chỉ là danh xưng 'ứng viên vô địch' / 'ứng cử viên vô địch' / 'cựu vô địch'
            if norm == "vo dich":
                prefix = _remove_accents(text[max(0, m.start() - 24):m.start()]).lower()
                if re.search(r"(?:ung\s+(?:cu\s+)?vien|cuu|duong\s+kim)\s*$", prefix):
                    continue

            if re.fullmatch(r"\d+\s+hcv", norm):
                if has_hcv:
                    continue
                has_hcv = True
            if phrase and norm not in seen and not any(_is_corrupted_token(w) for w in phrase.split()):
                seen.add(norm)
                found.append(phrase)
    return found
def _extract_scores(text: str) -> list[str]:
    """Nhóm tỉ số trận đấu (ưu tiên tỉ số chung cuộc/kết quả cuối trước tỉ số tạm thời) và thành tích thời gian."""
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
    """
    Nhóm thời gian diễn ra sự kiện / trận đấu.
    Chặn triệt để việc nhận nhầm tỉ số ('thắng 3-0' / 'thang 3-0') thành 'tháng 3'.
    """
    text = _nfc(text)
    found = []
    seen = set()

    patterns = [
        # Ngày/tháng cụ thể (ngày 8/6, ngày 19/2 đến 23/2)
        r"\bng[aà]y\s+(?:3[01]|[12]?\d)/(?:1[0-2]|[1-9])(?:/20\d{2})?(?:\s+đ[eế]n\s+(?:3[01]|[12]?\d)/(?:1[0-2]|[1-9]))?\b",
        # Tháng: BẮT BUỘC đúng chữ 'tháng' có dấu sắc và KHÔNG đứng trước dấu '-' của tỉ số
        r"(?<!chi[eế]n\s)\btháng\s+(?:1[0-2]|[1-9])(?:/20\d{2})?\b(?!\s*[-–]\s*\d)",
        # Nếu mất dấu 'thang' thì chỉ nhận khi có giới từ thời gian đi kèm và không phải tỉ số
        r"\b(?:vào|trong|từ|đầu|giữa|cuối)\s+(thang\s+(?:1[0-2]|[1-9])(?:/20\d{2})?)\b(?!\s*[-–]\s*\d)",
        # Ngày/tháng/năm đầy đủ (14/06/2026)
        r"\b(?:3[01]|[12]?\d)/(?:1[0-2]|[1-9])/20\d{2}\b",
        # Năm 20xx
        r"\bn[aă]m\s+20\d{2}\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            raw_val = m.group(1) if (m.lastindex and m.group(1)) else m.group(0)
            val = " ".join(raw_val.split()).strip(" ,.;:()")
            val = re.sub(r"^ngay\s+", "ngày ", val, flags=re.IGNORECASE)
            val = re.sub(r"^thang\s+", "tháng ", val, flags=re.IGNORECASE)
            val = re.sub(r"^nam\s+", "năm ", val, flags=re.IGNORECASE)
            norm = _remove_accents(val).lower()
            if val and norm not in seen:
                seen.add(norm)
                found.append(val)

    if not found and publish_date:
        found.append(publish_date)
    return found


def _extract_proper_nouns(text: str) -> list[str]:
    text = _nfc(text)
    multi = re.findall(rf"\b{CAP_WORD_PAT}(?:[ \t]+{CAP_WORD_PAT}){{1,3}}(?:[ \t]+20\d{{2}})?\b", text)
    single = re.findall(rf"(?<=[{VN_LOWER},\(][ \t])(?:{CAP_WORD_PAT}|CR7|U23|U19)\b", text)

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
            # Chặn cụm bắt đầu bằng chữ thường dính tên gọi ở cuối (vd: 'cuốn hút Linh' khi đã có 'Nguyễn Quang Linh')
            if p_words[-1] == e_words[-1] and phrase.split()[0][0].islower():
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
    if len(words) == 1 and p_norm in GENERIC_SINGLE_WORDS_NORM:
        return False
    if p_norm in {"cambodia", "cambodia press", "press", "getty", "btc", "kazakhs", "dantrei"}:
        return False
    # Chặn cụm YAKE dự phòng chứa từ lỗi OCR không phải âm tiết tiếng Việt lẫn tên quốc tế hợp lệ
    if require_domain_or_entity:
        # 1. Giữ nguyên bộ lọc cũ: chặn từ lỗi OCR trong cụm YAKE dự phòng
        ent_word_set = {
            _remove_accents(ew).lower()
            for e in entities
            for ew in e.split()
        }
        for w in words:
            wn = _remove_accents(w).lower()
            if wn.isdigit() or ALLOWED_SPORTS_CODES.match(w) or w.upper() in KNOWN_SPORTS_ACRONYMS:
                continue
            if not _is_valid_vn_syllable(w) and wn not in SPORTS_DOMAIN_ANCHORS and wn not in ent_word_set:
                return False

        # 2. Chặn cụm YAKE rời rạc có từ đệm ở giữa (vd: 'đòn vừa uyển chuyển')
        mid_filler = {
            "vua", "cung", "nhung", "da", "dang", "se", "rat", "lai", "thi",
            "ma", "nen", "khien", "boi", "vi", "cho", "voi", "nhu", "de",
        }
        if len(words) >= 3 and any(_remove_accents(w).lower() in mid_filler for w in words[1:-1]):
            return False

        # 3. Phân biệt 'chuyền' (bóng chuyền) với 'chuyển' (di chuyển / uyển chuyển)
        p_norm_words = {
            _remove_accents(w).lower()
            for w in words
            if w.lower() not in {"chuyển", "chuyến", "chuyện"}
        }
        ent_norms = [_remove_accents(e).lower() for e in entities]
        has_entity = any(e == p_norm or e in p_norm for e in ent_norms)
        has_sports_anchor = bool(p_norm_words & SPORTS_DOMAIN_ANCHORS)
        if not (has_entity or has_sports_anchor):
            return False

    return True


def _has_boundary_stitch_overlap(words_a: list[str], words_b: list[str]) -> bool:
    """
    Phát hiện 2 từ khóa bị cắt đôi từ cùng một cụm câu liền nhau (chồng lấn 1-2 từ ở ranh giới đầu/cuối,
    vd: 'bóng chuyền nữ Việt Nam giành' và 'giành hạng ba châu Á').
    """
    if len(words_a) < 2 or len(words_b) < 2:
        return False
    for k in (2, 1):
        if len(words_a) >= k and len(words_b) >= k:
            if words_a[-k:] == words_b[:k] or words_b[-k:] == words_a[:k]:
                shared = words_a[-k:] if words_a[-k:] == words_b[:k] else words_b[-k:]
                if any(len(w) >= 2 for w in shared):
                    return True
    return False


def _deduplicate_keywords(
    candidates: list[str],
    top_n: int,
    reference_text: str,
    entities: list[str],
    protected_norms: set[str] = None,
    doc_accent_map: dict = None,
) -> list[str]:
    """
    Khử trùng lặp 5 tầng tổng quát:
    1) Trùng nguyên cụm hoặc bao hàm 2 chiều theo ranh giới từ
    2) Trùng từ cụt tiền tố do OCR cắt mất đuôi (vd: 'Kazakhs' vs 'Kazakhstan')
    3) Trùng cùng một tỉ số trận đấu (vd: 'thắng 25-12' vs 'tỉ số 25-12')
    4) Trùng độ giao từ cao (>= 75%)
    5) Chồng lấn ranh giới đầu-cuối (2 mảnh cắt từ cùng 1 cụm câu liền nhau).
    """
    final = []
    final_norms = []
    seen_scores = set()
    protected_norms = protected_norms or set()

    for kw in candidates:
        kw_clean = TRIM_PUNCT_RE.sub("", _nfc(kw)).strip()
        kw_clean = _strip_dangling_boundary_words(kw_clean)
        kw_clean = _restore_accents_smart(kw_clean, reference_text, doc_accent_map)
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
            kw_clean = _strip_dangling_boundary_words(kw_clean)
            kw_clean = _restore_accents_smart(kw_clean, reference_text, doc_accent_map)

        norm = _remove_accents(kw_clean).lower()
        words = norm.split()

        score_m = re.search(r"\b(\d{1,2}-\d{1,2})\b", norm)
        if score_m and score_m.group(1) in seen_scores:
            continue

        is_dup = False
        for fn in final_norms:
            fn_words = fn.split()
            if norm == fn:
                is_dup = True
                break
            # Tầng 1: Bao hàm 2 chiều theo ranh giới từ
            if re.search(rf"(?<!\w){re.escape(norm)}(?!\w)", fn) or re.search(rf"(?<!\w){re.escape(fn)}(?!\w)", norm):
                is_dup = True
                break
            # Tầng 2: Từ cụt tiền tố
            if len(words) == 1 and len(words[0]) >= 5:
                if any(fw.startswith(words[0]) or words[0].startswith(fw) for fw in fn_words if len(fw) >= 5):
                    is_dup = True
                    break
            # Tầng 4: Độ giao từ >= 75%
            if len(words) >= 2 and len(fn_words) >= 2:
                inter = len(set(words) & set(fn_words))
                if inter / min(len(words), len(fn_words)) >= 0.75:
                    is_dup = True
                    break
            # Tầng 5: Chồng lấn ranh giới đầu-cuối từ cùng 1 câu cắt đôi
            if _has_boundary_stitch_overlap(words, fn_words):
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
    """Trả về từ khóa trích xuất trực tiếp từ bài báo, phân theo 8 nhóm trọng tâm đầy đủ."""
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    combined = "\n".join(filter(None, [info["detected_title"], info["clean_body"]]))
    def _normalize_allcaps_lines(s: str) -> str:
        out_lines = []
        for ln in s.splitlines():
            words = ln.split()
            if 2 <= len(words) <= 10 and all(w.isupper() or w.isdigit() for w in words):
                out_lines.append(" ".join(w if w in KNOWN_SPORTS_ACRONYMS else w.capitalize() for w in words))
            else:
                out_lines.append(ln)
        return "\n".join(out_lines)

    combined = _normalize_allcaps_lines(combined)
    doc_accent_map = _build_doc_accent_map(combined)

    opponents = _extract_opponents(combined, title_text=info["detected_title"], doc_accent_map=doc_accent_map)
    opp_norms = {_remove_accents(o).lower() for o in opponents}
    coaches, athletes = _extract_coaches_and_athletes(
        combined,
        title_text=info["detected_title"],
        opponent_norms=opp_norms,
        doc_accent_map=doc_accent_map,
    )

    return {
        "athletes": athletes,
        "coaches": coaches,
        "opponents": opponents,
        "tournaments": _extract_tournaments(combined),
        "sports": _extract_sports_and_teams(combined, doc_accent_map=doc_accent_map),
        "results": _extract_win_loss_results(combined, doc_accent_map=doc_accent_map),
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
    Lắp ráp từ khóa theo đúng thứ tự ưu tiên báo thể thao:
    1) Cầu thủ/VĐV chính -> 2) Huấn luyện viên -> 3) Đối thủ chính ->
    4) Giải đấu -> 5) Môn thể thao/Đội tuyển -> 6) Kết quả/Thắng thua -> 7) Tỉ số -> 8) Thời gian
    """
    doc_accent_map = _build_doc_accent_map(reference_text)
    all_priority = (
        groups["athletes"]
        + groups["coaches"]
        + groups["opponents"]
        + groups["tournaments"]
        + groups["sports"]
        + groups["results"]
        + groups["scores"]
        + groups["times"]
    )
    protected = {_remove_accents(_strip_dangling_boundary_words(x)).lower() for x in all_priority}

    c_ath = _deduplicate_keywords(groups["athletes"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_coa = _deduplicate_keywords(groups["coaches"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_opp = _deduplicate_keywords(groups["opponents"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_tou = _deduplicate_keywords(groups["tournaments"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_spo = _deduplicate_keywords(groups["sports"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_res = _deduplicate_keywords(groups["results"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_sco = _deduplicate_keywords(groups["scores"], top_n, reference_text, all_entities, protected, doc_accent_map)
    c_tim = _deduplicate_keywords(groups["times"], top_n, reference_text, all_entities, protected, doc_accent_map)

    ordered = []
    if c_ath:
        ordered.append(c_ath[0])
    if c_coa:
        ordered.append(c_coa[0])
    if c_opp:
        ordered.append(c_opp[0])
    # Nếu bài nhiều VĐV và không có cả HLV lẫn Đối thủ (vd: bơi lội Para Games), đưa VĐV thứ 2 lên ngay đầu
    if len(c_ath) > 1 and not (c_coa and c_opp):
        ordered.append(c_ath[1])
    if c_tou:
        ordered.append(c_tou[0])
    if c_spo:
        ordered.append(c_spo[0])
    if c_res:
        ordered.append(c_res[0])
    if c_sco:
        ordered.append(c_sco[0])
    if len(c_ath) > 1 and (c_coa and c_opp):
        ordered.append(c_ath[1])
    if c_tim:
        ordered.append(c_tim[0])

    ordered.extend(
        c_ath[2:] + c_coa[1:] + c_opp[1:] + c_tou[1:] + c_spo[1:] + c_res[1:] + c_sco[1:] + c_tim[1:] + algo_ranked
    )
    return _deduplicate_keywords(ordered, top_n, reference_text, all_entities, protected, doc_accent_map)
def _ensure_non_empty_parsed(raw_text: str, info: dict) -> dict:
    body = (info.get("clean_body") or "").strip()
    title = (info.get("detected_title") or "").strip()
    if len((title + " " + body).split()) < 10 and raw_text and raw_text.strip():
        cleaned = re.sub(r"\(\s*[ẢảAa]nh\s*[:\-][^)]*\)?", "", raw_text)
        cleaned = re.sub(r"https?://\S+", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            info = dict(info)
            info["clean_body"] = cleaned
    return info

def extract_keywords_yake(text: str, top_n: int = 8, parsed: dict = None) -> list[str]:
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    info = _ensure_non_empty_parsed(text, info)
    combined_text = "\n".join(filter(None, [info["detected_title"], info["clean_body"]]))
    if not combined_text.strip():
        return []

    groups = extract_keyword_groups(text, parsed=info)
    all_entities = (
        groups["athletes"]
        + groups["coaches"]
        + groups["opponents"]
        + groups["tournaments"]
        + _extract_proper_nouns(combined_text)
    )

    kw_extractor = yake.KeywordExtractor(lan="vi", n=4, dedupLim=0.65, top=35)
    yake_raw = [kw for kw, _ in kw_extractor.extract_keywords(combined_text)]

    return _assemble_priority_keywords(groups, yake_raw, combined_text, all_entities, top_n)


def extract_keywords_keybert(text: str, top_n: int = 8, parsed: dict = None) -> list[str]:
    info = parsed if parsed is not None else parse_article_structure(text, fetch_url=False)
    info = _ensure_non_empty_parsed(text, info)
    rich_text = "\n".join(filter(None, [
        info["detected_title"],
        info["detected_title"],
        info["clean_body"],
    ]))
    if not rich_text.strip():
        return []

    groups = extract_keyword_groups(text, parsed=info)
    all_entities = (
        groups["athletes"]
        + groups["coaches"]
        + groups["opponents"]
        + groups["tournaments"]
        + _extract_proper_nouns(rich_text)
    )
    doc_accent_map = _build_doc_accent_map(rich_text)
    protected = {
        _remove_accents(_strip_dangling_boundary_words(x)).lower()
        for x in (
            groups["athletes"]
            + groups["coaches"]
            + groups["opponents"]
            + groups["tournaments"]
            + groups["sports"]
            + groups["results"]
            + groups["scores"]
            + groups["times"]
        )
    }

    candidate_pool = _deduplicate_keywords(
        groups["athletes"]
        + groups["coaches"]
        + groups["opponents"]
        + groups["tournaments"]
        + groups["sports"]
        + groups["results"]
        + all_entities,
        top_n=25,
        reference_text=rich_text,
        entities=all_entities,
        protected_norms=protected,
        doc_accent_map=doc_accent_map,
    )

    model = get_keybert_model()
    kb_ranked = []
    if candidate_pool:
        try:
            # Chuyển ứng viên về chữ thường trước khi đưa vào KeyBERT để tránh cảnh báo sklearn, rồi ánh xạ lại chữ hoa chuẩn
            lower_to_orig = {}
            lower_candidates = []
            for cand in candidate_pool:
                lc = cand.lower()
                if lc not in lower_to_orig:
                    lower_to_orig[lc] = cand
                    lower_candidates.append(lc)

            kb_raw = model.extract_keywords(
                rich_text,
                candidates=lower_candidates,
                keyphrase_ngram_range=(1, 5),
                stop_words=None,
                use_mmr=True,
                diversity=0.55,
                top_n=min(top_n + 4, len(lower_candidates)),
            )
            kb_ranked = [lower_to_orig.get(kw, kw) for kw, _ in kb_raw]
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