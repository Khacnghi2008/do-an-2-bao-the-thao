import re
import yake
from keybert import KeyBERT

VIETNAMESE_STOPWORDS = [
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "người", "này", "đó", "đã", "đang", "sẽ", "tại", "khi", "từ",
    "trên", "dưới", "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên",
    "link", "nội", "dung", "dân", "trí", "tác", "giả", "ảnh", "nguồn", "ngày"
]

_keybert_model = None

def get_keybert_model():
    global _keybert_model
    if _keybert_model is None:
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model

def clean_ocr_text(text: str) -> str:
    """Loại bỏ URL, ngày giờ in báo, dãy số ID dài và từ lỗi ký tự lẫn số."""
    # 1. Xóa toàn bộ đường link URL (http, https, .com, .vn, .htm...)
    text = re.sub(r'https?://\S+|www\.\S+|\S+\.(?:com|vn|htm|html|net|org)\S*', ' ', text, flags=re.IGNORECASE)
    # 2. Xóa ngày tháng và giờ in trang (vd: 11/22/26, 10:21 AM)
    text = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}:\d{2}\s*(?:AM|PM)?\b', ' ', text, flags=re.IGNORECASE)
    # 3. Xóa các chuỗi số dài vô nghĩa >= 5 chữ số (như 110550978), giữ lại năm 4 chữ số (2026)
    text = re.sub(r'\b\d{5,}\b', ' ', text)
    # 4. Xóa từ bị OCR đọc lỗi lẫn chữ và số (vd: v4o, d1, 1g), giữ lại thuật ngữ thể thao (100m, U23, S4)
    text = re.sub(
        r'\b(?!(?:100m|200m|50m|4x50m|s4|s6|sb3|sb5|sm6|b1|b2b3|u23|u19|f1)\b)(?:[a-zA-ZÀ-ỹ]+\d+[a-zA-ZÀ-ỹ0-9]*|\d+[a-zA-ZÀ-ỹ]+)\b',
        ' ', text, flags=re.IGNORECASE
    )
    return " ".join(text.split())

def extract_proper_nouns(text: str) -> list[str]:
    """Bắt các cụm tên riêng / giải đấu / địa điểm viết hoa (vd: Dương Quốc Hoàng, Premier League Pool)."""
    matches = re.findall(r'\b(?:[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵA-Z0-9]*)(?:\s+[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵA-Z0-9]*){1,3}\b', text)
    seen = set()
    proper_kws = []
    ignore = {"Link Nội", "Dân Trí", "Tác Giả", "Chủ Nhật", "Thứ Hai", "Thứ Sáu"}
    for m in matches:
        clean_m = m.strip()
        if clean_m not in ignore and clean_m.lower() not in seen and len(clean_m) > 3:
            seen.add(clean_m.lower())
            proper_kws.append(clean_m)
    return proper_kws

def extract_keywords_yake(text: str, top_n: int = 10) -> list[str]:
    """Rút từ khóa bằng YAKE! trên văn bản đã làm sạch."""
    cleaned = clean_ocr_text(text)
    kw_extractor = yake.KeywordExtractor(
        lan="vi",
        n=3,
        dedupLim=0.7,
        top=top_n
    )
    keywords = kw_extractor.extract_keywords(cleaned)
    return [kw for kw, score in keywords]

def extract_keywords_keybert(text: str, top_n: int = 10) -> list[str]:
    """Rút từ khóa kết hợp nhận diện thực thể tên riêng và KeyBERT đa ngôn ngữ."""
    cleaned = clean_ocr_text(text)
    proper_nouns = extract_proper_nouns(cleaned)

    model = get_keybert_model()
    kb_raw = model.extract_keywords(
        cleaned,
        keyphrase_ngram_range=(1, 3),
        stop_words=VIETNAMESE_STOPWORDS,
        use_mmr=True,
        diversity=0.5,
        top_n=top_n
    )
    kb_kws = [kw for kw, _ in kb_raw]

    # Ghép ưu tiên tên riêng lên đầu, sau đó bổ sung các cụm từ khóa ngữ nghĩa của KeyBERT
    combined = []
    seen = set()
    for kw in proper_nouns + kb_kws:
        low = kw.lower().strip()
        if low not in seen and not low.isdigit() and len(low) > 2:
            seen.add(low)
            combined.append(kw)
        if len(combined) >= top_n:
            break
    return combined