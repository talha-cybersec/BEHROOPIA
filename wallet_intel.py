"""Wallet Check (citizen) aur Block Priority (wallet company / analyst).
Dono ek hi data se chalte hain: data/extracted.json + data/analysis.json.
Zaroori: "koi record nahi" ka matlab "safe" NAHI hai, sirf "hamare data mein nahi".
Chalane ke liye:  python wallet_intel.py   (block priority report out/ mein banata hai)"""
import json, collections, os
import extract
import pseudonymize


def _load():
    reps = json.load(open("data/extracted.json", encoding="utf-8"))
    ana = json.load(open("data/analysis.json", encoding="utf-8"))
    return [r for r in reps if r["truth"] != "public"], ana


def risk_level(n_reports, n_campaigns):
    if n_reports >= 5 or n_campaigns >= 2: return "high"
    if n_reports >= 2: return "medium"
    if n_reports == 1: return "low"
    return "unknown"


def lookup(raw):
    """Ek number (kisi bhi format mein) -> uska record. Pehle wallet ki tarah, phir contact phone ki tarah dhoondta hai."""
    n = extract.norm(raw)
    if len(n) != 11 or not n.startswith("03"):
        return {"valid": False, "reply": "Number sahi format mein likhein, jaise 0345-5550102 ya +92 345 5550102."}
    typed = n
    reps, ana = _load()
    known = {w["number"] for r in reps for w in r["wallets"]} | {p for r in reps for p in r["phones"]}
    if n not in known:
        n = extract.norm(pseudonymize.fake(n))
    as_wallet = [r for r in reps if n in {w["number"] for w in r["wallets"]}]
    as_phone = [r for r in reps if n in r["phones"]]
    hits = as_wallet or as_phone
    role = "wallet" if as_wallet else ("contact_phone" if as_phone else None)
    ring = next((x for x in ana["rings"] if n in x["wallets"]), None) if as_wallet else \
           next((x for x in ana["rings"] if n in x["phones"]), None)
    name_of_report = {rid: c["name"] for c in ana["campaigns"] for rid in c["report_ids"]}   # is number ki apni campaigns
    camp_names = sorted({name_of_report[r["id"]] for r in hits if r["id"] in name_of_report})
    dates = sorted(r["date"] for r in hits)
    tricks = collections.Counter(t for r in hits for t in r["tricks"])
    asks = collections.Counter(a for r in hits for a in r["asks"])
    urls = sorted({u for r in hits for u in r.get("urls", [])})
    prov = collections.Counter(w["provider"] for r in as_wallet for w in r["wallets"] if w["number"] == n and w["provider"] != "Unknown")
    level = risk_level(len(hits), len(camp_names) or 1) if hits else "unknown"
    if role == "contact_phone" and level == "high": level = "medium"   # phone badalte rehte hain: wallet se kam pukhta saboot
    return {"valid": True, "masked": extract.mask(typed), "role": role, "reports": len(hits), "risk": level,
            "ring": ring["ring_id"] if ring else None, "ring_wallets": len(ring["wallets"]) if ring else 0,
            "campaigns": camp_names, "first_seen": dates[0] if dates else None, "last_seen": dates[-1] if dates else None,
            "provider": prov.most_common(1)[0][0] if prov else None,
            "tricks": dict(tricks), "asks": dict(asks), "links": [extract.defang(u) for u in urls],
            "dates": dict(collections.Counter(dates))}


