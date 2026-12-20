"""Doston ke phones se asli scam messages laata hai, taake asli rings mil sakein.
Use:  python import_sms.py phone1.xml phone2.xml scam_list.txt
  .xml  = "SMS Backup & Restore" app ki backup file. Sirf inbox ke woh messages liye jate hain jo aam phone number (03xx/landline)
          se aaye aur jinhein Scam Check scam kehta hai. Company names/short codes (OPTP, Ufone, 8558), saved contacts,
          bank/wallet alerts, OTP aur aam chats chhor diye jate hain. Anjaan phone number se aaye message ke liye ek red flag
          (link, block ki dhamki, inaam, fee...) kaafi hai. Company senders bhi dekhne hon to:  --all-senders
  .txt  = pehle se chune hue scam messages: har message alag line par, ya "Date: ... / Text: ..." blocks.
Chune hue messages data/real_raw.txt mein jurte hain (yeh file GitHub par nahi jati). Unhein dekh kar ghalat line ya kisi ka naam hata dein,
phir chalao:  python run_all.py --real-only"""
import datetime
import os
import re
import sys
import xml.etree.ElementTree as ET

import extract
import scam_score

RAW = "data/real_raw.txt"
PHONE_SENDER_MIN = 1.5
TEXT_BLOCK = re.compile(r"^Text:\s*(.+)$", re.M)
DATE_LINE = re.compile(r"^Date:\s*(\d{2})-(\d{2})-(\d{4})", re.M)


def one_line(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def masked(text):
    return extract.PHONE.sub(lambda m: extract.mask(extract.norm(m.group())), extract.defang_links(text))


def phone_sender(address):
    d = extract.norm(address or "")
    return bool(re.fullmatch(r"0\d{9,11}", d))


def from_xml(path, all_senders=False):
    found, checked = [], 0
    for _, el in ET.iterparse(path):
        if el.tag != "sms":
            continue
        if el.get("type") in (None, "1"):
            contact = (el.get("contact_name") or "").strip()
            body = one_line(el.get("body"))
            from_phone = phone_sender(el.get("address"))
            if body and contact in ("", "(Unknown)", "null") and (all_senders or from_phone):
                checked += 1
                s, _ = scam_score.score(body)
                if s >= (PHONE_SENDER_MIN if from_phone else scam_score.THRESH):
                    date = ""
                    if (el.get("date") or "").isdigit():
                        date = datetime.datetime.fromtimestamp(int(el.get("date")) / 1000).strftime("%Y-%m-%d")
                    found.append((date, body))
        el.clear()
    return found, checked


def from_txt(path):
    return from_text(open(path, encoding="utf-8-sig").read())


def from_text(raw):
    raw = raw.lstrip("\ufeff")
    if TEXT_BLOCK.search(raw):
        out = []
        for block in re.split(r"\n\s*-{5,}\s*\n|\n(?=Message \d+)", raw):
            t = TEXT_BLOCK.search(block)
            if not t:
                continue
            d = DATE_LINE.search(block)
            out.append((f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else "", one_line(t.group(1))))
        return out, len(out)
    lines = [one_line(x) for x in raw.splitlines() if one_line(x)]
    return [("", x) for x in lines], len(lines)


def existing():
    if not os.path.exists(RAW):
        return set()
    with open(RAW, encoding="utf-8") as f:
        return {re.sub(r"^\d{4}-\d{2}-\d{2}\s*\|\s*", "", x.strip()) for x in f if x.strip()}


def run(paths, all_senders=False):
    have = existing()
    new = []
    for p in paths:
        if not os.path.exists(p):
            print("nahi mili:", p)
            continue
        found, checked = from_xml(p, all_senders) if p.lower().endswith(".xml") else from_txt(p)
        fresh = []
        for date, body in found:
            if body not in have:
                have.add(body)
                fresh.append((date, body))
        new += fresh
        print(f"{os.path.basename(p)}: {checked} messages dekhe, {len(found)} scam mile, {len(fresh)} naye")
    if new:
        os.makedirs("data", exist_ok=True)
        with open(RAW, "a", encoding="utf-8") as f:
            for date, body in new:
                f.write((f"{date} | " if date else "") + body + "\n")
        print(f"\n{len(new)} messages {RAW} mein jur gaye:")
        for i, (date, body) in enumerate(new, 1):
            print(f"{i:3}. {date or '----------'}  {masked(body)[:110]}")
        print(f"\n{RAW} khol kar dekh lein: jo scam nahi ya jis mein kisi ka naam ho, woh line hata dein.")
        print("Phir chalao:  python run_all.py --real-only")
    else:
        print("Koi naya scam message nahi mila.")
    return new


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
    else:
        run([a for a in sys.argv[1:] if not a.startswith("--")], "--all-senders" in sys.argv)
