"""Public defense: koi message paste karo -> kya ye known scam hai? (Roman Urdu jawab)"""
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import extract, analyze

def load():
    reps = json.load(open("data/extracted.json", encoding="utf-8"))
    ana = json.load(open("data/analysis.json"))
    return reps, ana

def check(text):
    reps, ana = load()
    e = extract.extract_rules(text)
    known_w = {w["number"] for r in reps for w in r["wallets"]}
    known_p = {p for r in reps for p in r["phones"]}
    known_u = {u for r in reps for u in r.get("urls", [])}
    hit_u = [u for u in e.get("urls", []) if u in known_u]
    hit_w = [w["number"] for w in e["wallets"] if w["number"] in known_w]
    hit_p = [p for p in e["phones"] if p in known_p]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    X = vec.fit_transform([analyze.clean(r["text"]) for r in reps] + [analyze.clean(text)])
    sims = cosine_similarity(X[-1], X[:-1])[0]
    best = int(sims.argmax()); score = float(sims[best])
    similar = int((sims > 0.45).sum())
    ring = next((r for r in ana["rings"] if set(r["wallets"]) & set(hit_w) or set(r.get("urls", [])) & set(hit_u)), None)
    is_scam = bool(hit_w or hit_p or hit_u or score > 0.6 or (e["asks"] and set(e["asks"]) & {"OTP", "PIN", "CNIC"}))
    if is_scam:
        msg = f"Yeh scam hai. Yeh message {similar + 1} baar report ho chuka hai." if similar else \
              "Yeh scam lag raha hai (OTP/PIN/CNIC ya fee maangi ja rahi hai)."
        if ring: msg += f" Yeh {ring['ring_id']} se juda hai ({len(ring['wallets'])} wallets)."
        msg += " Apna OTP, PIN ya CNIC kisi ko na dein."
    else:
        msg = "Is message mein koi known scam pattern nahi mila, lekin ehtiyat karein."
    return {"is_scam": is_scam, "reply": msg, "similarity": round(score, 2), "similar_reports": similar,
            "wallet_hits": [extract.mask(w) for w in hit_w], "phone_hits": [extract.mask(p) for p in hit_p], "url_hits": [extract.defang(u) for u in hit_u],
            "ring": ring["ring_id"] if ring else None, "extracted": e}

if __name__ == "__main__":
    print(check("Mubarak ho! Aap ka JazzCash lucky draw mein 50,000 ka inaam nikla hai. Fee 2000 Easypaisa 0345-5550102 par bhejein. Call 0399-5550999")["reply"])
    print(check("Assalam o alaikum, kal milte hain.")["reply"])
