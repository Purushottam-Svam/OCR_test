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

def execute_fixed_pipeline():
    if not os.path.exists(OUTPUT_DIR): os.makedirs(OUTPUT_DIR)

    # 1. PDF TO IMAGE
    exe = os.path.join(POPPLER_BIN, "pdftoppm.exe")
    subprocess.run([exe, "-png", "-r", "300", "-f", "1", "-l", "1", INPUT_PDF, os.path.join(OUTPUT_DIR, "full_page")])
    
    img_path = os.path.join(OUTPUT_DIR, "full_page-1.png")
    img = cv2.imread(img_path)
    if img is None: 
        print("Error: Could not load image. Check Poppler output.")
        return
    
    h, w, _ = img.shape

    # 2. SEPARATE ZONES & SAVE IMAGES (What you asked for)
    # Header: Top 30% | Items: 35% to 85%
    header_crop = img[0:int(h*0.32), 0:w]
    items_crop = img[int(h*0.35):int(h*0.88), 0:w]

    cv2.imwrite(os.path.join(OUTPUT_DIR, "zone_header.png"), header_crop)
    cv2.imwrite(os.path.join(OUTPUT_DIR, "zone_items.png"), items_crop)

    # 3. OCR PROCESSING FUNCTION
    def get_text_from_zone(image_zone, v_threshold=25):
        # Pre-process: Grayscale + Sharpen
        gray = cv2.cvtColor(image_zone, cv2.COLOR_BGR2GRAY)
        
        # Get data with coordinates
        data = pytesseract.image_to_data(gray, output_type=pytesseract.Output.DICT, config='--psm 6')
        df = pd.DataFrame(data)
        
        # Filter noise and empty strings
        df = df[df.conf > 20]
        df['text'] = df['text'].str.strip()
        df = df[df.text != ""]
        
        if df.empty: return "No data found in zone."

        # Calculate vertical center
        df['center_y'] = df['top'] + (df['height'] / 2)
        df = df.sort_values('center_y')

        # Group words into lines
        lines = []
        current_line_words = [df.iloc[0]]
        
        for i in range(1, len(df)):
            # If the vertical distance is small, it's the same line
            if abs(df.iloc[i]['center_y'] - df.iloc[i-1]['center_y']) < v_threshold:
                current_line_words.append(df.iloc[i])
            else:
                # Sort the line we just finished by X-coordinate (left to right)
                sorted_line = sorted(current_line_words, key=lambda x: x['left'])
                lines.append(" ".join([w['text'] for w in sorted_line]))
                current_line_words = [df.iloc[i]]
        
        # Add the final line
        sorted_line = sorted(current_line_words, key=lambda x: x['left'])
        lines.append(" ".join([w['text'] for w in sorted_line]))
        
        return "\n".join(lines)

    # 4. RUN & SAVE
    header_txt = get_text_from_zone(header_crop, v_threshold=35)
    items_txt = get_text_from_zone(items_crop, v_threshold=25)

    with open(os.path.join(OUTPUT_DIR, "llm_ready.txt"), "w", encoding="utf-8") as f:
        f.write("=== HEADER ===\n" + header_txt + "\n\n")
        f.write("=== LINE ITEMS ===\n" + items_txt)

    print(f"Success. Check 'zone_header.png', 'zone_items.png', and 'llm_ready.txt' in {OUTPUT_DIR}")

if __name__ == "__main__":
    execute_fixed_pipeline()