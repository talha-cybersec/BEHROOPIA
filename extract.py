"""Module 2: har report se numbers, wallets, organisation, trick aur 'kya maanga' nikalta hai.
Default: rules (internet/API ki zaroorat nahi). Optional: ANTHROPIC_API_KEY ho to LLM bhi use hota hai."""
import json, os, re

PHONE = re.compile(r"(?:\+92|0092|92|0)[ -]?3\d{2}[ -]?\d{3}[ -]?\d{4}")
URL = re.compile(r"(?:https?://|www\.)?[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9-]+)*\.(?:com|net|org|xyz|pk|info|top|site|online|link|app|me|co|cc|click|live|shop|icu|vip)\b(?:/[^\s]*)?", re.I)
WALLET_CTX = re.compile(r"(fee|charges|jazzcash|easypaisa)\W+(?:\w+\W+){0,3}$", re.I)
PAY_CTX = re.compile(r"\bpar\s+bhej\w*\W*$", re.I)
MONEY = re.compile(r"fee|charges|wallet|jazz\s?cash|easy\s?paisa|\bpaisa|\bpaise|\braqam", re.I)

ORGS = {"JazzCash": r"jazz\s?cash", "Easypaisa": r"easy\s?paisa", "BISP": r"bisp|benazir",
        "FBR": r"\bfbr\b|challan", "Courier": r"parcel|courier|customs", "Travel agent": r"umrah|hajj", "PTA": r"\bpta\b", "Army": r"army", "NADRA": r"nadra", "Bank": r"bank"}
TRICKS = [("fake_prize", r"lucky draw|inaam|prize|lottery|jeete"),
          ("account_block_fear", r"block|suspend"),
          ("fake_govt_payment", r"bisp|kafalat|imdad|income support"),
          ("fake_job", r"job offer|kamayein"),
          ("fake_parcel", r"parcel|courier|customs"),
          ("fake_loan", r"\bloan\b|qarza"),
          ("fake_tax_refund", r"\bfbr\b|tax refund|challan"),
          ("fake_travel", r"umrah|hajj"),
          ("fake_emergency", r"accident|hospital|musibat"),
          ("fake_investment", r"crypto|trading|investment"),
          ("fake_officer", r"officer|shubha|sim")]
ASKS = {"OTP": r"\botp\b|code", "PIN": r"\bpin\b", "CNIC": r"cnic", "FEE": r"fee|charges"}

def norm(n):
    import unicodedata
    n = "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in n)   # Urdu/Arabic digits -> 0-9
    d = re.sub(r"\D", "", n)
    if d.startswith("0092"): d = "0" + d[4:]
    elif d.startswith("92"): d = "0" + d[2:]
    return d  # 03005550101

def mask(n):  # public output ke liye
    return n[:4] + "XXX" + n[-4:]

def norm_url(u):
    """Link ko domain mein badalta hai: https://www.Abc.xyz/claim?id=1 -> abc.xyz (taake ek hi domain ek node bane)."""
    u = re.sub(r"^(?:https?://)?(?:www\.)?", "", u.strip().lower()).rstrip(".,;:!?)")
    return re.split(r"[/?#]", u)[0]

def defang(d):  # public output ke liye: link click na ho
    return d.replace(".", "[.]")

def refang(t):  # abc[.]xyz -> abc.xyz, taake defanged link bhi pehchana jaye
    return re.sub(r"hxxp", "http", str(t or ""), flags=re.I).replace("[.]", ".")

def defang_links(t):
    """Text ke andar har link ko be-kaar karta hai: path hata kar hxxps://domain[.]xyz/removed likhta hai."""
    def one(m):
        scheme, host, rest = m.group(1) or "", m.group(2), m.group(3) or ""
        scheme = "" if not scheme else ("hxxps://" if scheme.lower().startswith("https") else "hxxp://")
        return scheme + host.replace(".", "[.]") + ("/removed" if len(rest) > 1 else rest)
    t = re.sub(r"(https?://)([^\s/:?#,]+)((?::\d+)?[^\s,]*)", one, t, flags=re.I)
    return re.sub(r"(?<![\w./@\]])()((?:[a-z0-9-]+\.)+[a-z]{2,})(/[^\s,]+)", one, t, flags=re.I)

def ascii_digits(t):
    import unicodedata
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in t)

