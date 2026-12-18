"""Asli messages ko safe banata hai: har asli number ek hi nakli number (03XX-555NNNN) se badal deta hai.
Linking barqarar rehti hai (same number = same nakli number) lekin asli number kahin save nahi hota.
Use: asli messages data/real_raw.txt mein daalo (har message alag line par), phir:  python pseudonymize.py
Sirf unhi logon ke messages jinhon ne ijazat di ho; naam wagaira haath se hata do."""
import datetime
import hashlib
import json
import os
import re
import extract

CNIC_RE = re.compile(r"(?<!\d)\d{5}[-\s]?\d{7}[-\s]?\d(?!\d)")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


SALT = os.getenv("BEHROOPIA_SALT", "behroopia")   # asli data ke liye apna khufia salt rakhein


def fake(n):
    """Deterministically map a normalized Pakistani mobile number to a synthetic 03XX-555NNNN number."""
    digits = re.sub(r"\D", "", str(n))
    if len(digits) < 4:
        digits = digits.ljust(4, "0")
    h = int(hashlib.sha256((f"{SALT}-salt-" + digits).encode("utf-8")).hexdigest(), 16) % 10000
    prefix = digits[2:4] if digits.startswith("03") else "00"
    return f"03{prefix}-555{h:04d}"        # prefix 03XX wahi, baqi nakli


def fake_cnic(raw):
    """Deterministically map a CNIC string to a clearly synthetic masked placeholder."""
    digits = re.sub(r"\D", "", str(raw))
    h = int(hashlib.sha256((f"{SALT}-cnic-" + digits).encode("utf-8")).hexdigest(), 16) % 10000
    return f"00000-555{h:04d}-0"


def fake_email(raw):
    """Deterministically pseudonymize an email address while preserving linkability."""
    norm_email = str(raw).strip().lower()
    h = hashlib.sha256((f"{SALT}-email-" + norm_email).encode("utf-8")).hexdigest()[:8]
    return f"user-{h}@redacted.invalid"


def pseudonymize_text(text):
    """Pseudonymize phone/wallet numbers, CNICs, and email addresses in text before persistence.

    Keeps synthetic 03XX-555NNNN formatting so indicator linking still works across reports
    without ever storing the original PII.
    """
    if not text:
        return ""
    t = extract.ascii_digits(str(text))
    t = extract.PHONE.sub(lambda m: fake(extract.norm(m.group())), t)
    t = CNIC_RE.sub(lambda m: fake_cnic(m.group()), t)
    t = EMAIL_RE.sub(lambda m: fake_email(m.group()), t)
    return t


def run(src="data/real_raw.txt", dst="data/real_reports.json"):
    if not os.path.exists(src):
        print(src, "nahi mili")
        return []
    out = []
    with open(src, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            t = extract.defang_links(pseudonymize_text(line))
            out.append({
                "id": f"REAL{i:03d}",
                "text": t,
                "source": "crowd",
                "date": str(datetime.date.today()),
                "_truth": "real",
            })
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(len(out), "asli (pseudonymized) reports ->", dst)
    return out


if __name__ == "__main__":
    run()
