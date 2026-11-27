import os
import math
import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageOps
import easyocr

if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

_easyocr_reader = None

def get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None:
        _easyocr_reader = easyocr.Reader(['vi', 'en'], gpu=False)
    return _easyocr_reader

def auto_deskew_image(image_path: str) -> np.ndarray:
    """Tự động xoay đúng chiều EXIF và căn thẳng góc nghiêng của dòng chữ."""
    pil_img = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Nối các ký tự trên cùng 1 dòng lại để đo góc nghiêng chính xác
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (35, 3))
    dilated = cv2.dilate(thresh, kernel, iterations=1)
    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    angles = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w > 60 and w > h * 2.2:
            vx, vy, _, _ = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
            vx, vy = float(vx[0]), float(vy[0])
            if vx < 0:
                vx, vy = -vx, -vy
            angle = math.degrees(math.atan2(vy, vx))
            if -45 <= angle <= 45:
                angles.append(angle)

    if angles:
        median_angle = float(np.median(angles))
        if 1.5 <= abs(median_angle) <= 40.0:
            h, w = img.shape[:2]
            center = (w / 2.0, h / 2.0)
            M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
            cos = abs(M[0, 0])
            sin = abs(M[0, 1])
            new_w = int((h * sin) + (w * cos))
            new_h = int((h * cos) + (w * sin))
            M[0, 2] += (new_w / 2.0) - center[0]
            M[1, 2] += (new_h / 2.0) - center[1]
            bg_color = tuple(map(int, np.median(img.reshape(-1, 3), axis=0)))
            img = cv2.warpAffine(
                img, M, (new_w, new_h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=bg_color
            )

    return img

def ocr_tesseract(image_path: str) -> str:
    """Trích xuất văn bản bằng Tesseract OCR sau khi căn thẳng ảnh."""
    deskewed = auto_deskew_image(image_path)
    pil_img = Image.fromarray(cv2.cvtColor(deskewed, cv2.COLOR_BGR2RGB))
    text = pytesseract.image_to_string(pil_img, lang='vie+eng')
    return " ".join(text.split())

def ocr_easyocr(image_path: str) -> str:
    """Trích xuất văn bản bằng EasyOCR sau khi căn thẳng ảnh."""
    deskewed = auto_deskew_image(image_path)
    reader = get_easyocr_reader()
    results = reader.readtext(deskewed, detail=0, paragraph=True)
    text = " ".join(results)
    return " ".join(text.split())