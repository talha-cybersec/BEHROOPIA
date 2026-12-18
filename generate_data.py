"""Nakli (synthetic) scam reports banata hai. Saare numbers 555 pattern ke hain = clearly fake."""
import datetime, json, random
import extract
random.seed(7)

WALLETS_AB = [("JazzCash", "0300-5550101"), ("Easypaisa", "0345-5550102"), ("JazzCash", "0301-5550103")]
WALLETS_C = [("Easypaisa", "0333-5550201"), ("JazzCash", "0312-5550202")]

def num(i): return f"03{random.choice('0134')}{random.randint(0,9)}-555{i:04d}"

A = [
 "Mubarak ho! Aap ka JazzCash lucky draw mein {amt} ka inaam nikla hai. Inaam hasil karne ke liye processing fee {fee} {w} par bhejein. Rabta: {n}",
 "JazzCash lucky draw: aap ne {amt} jeete hain. Code verify karne ke liye {n} par call karein aur {fee} {wn} account {w} mein bhej dein.",
 "Congratulations! Your JazzCash lucky draw prize of Rs {amt} is ready. Send processing fee Rs {fee} to {wn} {w}. Call {n}",
 "Aap ka JazzCash inaam {amt} nikla hai. Apna OTP code bata dein aur {fee} fee {wn} {w} par transfer karein. Number {n}",
 "Lucky draw mein aap ki lottery lag gayi hai {amt} ki. Fee {fee} {w} ({wn}) par bhejein, phir inaam milega. Call {n}",
]
B = [
 "BISP ki taraf se aap ka {amt} ka imdad payment manzoor hua hai. Registration fee {fee} {wn} {w} par bhejein. Rabta {n}",
 "Benazir Income Support: aap ki raqam {amt} tayyar hai. CNIC aur OTP bataein, fee {fee} {w} ({wn}) mein jama karwaein. Call {n}",
 "BISP Kafalat payment {amt} approve ho gayi. Charges {fee} {wn} account {w} par bhejein warna payment cancel. {n}",
]
C = [
 "Aap ka Easypaisa account block hone wala hai. Fori {n} par call karein aur apna PIN aur OTP bataein. Verification fee {fee} {wn} {w}",
 "Easypaisa alert: account suspend ho jayega. Apna CNIC aur OTP code {n} par share karein. Unblock fee {fee} {wn} {w}",
 "Your Easypaisa account will be blocked today. Call {n} and share OTP. Pay Rs {fee} unblock fee to {wn} {w}",
]
NOISE = [
 ("PTA ki taraf se aap ki SIM 24 ghante mein block ho jayegi. Verify karne ke liye CNIC bhejein {n}", ("Easypaisa", "0321-5550301")),
 ("Bank officer bol raha hoon. Aap ke card par shubha activity hai. OTP bataein. Call {n}", ("JazzCash", "0302-5550302")),
 ("Ghar baithe job offer: rozana 5000 kamayein. Registration fee 1500 {wn} {w} par bhejein. {n}", ("Easypaisa", "0346-5550303")),
 ("Army welfare scheme se aap ka inaam nikla hai. Fee 2000 {wn} {w}. Call {n}", ("JazzCash", "0303-5550304")),
 ("Aap ka NADRA data update nahi hua. CNIC aur PIN bhejein {n}", ("Easypaisa", "0347-5550305")),
]

def make(tpls, wallets, count, start, label, nums):
    out = []
    for k in range(count):
        wn, w = random.choice(wallets)
        text = random.choice(tpls).format(amt=random.choice(["50,000","1 lakh","25,000","75,000"]),
                                          fee=random.choice(["2000","1500","3000","2500"]),
                                          wn=wn, w=w, n=random.choice(nums))
        out.append({"id": f"R{start+k:03d}", "text": text,
                    "source": random.choice(["sms","whatsapp","call_transcript"]),
                    "date": f"2026-11-{random.randint(1,28):02d}", "_truth": label})
    return out

nums_a = [num(i) for i in range(1, 7)]
nums_b = [num(i) for i in range(10, 15)]
nums_c = [num(i) for i in range(20, 24)]
rep = make(A, WALLETS_AB, 15, 1, "A", nums_a)
rep += make(B, WALLETS_AB, 10, 16, "B", nums_b)
rep += make(C, WALLETS_C, 8, 26, "C", nums_c)
for i, (t, (wn, w)) in enumerate(NOISE):
    n = num(30 + i)
    for j in range(1 if i < 2 else 1):
        rep.append({"id": f"R{34+i:03d}", "text": t.format(n=n, wn=wn, w=w), "source": "sms",
                    "date": "2026-11-15", "_truth": "noise"})
