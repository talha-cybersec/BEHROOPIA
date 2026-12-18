"""Explainable scam score (rules). Har signal ka wazan aur wajah dikhai jati hai.
Maqsad: 'OTP' lafz dekh kar scam na kehna; 'OTP bhejo/batao' (request) aur 'OTP kisi ko na batayen' (warning) mein farq karna."""
import re
import extract

W = {"request_secret": 3.0, "threat": 1.5, "reward": 2.0, "govt": 1.0, "contact_cta": 2.0, "link": 1.5, "fee": 1.5, "urgency": 1.0, "refund": 3.0, "promo": -1.5, "story": 2.0}
THRESH = 3.0
LEGIT_PENALTY = 2.0

SECRET = r"(?:pin|otp|cnic|password|passcode|cvv|code)"
ASKV = r"\b(?:send|share|bhej\w*|bata\w*|btao|dain|den|dein|dijiye|karin|krain|karein|krein|krn|kren|provide|enter|verify|confirm|reply|sms|mention|dalen|daal\w*)\b"
NEG = r"\b(?:do not|don't|dont|never|na|mat|nahi|nhi|not)"
NEG_AFTER = r"\b(?:share|disclose|bata|bhej)\W+(?:na|mat|nahi|nhi)\W+(?:kar\w*|kr\w*|dein|den|dain)\b"
NUM = r"(?<!\d)0?3\d{8,9}(?!\d)"          # 03xx-xxxxxxx, 3xx-xxxxxxx, aur ek digit kam wale numbers bhi

PAT = {
 "threat": r"\b(?:block|blocked|freeze|frozen|suspend\w*|hack\w*|band ho|restrict\w*|deactivat\w*|unauthori[sz]ed|suspicious|shubha)\b",
 "reward": r"\b(?:mubarak|congrat\w*|inam|inaam|lottery|lucky|prize|jeeto|jeet\w*|won|winner|reward|bonus|gift|lakh ka|lac)\b|(?:selected|chosen|nikla|nikli|approved|manzoor).{0,40}(?:rupees?|rs|lac|lakh|aid|imdad|car|cash)|(?:aid|imdad) (?:has been )?(?:approved|manzoor)",
 "govt": r"\b(?:8171|bisp|ehsaas|benazir|fbr|nadra|pta|kafalat|income support|sarkari|ministry)\b",
 "link": r"(?:https?://|www\.|bit\.ly|tinyurl|\b[a-z0-9-]+\.(?:xyz|top|site|online|click|info|live|icu)\b)",
 "fee": r"\b(?:fee|charges|processing|registration|tax)\b.{0,40}?\b(?:bhej\w*|send|jama|transfer|pay|dein|den)\b|\b(?:bhej\w*|send|jama|transfer|pay)\b.{0,40}?\b(?:fee|charges|processing)\b",
 "refund": r"ghalti se.{0,60}(?:rs|rupay|rupee|paise|raqam|amount)|(?:wapis|waapis|wapas|return|refund).{0,25}(?:bhej|kar|krn|karein|dain|den|send)",
 "promo": r"\b(?:sale|% ?off|discount|collection|outlet|deals?|shop(?:ping)?|stores?|brand|member(?:ship)?)\b",
 "urgency": r"\b(?:abhi|fori|foran|jaldi|urgent|immediately|warna|otherwise|24 ?(?:ghante|hours)|aaj hi|today)\b",
}
LEGIT = r"(?:trx id|transaction id|txn|successfully|available balance|deposit(?:ed)?|credited|debited|deducted|bill (?:is |has been )?(?:paid|cleared|due)|due date|salary|e-?challan|statement|your otp (?:for|is)|otp (?:for|is) \d)"

STORY = r"\b(?:job offer|kamay\w+|parcel|customs|courier|loan|qarza|tax refund|challan|umrah|hajj|crypto|trading|investment|accident|hospital|balloting|scholarship|visa|meter|token fee|sim)\b"

def _request_secret(t):
    for m in re.finditer(SECRET, t):
        win = t[max(0, m.start() - 40): m.end() + 40]
        if re.search(NEG + r"\W+(?:\w+\W+){0,3}" + r"(?:share|batay\w*|bata\w*|bhej\w*|dain|den|dein|disclose|give)", win): continue   # 'do not share'
        if re.search(NEG_AFTER, win): continue
        if re.search(ASKV, win): return True
    return False

def score(text):
    t = extract.urdu_to_roman(extract.ascii_digits(extract.refang(text))).lower()
    reasons, s = [], 0.0
    if _request_secret(t): s += W["request_secret"]; reasons.append("PIN/OTP/CNIC maanga ja raha hai")
    for k in ("threat", "reward", "govt", "link", "fee", "urgency"):   # refund aur promo neeche alag
        if re.search(PAT[k], t): s += W[k]; reasons.append({"threat": "block/freeze ki dhamki", "reward": "inaam/lottery ka lalach", "govt": "sarkari naam (BISP/FBR/NADRA...)",
                                                            "link": "shubha wala link", "fee": "fee/charges bhejne ko kaha", "urgency": "jaldi ka dabao"}[k])
    if (re.search(NUM, t) and re.search(r"\b(?:call|sms|whatsapp|rabta|contact|message|par|number)\b", t)) or re.search(r"\b(?:is|iss|ye|yeh|us) number (?:par|pe)\b", t):
        s += W["contact_cta"]; reasons.append("kisi number par call/SMS karne ko kaha")
    if re.search(PAT["reward"], t) and re.search(r"\b(?:honda|toyota|car|bike|motorcycle|iphone|laptop|prize bond|gold|1000cc)\b", t):
        s += 1.0; reasons.append("inaam mein gaari/gold/cash jaisi cheez")
    if re.search(STORY, t) and re.search(PAT["fee"], t) and extract.extract_rules(t)["wallets"]:
        s += W["story"]; reasons.append("mashhoor scam kahani (job/parcel/loan/umrah...) aur fee zaati wallet par")
    if re.search(PAT["refund"], t): s += W["refund"]; reasons.append("ghalti se paisa aane / wapis bhejne ka bahana")
    if re.search(PAT["promo"], t) and not _request_secret(t): s += W["promo"]; reasons.append("brand promotion jaisa (sale/discount)")
    legit = bool(re.search(LEGIT, t))
    if legit and not _request_secret(t): s -= LEGIT_PENALTY; reasons.append("asli notification jaisa (transaction/bill/OTP warning)")
    return round(s, 2), reasons

def is_scam_text(text, thresh=None):
    s, r = score(text); return s >= (THRESH if thresh is None else thresh)
