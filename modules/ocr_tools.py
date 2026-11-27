import pytesseract
from PIL import Image
import easyocr
import os

# Cấu hình đường dẫn Tesseract trên Windows
if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Khởi tạo EasyOCR một lần duy nhất để tránh nạp lại model nhiều lần gây chậm
_easyocr_reader = None

def get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None:
        # gpu=False để chạy ổn định trên mọi laptop không có card đồ họa NVIDIA
        _easyocr_reader = easyocr.Reader(['vi', 'en'], gpu=False)
    return _easyocr_reader

def ocr_tesseract(image_path: str) -> str:
    """Trích xuất văn bản bằng Tesseract OCR (hỗ trợ Việt + Anh)."""
    img = Image.open(image_path)
    text = pytesseract.image_to_string(img, lang='vie+eng')
    return " ".join(text.split())

def ocr_easyocr(image_path: str) -> str:
    """Trích xuất văn bản bằng EasyOCR (hỗ trợ Việt + Anh)."""
    reader = get_easyocr_reader()
    results = reader.readtext(image_path, detail=0)
    text = " ".join(results)
    return " ".join(text.split())