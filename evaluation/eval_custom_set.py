import argparse
import os
import re
import sys
from collections import Counter
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.ocr_tools import ocr_tesseract, ocr_easyocr
from modules.keyword_tools import extract_keywords_yake, extract_keywords_keybert

WEIGHTS = {
    "goc_chup": 0.20,
    "nen_anh": 0.20,
    "phong_chu": 0.20,
    "nhieu": 0.20,
    "so_luong_chu": 0.20,
}


def tokenize(text: str) -> list[str]:
    text = re.sub(r"[^\w\s]", " ", str(text).lower())
    return text.split()


def word_match_accuracy(gt_text: str, pred_text: str) -> float:
    gt_tokens = tokenize(gt_text)
    pred_tokens = tokenize(pred_text)
    if not gt_tokens:
        return 0.0
    matched = sum((Counter(gt_tokens) & Counter(pred_tokens)).values())
    return matched / len(gt_tokens)


def is_keyword_matched(human_kw: str, pred_kws: list[str]) -> bool:
    h_clean = human_kw.lower().strip()
    h_words = set(h_clean.split())
    if not h_words:
        return False
    for p_kw in pred_kws:
        p_clean = p_kw.lower().strip()
        if h_clean in p_clean or p_clean in h_clean:
            return True
        if len(h_words & set(p_clean.split())) / len(h_words) >= 0.5:
            return True
    return False


def keyword_recall(human_kws: list[str], pred_kws: list[str]) -> float:
    matched = sum(1 for h_kw in human_kws if is_keyword_matched(h_kw, pred_kws))
    return matched / len(human_kws) if human_kws else 0.0


def main():
    parser = argparse.ArgumentParser(description="Chạy đánh giá độc lập cho bộ test mới")
    parser.add_argument("--data-dir", default="data/test_set_v2", help="Thư mục chứa images/ và ground_truth.csv mới")
    parser.add_argument("--out-dir", default="evaluation/results_v2", help="Thư mục lưu kết quả CSV mới")
    args = parser.parse_args()

    gt_path = os.path.join(args.data_dir, "ground_truth.csv")
    img_dir = os.path.join(args.data_dir, "images")
    os.makedirs(args.out_dir, exist_ok=True)

    gt_df = pd.read_csv(gt_path)
    missing_criteria = [c for c in WEIGHTS if c not in set(gt_df["criterion"])]
    if missing_criteria:
        print(f"⚠️ Cảnh báo: Bộ mới đang thiếu tiêu chí {missing_criteria} (tổng trọng số sẽ < 1.0).")

    # --- 1. ĐÁNH GIÁ OCR ---
    ocr_rows = []
    for _, row in gt_df.iterrows():
        img_path = os.path.join(img_dir, row["image_name"])
        gt_text = row["ground_truth_text"]

        tess_text = ocr_tesseract(img_path)
        easy_text = ocr_easyocr(img_path)
        tess_acc = word_match_accuracy(gt_text, tess_text)
        easy_acc = word_match_accuracy(gt_text, easy_text)

        ocr_rows.append({
            "image_name": row["image_name"],
            "criterion": row["criterion"],
            "tesseract_text": tess_text,
            "easyocr_text": easy_text,
            "tesseract_acc": round(tess_acc, 4),
            "easyocr_acc": round(easy_acc, 4),
        })
        print(f"[OCR] {row['image_name']} | Tesseract: {tess_acc:.2%} | EasyOCR: {easy_acc:.2%}")

    ocr_df = pd.DataFrame(ocr_rows)
    ocr_df.to_csv(os.path.join(args.out_dir, "ocr_detailed_results.csv"), index=False, encoding="utf-8-sig")

    ocr_summary = ocr_df.groupby("criterion")[["tesseract_acc", "easyocr_acc"]].mean()
    tess_final = sum(ocr_summary.loc[c, "tesseract_acc"] * w for c, w in WEIGHTS.items() if c in ocr_summary.index)
    easy_final = sum(ocr_summary.loc[c, "easyocr_acc"] * w for c, w in WEIGHTS.items() if c in ocr_summary.index)

    print("\n--- OCR TRUNG BÌNH THEO TIÊU CHÍ (BỘ MỚI) ---")
    print(ocr_summary)
    print(f"TỔNG HỢP OCR -> Tesseract: {tess_final:.2%} | EasyOCR: {easy_final:.2%}\n")

    # --- 2. ĐÁNH GIÁ TỪ KHÓA ---
    kw_rows = []
    for (_, gt_row), ocr_row in zip(gt_df.iterrows(), ocr_rows):
        text_input = str(ocr_row["easyocr_text"])
        human_kws = [k.strip() for k in str(gt_row["human_keywords"]).split(";") if k.strip()]

        yake_kws = extract_keywords_yake(text_input, top_n=10)
        kb_kws = extract_keywords_keybert(text_input, top_n=10)
        yake_score = keyword_recall(human_kws, yake_kws)
        kb_score = keyword_recall(human_kws, kb_kws)

        kw_rows.append({
            "image_name": gt_row["image_name"],
            "criterion": gt_row["criterion"],
            "weight": WEIGHTS.get(gt_row["criterion"], 0.20),
            "human_keywords": "; ".join(human_kws),
            "yake_keywords": "; ".join(yake_kws),
            "keybert_keywords": "; ".join(kb_kws),
            "yake_score": round(yake_score, 4),
            "keybert_score": round(kb_score, 4),
        })
        print(f"[KW ] {gt_row['image_name']} | YAKE: {yake_score:.2%} | KeyBERT: {kb_score:.2%}")

    kw_df = pd.DataFrame(kw_rows)
    kw_df.to_csv(os.path.join(args.out_dir, "keyword_detailed_results.csv"), index=False, encoding="utf-8-sig")

    kw_summary = kw_df.groupby("criterion")[["yake_score", "keybert_score"]].mean()
    yake_final = sum(kw_summary.loc[c, "yake_score"] * w for c, w in WEIGHTS.items() if c in kw_summary.index)
    kb_final = sum(kw_summary.loc[c, "keybert_score"] * w for c, w in WEIGHTS.items() if c in kw_summary.index)

    print("\n--- TỪ KHÓA TRUNG BÌNH THEO TIÊU CHÍ (BỘ MỚI) ---")
    print(kw_summary)
    print(f"TỔNG HỢP TỪ KHÓA -> YAKE!: {yake_final:.2%} | KeyBERT: {kb_final:.2%}")


if __name__ == "__main__":
    main()