def block_priority():
    """Greedy set-cover: har qadam par wo wallet jo sab se zyada NAYI reports ka rasta band kare.
    Wallet company ko pehle kaunsa wallet freeze karna chahiye, saboot ke saath."""
    reps, ana = _load()
    wallet_reps = collections.defaultdict(set)
    for r in reps:
        for w in {w["number"] for w in r["wallets"]}: wallet_reps[w].add(r["id"])
    by_id = {r["id"]: r for r in reps}
    total = len({rid for s in wallet_reps.values() for rid in s}) or 1
    ring_of = {w: x["ring_id"] for x in ana["rings"] for w in x["wallets"]}
    covered, rows = set(), []
    while True:
        best = max(wallet_reps, key=lambda w: len(wallet_reps[w] - covered), default=None)
        if best is None or not wallet_reps[best] - covered: break
        new = wallet_reps[best] - covered; covered |= new
        rs = [by_id[i] for i in wallet_reps[best]]
        prov = collections.Counter(w["provider"] for r in rs for w in r["wallets"] if w["number"] == best and w["provider"] != "Unknown")
        links = sorted({u for r in rs for u in r.get("urls", [])})
        rows.append({"rank": len(rows) + 1, "wallet": best, "masked": extract.mask(best), "provider": prov.most_common(1)[0][0] if prov else "Unknown",
                     "ring": ring_of.get(best), "reports_total": len(wallet_reps[best]), "new_reports_blocked": len(new),
                     "cumulative_pct": round(100 * len(covered) / total, 1),
                     "first_seen": min(r["date"] for r in rs), "last_seen": max(r["date"] for r in rs),
                     "links": links, "evidence_report_ids": sorted(wallet_reps[best])[:10]})
    return rows


def takedown_links(rows):
    """Wallet ke saath jude phishing links: domain registrar / hosting ko report karne ki list."""
    seen = collections.OrderedDict()
    for r in rows:
        for u in r["links"]: seen.setdefault(u, []).append(r["masked"])
    return seen


def make_report(rows, top_n=5, full_numbers=False):
    """Markdown report. Default: numbers masked. full_numbers=True sirf us wallet company ko bhejne ke liye jo number par karwai kare."""
    show = lambda r: r["wallet"] if full_numbers else r["masked"]
    if not rows:
        return "# Wallet Block Priority Report\n\nData mein abhi koi wallet number nahi."
    out = ["# Wallet Block Priority Report", "",
           "**Status:** prototype, synthetic data par bana. Ye intelligence *lead* hai (evidence-strength ke saath), kisi ke gunah ka saboot nahi.",
           f"**Numbers:** {'POORE (sirf authorized wallet company ke liye)' if full_numbers else 'masked'}", "",
           f"Top {min(top_n, len(rows))} wallets block karne se {rows[min(top_n, len(rows)) - 1]['cumulative_pct']}% reports ka cash-out rasta band hota hai.", ""]
    by_prov = collections.defaultdict(list)
    for r in rows[:top_n]: by_prov[r["provider"]].append(r)
    for prov, rs in by_prov.items():
        out += [f"## {prov}", "", "| Priority | Wallet | Ring | Reports | Naye reports band | Cumulative | Pehli / aakhri baar |", "|---|---|---|---|---|---|---|"]
        for r in rs:
            out.append(f"| {r['rank']} | {show(r)} | {r['ring'] or '-'} | {r['reports_total']} | {r['new_reports_blocked']} | {r['cumulative_pct']}% | {r['first_seen']} / {r['last_seen']} |")
        out.append("")
    tl = takedown_links(rows[:top_n])
    if tl:
        out += ["## Phishing links (takedown ke liye, defanged)", ""]
        out += [f"- `{extract.defang(u)}` (wallets: {', '.join(ws)})" for u, ws in tl.items()]
        out.append("")
    out += ["## Saboot", "", "Har wallet ke saath jude report IDs:", ""]
    out += [f"- {show(r)}: {', '.join(r['evidence_report_ids'])}" for r in rows[:top_n]]
    out += ["", "## Hadein", "", "- Reports citizens ki di hui hain; evidence strength ring-level par hai (lead only).",
            "- Wallet ka asli malik ya paisay ka raasta sirf wallet company ke records se mumkin hai.",
            "- 'Record nahi' ka matlab 'safe' nahi."]
    return "\n".join(out)


if __name__ == "__main__":
    rows = block_priority()
    os.makedirs("out", exist_ok=True)
    open("out/block_priority_report.md", "w", encoding="utf-8").write(make_report(rows))
    for r in rows[:6]: print(r["rank"], r["masked"], r["provider"], r["ring"], r["new_reports_blocked"], f"{r['cumulative_pct']}%")
    print(lookup("+92 345 5550102"))
    print(lookup("0300 5550000"))
    print("out/block_priority_report.md bana")
