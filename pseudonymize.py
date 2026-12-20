"""Asli messages ko safe banata hai: har asli number ek hi nakli number (03XX-555NNNN) se badal deta hai.
Linking barqarar rehti hai (same number = same nakli number) lekin asli number kahin save nahi hota.
Use: asli messages data/real_raw.txt mein daalo (har message alag line par, chahein to shuru mein "2026-12-01 | "), phir:  python pseudonymize.py
Naye messages purane reports ke saath jurte hain; jo message pehle se hai woh dobara nahi aata.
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


DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})\s*\|\s*(.+)$")
DST = "data/real_reports.json"


def load(dst=DST):
    if not os.path.exists(dst):
        return []
    with open(dst, encoding="utf-8") as f:
        return json.load(f)


def safe_text(text):
    return extract.defang_links(pseudonymize_text(re.sub(r"\s+", " ", str(text or "")).strip()))


def add_messages(messages, dst=DST, source="crowd"):
    out = load(dst)
    seen = {r["text"] for r in out}
    last = max((int(r["id"][4:]) for r in out if str(r.get("id", "")).startswith("REAL") and r["id"][4:].isdigit()), default=0)
    today = str(datetime.date.today())
    added = []
    for date, text in messages:
        t = safe_text(text)
        if not t or t in seen:
            continue
        seen.add(t)
        last += 1
        rec = {"id": f"REAL{last:03d}", "text": t, "source": source, "date": date or today, "added": today, "_truth": "real"}
        out.append(rec)
        added.append(rec)
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return added, out


def run(src="data/real_raw.txt", dst=DST):
    if not os.path.exists(src):
        print(src, "nahi mili")
        return load(dst)
    msgs = []
    with open(src, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                m = DATED.match(line)
                msgs.append((m.group(1), m.group(2)) if m else ("", line))
    added, out = add_messages(msgs, dst)
    print(len(added), "naye asli (pseudonymized) reports, kul", len(out), "->", dst)
    return out


if __name__ == "__main__":
    run()