# Phishing links (alag RNG, taake upar ka data na badle). A aur B ek link share karte hain.
_r = random.Random(11)
LINKS = {"A": ["jazzcash-inaam.xyz", "jc-luckydraw.top"], "B": ["bisp-payment.site", "jazzcash-inaam.xyz"], "C": ["easypaisa-unblock.online"]}
for r in rep:
    if r["_truth"] in LINKS and _r.random() < 0.6:
        r["text"] += " Link: https://" + _r.choice(LINKS[r["_truth"]]) + "/claim"
    elif r["_truth"] == "noise" and _r.random() < 0.6:
        r["text"] += " Link: www.verify-" + str(_r.randint(100, 999)) + ".info"
random.shuffle(rep)

GANGS = {
 "D": {"wallets": [("Easypaisa", "0346-5550401"), ("JazzCash", "0304-5550402")], "phones": 5, "urls": ["easy-kamai.online", "ghar-job.site"], "n": 22, "from": 8, "texts": [
   "Ghar baithe job offer: rozana {amt} kamayein. Registration fee {fee} {wn} {w} par bhejein. Rabta: {n}",
   "Online typing job offer! Roz ke {amt} kamayein, training ke liye fee {fee} {w} ({wn}) par bhejein. Call {n}",
   "YouTube videos like karein aur {amt} kamayein. Account activate karne ki fee {fee} {wn} {w} par jama karwaein. WhatsApp number {n}"]},
 "E": {"wallets": [("JazzCash", "0302-5550411"), ("JazzCash", "0305-5550412"), ("Easypaisa", "0343-5550413")], "phones": 5, "urls": ["parcel-tracking.top"], "n": 19, "from": 12, "texts": [
   "Aap ka parcel customs mein ruka hua hai. Clearance charges {fee} {wn} {w} par bhejein warna parcel wapis ho jayega. Call {n}",
   "Courier service: address ghalat hone ki wajah se delivery ruk gayi. Dobara delivery fee {fee} {w} ({wn}) par transfer karein. Rabta {n}",
   "Your parcel from UK is held by customs. Pay clearance charges Rs {fee} to {wn} {w} today. Contact {n}"]},
 "F": {"wallets": [("Easypaisa", "0347-5550421"), ("Easypaisa", "0341-5550422")], "phones": 4, "urls": ["asaan-qarza.info", "fori-loan.click"], "n": 17, "from": 5, "texts": [
   "Asaan qarza scheme: {amt} ka loan manzoor ho gaya hai. File processing fee {fee} {wn} {w} par bhejein. Call {n}",
   "Mubarak, aap ka personal loan {amt} approve hua. Insurance fee {fee} {w} ({wn}) par bhejein, raqam aaj hi milegi. Rabta {n}",
   "Loan app warning: qist jama nahi hui. Foran {fee} charges {wn} {w} par bhejein warna contacts ko message jayega. {n}"]},
 "G": {"wallets": [("JazzCash", "0307-5550431"), ("JazzCash", "0308-5550432")], "phones": 4, "urls": ["fbr-refund.live"], "n": 15, "from": 14, "texts": [
   "FBR: aap ka tax refund {amt} tayyar hai. Verification fee {fee} {wn} {w} par bhejein aur CNIC bataein. Call {n}",
   "E-challan notice: aap ki gaari ka jurmana baqi hai. Aaj hi {fee} charges {w} ({wn}) par jama karwaein warna license suspend hoga. {n}"]},
 "H": {"wallets": [("Easypaisa", "0344-5550441"), ("JazzCash", "0309-5550442")], "phones": 4, "urls": ["sim-verify.icu"], "n": 13, "from": 3, "texts": [
   "PTA warning: aap ki SIM ghair qanooni activity mein istemal hui. Officer se baat karein {n}. Case khatam karne ki fee {fee} {wn} {w} par bhejein",
   "NADRA office: aap ka CNIC block hone wala hai. Biometric update ki fee {fee} {w} ({wn}) par bhejein. Call {n}"]},
 "I": {"wallets": [("JazzCash", "0306-5550451"), ("Easypaisa", "0342-5550452")], "phones": 3, "urls": ["umrah-package.shop"], "n": 11, "from": 16, "texts": [
   "Sasta Umrah package sirf {amt} mein. Seat pakki karne ke liye booking fee {fee} {wn} {w} par bhejein. Rabta {n}",
   "Hajj quota 2027: aap ka naam nikla hai. Registration fee {fee} {w} ({wn}) par jama karwaein. Call {n}"]},
 "J": {"wallets": [("Easypaisa", "0349-5550461")], "phones": 6, "urls": [], "n": 9, "from": 20, "texts": [
   "Abbu main musibat mein hoon, ye mera naya number hai. Hospital ki fee {fee} {wn} {w} par bhej dein, baad mein baat karta hoon. {n}",
   "Bhai accident ho gaya hai, doctor fee {fee} maang raha hai. Foran {wn} {w} par bhejein. {n}"]},
 "K": {"wallets": [("JazzCash", "0303-5550471"), ("JazzCash", "0301-5550472")], "phones": 4, "urls": ["jazz-inaam-claim.online"], "n": 12, "from": 10, "texts": A[:3]},
 "L": {"wallets": [("Easypaisa", "0348-5550481"), ("JazzCash", "0300-5550482")], "phones_of": "E", "urls": ["crypto-double.vip"], "n": 10, "from": 18, "texts": [
   "Crypto investment: {amt} lagayein aur 7 din mein double paayein. Account opening fee {fee} {wn} {w} par bhejein. Call {n}",
   "Trading group join karein, rozana profit guaranteed. Membership fee {fee} {w} ({wn}) par transfer karein. WhatsApp {n}"]},
 "M": {"wallets": [("JazzCash", "0302-5550491")], "phones": 2, "urls": [], "n": 4, "from": 34, "texts": [
   "WhatsApp office se bol rahe hain, aap ka account hack hua hai aur suspend ho raha hai. Recovery fee {fee} {wn} {w} par bhejein. Call {n}"]},
}
LONE = [
 "Bank officer bol raha hoon, aap ka card band ho raha hai. Verification fee {fee} {wn} {w} par bhejein. Call {n}",
 "Aap ka BISP payment {amt} manzoor hua. Fee {fee} {wn} {w} par bhejein. Rabta {n}",
 "Plot ki balloting mein aap ka number nikla hai. Token fee {fee} {w} ({wn}) par bhejein. {n}",
 "Scholarship manzoor ho gayi hai. Admission fee {fee} {wn} {w} par jama karwaein. Call {n}",
 "Bijli ka meter kat jayega. Baqaya charges {fee} {wn} {w} par bhejein. Rabta {n}",
 "Purani gaari bohat sasti, token fee {fee} {w} ({wn}) par bhejein. Call {n}",
 "Visa lag gaya hai. Embassy fee {fee} {wn} {w} par bhejein. Contact {n}",
]
_g = random.Random(23)
_serial = iter(range(500, 1000))
def _num(): return f"03{_g.choice('0134')}{_g.randint(0, 9)}-555{next(_serial):04d}"
def _report(texts, wallets, phones, urls, label, first):
    day = datetime.date(2026, 11, 1) + datetime.timedelta(days=_g.randint(first, 39))
    wn, w = _g.choice(wallets)
    text = _g.choice(texts).format(amt=_g.choice(["50,000", "1 lakh", "25,000", "75,000"]), fee=_g.choice(["2000", "1500", "3000", "2500"]), wn=wn, w=w, n=_g.choice(phones))
    if urls and _g.random() < 0.6: text += " Link: https://" + _g.choice(urls) + "/claim"
    return {"id": f"R{len(rep) + 1:03d}", "text": text, "source": _g.choice(["sms", "whatsapp", "call_transcript"]), "date": str(day), "_truth": label}
_phones = {}
for name, g in GANGS.items():
    _phones[name] = [_num() for _ in range(g["phones"])] if "phones" in g else _phones[g["phones_of"]][:2] + [_num(), _num()]
    for _ in range(g["n"]):
        rep.append(_report(g["texts"], g["wallets"], _phones[name], g["urls"], name, g["from"]))
for _ in range(45):
    rep.append(_report(LONE, [(_g.choice(["JazzCash", "Easypaisa"]), _num())], [_num()], [], "noise", 0))

def _clean(ws): return [w.replace("-", "") for _, w in ws]
truth = {"A": _clean(WALLETS_AB), "B": _clean(WALLETS_AB), "C": _clean(WALLETS_C), **{k: _clean(g["wallets"]) for k, g in GANGS.items()}}
json.dump(truth, open("data/ground_truth.json", "w"), indent=1)
for r in rep: r["text"] = extract.defang_links(r["text"])   # banawati links bhi be-kaar rakho
json.dump(rep, open("data/reports.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(rep), "reports -> data/reports.json")
