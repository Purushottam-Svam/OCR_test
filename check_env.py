import os
import subprocess

POPPLER_BIN = r"C:\Users\PurushottamKaushik\Downloads\Release-25.12.0-0\poppler-25.12.0\Library\bin"

def check_poppler():
    pdfinfo_path = os.path.join(POPPLER_BIN, "pdfinfo.exe")
    if os.path.exists(pdfinfo_path):
        print(f"[SUCCESS] Found Poppler at: {pdfinfo_path}")
        # Try to run it
        try:
            result = subprocess.run([pdfinfo_path, "-v"], capture_output=True)
            print("[SUCCESS] Poppler is functional.")
        except Exception as e:
            print(f"[FAIL] Poppler found but cannot execute: {e}")
    else:
        print(f"[FAIL] Could not find pdfinfo.exe at {pdfinfo_path}")

if __name__ == "__main__":
    check_poppler()