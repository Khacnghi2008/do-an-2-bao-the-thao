import yake
from keybert import KeyBERT

# Danh sách một số từ dừng (stop words) phổ biến trong tiếng Việt để lọc nhiễu
VIETNAMESE_STOPWORDS = [
    "và", "của", "là", "có", "trong", "cho", "với", "được", "các", "những",
    "một", "người", "này", "đó", "đã", "đang", "sẽ", "tại", "khi", "từ",
    "trên", "dưới", "về", "sau", "trước", "cũng", "như", "nhưng", "vì", "nên"
]

_keybert_model = None

def get_keybert_model():
    global _keybert_model
    if _keybert_model is None:
        _keybert_model = KeyBERT(model="paraphrase-multilingual-MiniLM-L12-v2")
    return _keybert_model

def extract_keywords_yake(text: str, top_n: int = 10) -> list[str]:
    """Rút từ khóa bằng YAKE! (điểm càng thấp càng quan trọng)."""
    kw_extractor = yake.KeywordExtractor(
        lan="vi",
        n=3,              # Lấy cụm từ tối đa 3 từ (vd: 'tuyển việt nam')
        dedupLim=0.7,     # Loại bỏ các cụm từ trùng lặp quá nhiều
        top=top_n
    )
    keywords = kw_extractor.extract_keywords(text)
    return [kw for kw, score in keywords]

def extract_keywords_keybert(text: str, top_n: int = 10) -> list[str]:
    """Rút từ khóa bằng KeyBERT đa ngôn ngữ."""
    model = get_keybert_model()
    keywords = model.extract_keywords(
        text,
        keyphrase_ngram_range=(1, 3),
        stop_words=VIETNAMESE_STOPWORDS,
        use_mmr=True,     # Maximal Marginal Relevance giúp từ khóa đa dạng, không lặp ý
        diversity=0.5,
        top_n=top_n
    )
    return [kw for kw, score in keywords]