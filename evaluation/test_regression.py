import os
import sys
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.keyword_tools import parse_article_structure, extract_keywords_yake
from modules.text_postprocess import clean_ocr_raw_text, refine_keywords

WEIGHTS = {
    "goc_chup": 0.20,
    "nen_anh": 0.20,
    "phong_chu": 0.20,
    "nhieu": 0.20,
    "so_luong_chu": 0.20,
}

# Ngưỡng sàn bắt buộc phải giữ vững từ kết quả chuẩn hiện tại (YAKE 74.34%)
MIN_WEIGHTED_SCORE = 0.7350
BANNED_ARTIFACTS = ["110550978", "omén", "http://", "https://", "11/22/26"]


def is_matched(human_kw: str, pred_kws: list[str]) -> bool:
    h_clean = human_kw.lower().strip()
    h_words = set(h_clean.split())
    if not h_words:
        return False
    for p_kw in pred_kws:
        p_clean = p_kw.lower().strip()
        if h_clean in p_clean or p_clean in h_clean:
            return True
        p_words = set(p_clean.split())
        if len(h_words & p_words) / len(h_words) >= 0.5:
            return True
    return False


def run_regression():
    gt_df = pd.read_csv("data/ground_truth.csv")
    ocr_df = pd.read_csv("evaluation/results/ocr_detailed_results.csv")
    if "criterion" in ocr_df.columns:
        ocr_df = ocr_df.drop(columns=["criterion"])
    merged = pd.merge(gt_df, ocr_df, on="image_name")

    assert len(merged) == 30, f"Thiếu ảnh kiểm thử! Chỉ ghép được {len(merged)}/30 ảnh."

    rows = []
    errors = []
    for _, row in merged.iterrows():
        raw_text = str(row["easyocr_text"])
        human_kws = [k.strip() for k in str(row["human_keywords"]).split(";") if k.strip()]

        cleaned, _ = clean_ocr_raw_text(raw_text)
        parsed = parse_article_structure(cleaned, fetch_url=False)
        raw_kws = extract_keywords_yake(cleaned, top_n=10, parsed=parsed)
        final_kws = refine_keywords(raw_kws, cleaned)[:10]

        matched = sum(1 for h in human_kws if is_matched(h, final_kws))
        score = matched / len(human_kws) if human_kws else 0.0

        # Kiểm tra không tái phát lỗi cũ: không có ảnh 0%, không lọt rác URL/header
        if score == 0.0:
            errors.append(f"[LỖI 0%] {row['image_name']} tụt về 0% | kws={final_kws}")
        joined = " ".join(final_kws).lower()
        for bad in BANNED_ARTIFACTS:
            if bad in joined:
                errors.append(f"[LỌT RÁC '{bad}'] {row['image_name']} | kws={final_kws}")

        rows.append({
            "image_name": row["image_name"],
            "criterion": row["criterion"],
            "score": score,
        })

    df_res = pd.DataFrame(rows)
    summary = df_res.groupby("criterion")["score"].mean()
    weighted = sum(summary.loc[c] * w for c, w in WEIGHTS.items() if c in summary.index)

    print("=== KẾT QUẢ KIỂM THỬ HỒI QUY (30 ẢNH CŨ) ===")
    print(summary)
    print(f"Điểm tổng hợp có trọng số: {weighted:.4f} ({weighted:.2%})")

    if weighted < MIN_WEIGHTED_SCORE:
        errors.append(f"[TỤT ĐIỂM] Điểm tổng hợp {weighted:.2%} < ngưỡng sàn {MIN_WEIGHTED_SCORE:.2%}")

    if errors:
        print("\n❌ PHÁT HIỆN LỖI HỒI QUY (KHÔNG ĐƯỢC COMMIT):")
        for err in errors:
            print(" -", err)
        sys.exit(1)
    else:
        print("\n✅ PASS 100%: Giữ vững điểm trên 30 ảnh cũ, không tái phát lỗi nào!")


if __name__ == "__main__":
    run_regression()