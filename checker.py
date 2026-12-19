"""Public defense: koi message paste karo -> kya ye known scam hai? (Roman Urdu jawab)"""
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import analyze
import extract
import pseudonymize
import scam_score


def load():
    with open("data/extracted.json", encoding="utf-8") as f:
        reps = json.load(f)
    with open("data/analysis.json", encoding="utf-8") as f:
        ana = json.load(f)
    return reps, ana


def check(text):
    reps, ana = load()
    e = extract.extract_rules(text)
    known_w = {w["number"] for r in reps for w in (r.get("wallets") or []) if w.get("number")}
    known_p = {p for r in reps for p in (r.get("phones") or []) if p}
    known_u = {u for r in reps for u in (r.get("urls") or []) if u}
    hit_u = [u for u in e.get("urls", []) if u in known_u]
    saved_id = lambda n, known: n if n in known else extract.norm(pseudonymize.fake(n))
    hit_w = [saved_id(w["number"], known_w) for w in e["wallets"] if saved_id(w["number"], known_w) in known_w]
    hit_w += [saved_id(p, known_w) for p in e["phones"] if saved_id(p, known_w) in known_w]
    hit_w = list(dict.fromkeys(hit_w))
    hit_p = [saved_id(p, known_p) for p in e["phones"] if saved_id(p, known_p) in known_p and saved_id(p, known_w) not in known_w]

    score = 0.0
    similar = 0
    if reps:
        try:
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
            X = vec.fit_transform([analyze.clean(r.get("text", "")) for r in reps] + [analyze.clean(text)])
            sims = cosine_similarity(X[-1], X[:-1])[0]
            best = int(sims.argmax())
            score = float(sims[best])
            similar = int((sims > 0.45).sum())
        except ValueError:
            score, similar = 0.0, 0

    ring = next(
        (
            r for r in ana.get("rings", [])
            if set(r.get("wallets", [])) & set(hit_w) or set(r.get("urls", [])) & set(hit_u)
        ),
        None,
    )
    sc, reasons = scam_score.score(text)
    is_scam = bool(hit_w or hit_p or hit_u or score > 0.6 or sc >= scam_score.THRESH)

    ring_strength = ring.get("evidence_strength") if ring else None
    ring_score = ring.get("evidence_score") if ring else None
    if is_scam:
        msg = (
            f"Yeh scam hai. Yeh message {similar + 1} baar report ho chuka hai."
            if similar
            else "Yeh scam lag raha hai" + (": " + ", ".join(reasons[:3]) if reasons else ".")
        )
        if ring:
            strength_txt = f", evidence: {ring_strength}" if ring_strength else ""
            msg += f" Yeh {ring['ring_id']} se juda hai ({len(ring.get('wallets', []))} wallets{strength_txt}; investigative lead only)."
        msg += " Apna OTP, PIN ya CNIC kisi ko na dein."
    else:
        msg = "Is message mein koi known scam pattern nahi mila, lekin ehtiyat karein."

    return {
        "is_scam": is_scam,
        "reply": msg,
        "similarity": round(score, 2),
        "similar_reports": similar,
        "wallet_hits": [extract.mask(w) for w in hit_w],
        "phone_hits": [extract.mask(p) for p in hit_p],
        "url_hits": [extract.defang(u) for u in hit_u],
        "ring": ring["ring_id"] if ring else None,
        "ring_evidence_strength": ring_strength,
        "ring_evidence_score": ring_score,
        "extracted": e,
        "score": sc,
        "reasons": reasons,
    }


if __name__ == "__main__":
    print(check("Mubarak ho! Aap ka JazzCash lucky draw mein 50,000 ka inaam nikla hai. Fee 2000 Easypaisa 0345-5550102 par bhejein. Call 0399-5550999")["reply"])
    print(check("Assalam o alaikum, kal milte hain.")["reply"])
