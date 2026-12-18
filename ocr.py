"""Screenshot se text nikalna (Tesseract). Windows par Tesseract installer chahiye (README dekho)."""
import os, shutil
import pytesseract
from PIL import Image

WIN_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if not shutil.which("tesseract") and os.path.exists(WIN_PATH):
    pytesseract.pytesseract.tesseract_cmd = WIN_PATH

def image_to_text(path):
    img = Image.open(path)
    try:
        langs = pytesseract.get_languages()
        lang = "eng+urd" if "urd" in langs else "eng"   # Urdu data na ho to English
    except Exception:
        lang = "eng"
    return pytesseract.image_to_string(img, lang=lang).strip()

if __name__ == "__main__":
    import sys; print(image_to_text(sys.argv[1]))
