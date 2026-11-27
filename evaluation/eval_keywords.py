import os
import sys
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.keyword_tools import extract_keywords_yake, extract_keywords_keybert

def is_keyword_matched(human_kw: str, pred_kws: list[str]) -> bool:
    """Kiểm tra 1 từ khóa chuẩn có khớp hoặc trùng >= 50% số từ với bất kỳ từ khóa máy nào không."""
    h_words = set(human_kw.lower().strip().split())
    if not h_words:
        return False
    for p_kw in pred_kws:
        p_clean = p_kw.lower().strip()
        if human_kw.lower().strip() in p_clean or p_clean in human_kw.lower().strip():
            return True
        p_words = set(p_clean.split())
        if len(h_words & p_words) / len(h_words) >= 0.5:
            return True
    return False

def keyword_recall(human_kws: list[str], pred_kws: list[str]) -> float:
    matched = sum(1 for h_kw in human_kws if is_keyword_matched(h_kw, pred_kws))
    return matched / len(human_kws) if human_kws else 0.0

def main():
    gt_df = pd.read_csv("data/ground_truth.csv")
    # Đọc kết quả OCR từ bước trước (mặc định dùng easyocr_text; đổi thành tesseract_text nếu Tesseract thắng ở Giai đoạn 3)
    ocr_df = pd.read_csv("evaluation/results/ocr_detailed_results.csv")
    merged = pd.merge(gt_df, ocr_df, on=["image_name", "criterion"])

    rows = []
    for _, row in merged.iterrows():
        text_input = str(row["easyocr_text"])
        human_kws = [k.strip() for k in str(row["human_keywords"]).split(";") if k.strip()]

        yake_kws = extract_keywords_yake(text_input, top_n=10)
        kb_kws = extract_keywords_keybert(text_input, top_n=10)

        yake_score = keyword_recall(human_kws, yake_kws)
        kb_score = keyword_recall(human_kws, kb_kws)

        rows.append({
            "image_name": row["image_name"],
            "human_keywords": "; ".join(human_kws),
            "yake_keywords": "; ".join(yake_kws),
            "keybert_keywords": "; ".join(kb_kws),
            "yake_score": round(yake_score, 4),
            "keybert_score": round(kb_score, 4),
        })
        print(f"Xong {row['image_name']} | YAKE: {yake_score:.2%} | KeyBERT: {kb_score:.2%}")

    res_df = pd.DataFrame(rows)
    res_df.to_csv("evaluation/results/keyword_detailed_results.csv", index=False, encoding="utf-8-sig")

    print("\n--- KẾT QUẢ TRUNG BÌNH TRÊN 30 ẢNH ---")
    print(f"- YAKE!:   {res_df['yake_score'].mean():.4f} ({res_df['yake_score'].mean():.2%})")
    print(f"- KeyBERT: {res_df['keybert_score'].mean():.4f} ({res_df['keybert_score'].mean():.2%})")

if __name__ == "__main__":
    main()