URDU = {
    "او ٹی پی": "otp", "اوٹی پی": "otp", "پن کوڈ": "pin code", "پن": "pin", "پاس ورڈ": "password", "کوڈ": "code", "شناختی کارڈ": "cnic",
    "جاز کیش": "jazzcash", "جازکیش": "jazzcash", "ایزی پیسہ": "easypaisa", "ایزی پیسا": "easypaisa", "بینظیر": "benazir", "بے نظیر": "benazir",
    "کفالت": "kafalat", "احساس پروگرام": "ehsaas", "نادرا": "nadra", "پی ٹی اے": "pta", "بینک": "bank", "آرمی": "army",
    "مبارک": "mubarak", "انعام": "inaam", "انعامی": "inaam", "لاٹری": "lottery", "لکی ڈرا": "lucky draw", "قرعہ اندازی": "lucky draw", "جیتے": "jeete", "جیتا": "jeeta",
    "بلاک": "block", "بند ہو": "band ho", "معطل": "suspend", "امداد": "imdad", "منظور": "manzoor",
    "فیس": "fee", "چارجز": "charges", "رابطہ": "rabta", "کال": "call", "نمبر": "number", "روپے": "rupees", "لاکھ": "lakh", "اکاؤنٹ": "account",
    "بھیجیں": "bhejein", "بھیجو": "bhejo", "بھیج": "bhej", "بھیجنے": "bhejne", "بتائیں": "batayen", "بتاؤ": "batao", "بتا": "bata", "شیئر": "share",
    "کریں": "karein", "کرو": "karo", "دیں": "dein", "نہ": "na", "مت": "mat", "نہیں": "nahi", "کبھی": "kabhi", "کسی": "kisi", "کو": "ko", "پر": "par", "سے": "se",
    "اپنا": "apna", "ورنہ": "warna", "فوری": "fori", "فوراً": "foran", "جلدی": "jaldi", "ابھی": "abhi", "آج ہی": "aaj hi", "غلطی سے": "ghalti se", "واپس": "wapis", "پیسے": "paise",
}
URDU_RE = re.compile(r"(?<!\w)(?:" + "|".join(sorted(map(re.escape, URDU), key=len, reverse=True)) + r")(?!\w)")

def urdu_to_roman(t):
    t = t.replace("ي", "ی").replace("ك", "ک")
    return URDU_RE.sub(lambda m: URDU[m.group()], t)

def extract_rules(text):
    text = urdu_to_roman(ascii_digits(refang(text)))
    phones, wallets = [], []
    for m in PHONE.finditer(text):
        n = norm(m.group())
        before = text[max(0, m.start() - 30):m.start()]
        before = re.split(r"[.!?]", before)[-1]          # pichle jumle ko ignore karo
        after = text[m.end():m.end() + 15]
        if re.search(r"(call|rabta|number|contact)\W*$", before, re.I):
            phones.append(n)                              # 'Call 03xx..' = contact number
        elif WALLET_CTX.search(before) or (PAY_CTX.search(before) and MONEY.search(re.split(r"[.!?]", text[:m.start()])[-1])):
            ctx = before + " " + after
            prov = next((p for p in ("JazzCash", "Easypaisa") if re.search(p, ctx, re.I)), "Unknown")
            wallets.append({"number": n, "provider": prov})
        else:
            phones.append(n)
    urls = sorted({norm_url(m.group()) for m in URL.finditer(text)})
    low = text.lower()
    orgs = [o for o, pat in ORGS.items() if re.search(pat, low)]
    tricks = [t for t, pat in TRICKS if re.search(pat, low)]
    asks = [a for a, pat in ASKS.items() if re.search(pat, low)]
    return {"phones": sorted(set(phones)), "wallets": wallets, "urls": urls, "orgs": orgs,
            "tricks": tricks, "asks": asks}

def extract_llm(text):
    """Optional: LLM API se extraction. Fail ho to None."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key: return None
    try:
        import anthropic
        c = anthropic.Anthropic(api_key=key)
        r = c.messages.create(model="claude-sonnet-4-6", max_tokens=500, messages=[{"role": "user", "content":
            "Extract from this Pakistani scam message (Roman Urdu/Urdu/English). Reply ONLY JSON with keys "
            "phones (list of contact numbers), wallets (list of {number, provider}), urls (list of domains), orgs, tricks, asks "
            "(subset of OTP,PIN,CNIC,FEE).\nMessage: " + text}])
        return json.loads(r.content[0].text.strip().strip("`").replace("json", "", 1))
    except Exception as e:
        print("LLM fail, rules use ho rahe hain:", e); return None

def run():
    reports = json.load(open("data/all_reports.json" if os.path.exists("data/all_reports.json") else "data/reports.json", encoding="utf-8"))
    out = []
    for r in reports:
        e = extract_llm(r["text"]) or extract_rules(r["text"])
        e.setdefault("urls", [])
        out.append({"id": r["id"], "text": r["text"], "source": r["source"], "date": r["date"],
                    "truth": r.get("_truth"), **e})
    json.dump(out, open("data/extracted.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(out), "reports extract hue -> data/extracted.json")

if __name__ == "__main__":
    run()
