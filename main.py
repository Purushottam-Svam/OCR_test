import os
import cv2
import pandas as pd
import pytesseract
import subprocess

# --- CONFIG ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
POPPLER_BIN = r"C:\Users\PurushottamKaushik\Documents\OCR_test\poppler-24.08.0\Library\bin"
INPUT_PDF = os.path.join(BASE_DIR, "input", "Inv_1.pdf")
OUTPUT_DIR = os.path.join(BASE_DIR, "debug")
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# ===========================================================================================
# HEADER OCR FUNCTION (Improved)
# ===========================================================================================
def extract_header_text(header_img, debug_dir):
    """
    Extract header text using improved preprocessing and correct PSM settings.
    Saves all debug artifacts inside debug_dir.
    """

    # 1. Grayscale ---------------------------------------------------------------
    gray = cv2.cvtColor(header_img, cv2.COLOR_BGR2GRAY)
    cv2.imwrite(os.path.join(debug_dir, "header_gray.png"), gray)

    # 2. Denoise (critical for dot-matrix/faint prints) --------------------------
    den = cv2.medianBlur(gray, 3)
    cv2.imwrite(os.path.join(debug_dir, "header_denoised.png"), den)

    # 3. Adaptive threshold ------------------------------------------------------
    thresh = cv2.adaptiveThreshold(
        den,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        2
    )
    cv2.imwrite(os.path.join(debug_dir, "header_thresh.png"), thresh)

    # 4. Run OCR with correct config for header (irregular layout) ---------------
    config = "--psm 4 -c preserve_interword_spaces=1"

    data = pytesseract.image_to_data(
        thresh,
        output_type=pytesseract.Output.DICT,
        config=config
    )

    # 5. Save RAW OCR for debugging ---------------------------------------------
    df = pd.DataFrame(data)
    df.to_csv(os.path.join(debug_dir, "header_ocr_raw.csv"), index=False)

    # Filter weak/no confidence lines
    df = df[df.conf > 20]
    df = df[df.text.str.strip() != ""]
    if df.empty:
        return "No header text found."

    # 6. Build line groups (stable version)
    df["center_y"] = df["top"] + df["height"] / 2
    df = df.sort_values("center_y")

    lines = []
    current = [df.iloc[0]]

    for i in range(1, len(df)):
        cy = df.iloc[i]["center_y"]
        base = current[0]["center_y"]

        if abs(cy - base) < 20:  # merge into same line
            current.append(df.iloc[i])
        else:
            # close line
            sorted_line = sorted(current, key=lambda x: x["left"])
            lines.append(" ".join(w["text"] for w in sorted_line))
            current = [df.iloc[i]]

    # Add last line
    sorted_line = sorted(current, key=lambda x: x["left"])
    lines.append(" ".join(w["text"] for w in sorted_line))

    final_header = "\n".join(lines)

    # 7. Save clean header text --------------------------------------------------
    with open(os.path.join(debug_dir, "header_text_clean.txt"), "w", encoding="utf-8") as f:
        f.write(final_header)

    return final_header


# ===========================================================================================
# OLD ITEMS OCR FUNCTION (Unchanged)
# ===========================================================================================
def get_text_from_zone(image_zone, v_threshold=25):
    gray = cv2.cvtColor(image_zone, cv2.COLOR_BGR2GRAY)
    data = pytesseract.image_to_data(gray, output_type=pytesseract.Output.DICT, config='--psm 6')
    df = pd.DataFrame(data)
    
    df = df[df.conf > 20]
    df['text'] = df['text'].str.strip()
    df = df[df.text != ""]
    
    if df.empty:
        return "No data found in zone."

    df['center_y'] = df['top'] + (df['height'] / 2)
    df = df.sort_values('center_y')

    lines = []
    current_line_words = [df.iloc[0]]

    for i in range(1, len(df)):
        if abs(df.iloc[i]['center_y'] - df.iloc[i-1]['center_y']) < v_threshold:
            current_line_words.append(df.iloc[i])
        else:
            sorted_line = sorted(current_line_words, key=lambda x: x['left'])
            lines.append(" ".join([w['text'] for w in sorted_line]))
            current_line_words = [df.iloc[i]]

    sorted_line = sorted(current_line_words, key=lambda x: x['left'])
    lines.append(" ".join([w['text'] for w in sorted_line]))

    return "\n".join(lines)


# ===========================================================================================
# MAIN PIPELINE
# ===========================================================================================
def execute_fixed_pipeline():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    # 1. PDF -> PNG conversion
    exe = os.path.join(POPPLER_BIN, "pdftoppm.exe")
    subprocess.run([exe, "-png", "-r", "300", "-f", "1", "-l", "1",
                    INPUT_PDF, os.path.join(OUTPUT_DIR, "full_page")])

    img_path = os.path.join(OUTPUT_DIR, "full_page-1.png")
    img = cv2.imread(img_path)
    if img is None:
        print("Error: Could not load image. Check Poppler output.")
        return

    h, w, _ = img.shape

    # 2. Separate zones (hard-coded for now)
    header_crop = img[0:int(h * 0.32), 0:w]
    items_crop = img[int(h * 0.35):int(h * 0.88), 0:w]

    cv2.imwrite(os.path.join(OUTPUT_DIR, "zone_header.png"), header_crop)
    cv2.imwrite(os.path.join(OUTPUT_DIR, "zone_items.png"), items_crop)

    # 3. HEADER OCR (NEW PART)
    header_txt = extract_header_text(header_crop, OUTPUT_DIR)

    # 4. Items OCR (OLD)
    items_txt = get_text_from_zone(items_crop, v_threshold=25)

    # 5. Save final combined output
    with open(os.path.join(OUTPUT_DIR, "llm_ready.txt"), "w", encoding="utf-8") as f:
        f.write("=== HEADER ===\n" + header_txt + "\n\n")
        f.write("=== LINE ITEMS ===\n" + items_txt)

    print("\n✅ SUCCESS")
    print(f"Check debug files in: {OUTPUT_DIR}")
    print("Generated: header_gray.png, header_denoised.png, header_thresh.png, header_ocr_raw.csv, header_text_clean.txt")


# ===========================================================================================
if __name__ == "__main__":
    execute_fixed_pipeline()
