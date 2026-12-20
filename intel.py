"""BEHROOPIA intelligence layer (GUI ke naye pages is se chalte hain; sab functions akele bhi test ho sakte hain).
PIRs, Strategic/Operational/Tactical reports, IOC table, early warnings, analyst feedback, pipeline runner, requirements checklist."""
import collections
import contextlib
import datetime
import hashlib
import importlib.util
import io
import json
import os
import shutil

import pandas as pd

import extract
import wallet_intel

FB_PATH = "data/feedback.json"
STATUSES = ["Confirmed lead", "False positive", "Needs more data"]


# ---------------------------------------------------------------- data
def load():
    with open("data/analysis.json", encoding="utf-8") as f:
        ana = json.load(f)
    with open("data/extracted.json", encoding="utf-8") as f:
        reps = json.load(f)
    return ana, reps


def real(reps):
    return [r for r in reps if r.get("truth") != "public"]


def masked_text(t):
    return extract.PHONE.sub(lambda m: extract.mask(extract.norm(m.group())), extract.ascii_digits(str(t or "")))


def _d(s):
    return datetime.date.fromisoformat(s)


# ---------------------------------------------------------------- IOC table (Pyramid of Pain ke saath)
PAIN = {
    "wallet": "Hard (cash-out account badalna mushkil)",
    "url": "Annoying (naya domain lena parta hai)",
    "phone": "Trivial (nayi SIM)",
}


def _ring_strength_label(ring):
    if not ring:
        return "Unlinked"
    return ring.get("evidence_strength") or "Moderate"


def ioc_table(ana=None, reps=None):
    if ana is None:
        ana, reps = load()
    camp_of = {rid: c["id"] for c in ana.get("campaigns", []) for rid in c.get("report_ids", [])}
    ring_of = {("wallet", w): x["ring_id"] for x in ana.get("rings", []) for w in x.get("wallets", [])}
    ring_of.update({("phone", p): x["ring_id"] for x in ana.get("rings", []) for p in x.get("phones", [])})
    ring_of.update({("url", u): x["ring_id"] for x in ana.get("rings", []) for u in x.get("urls", [])})
    ring_by_id = {x["ring_id"]: x for x in ana.get("rings", [])}

    acc = {}

    def add(kind, val, prov, r):
        d = acc.setdefault((kind, val), {"provider": prov, "rep": set(), "camp": set(), "dates": []})
        d["rep"].add(r["id"])
        if r["id"] in camp_of:
            d["camp"].add(camp_of[r["id"]])
        if r.get("date"):
            d["dates"].append(r["date"])

    for r in real(reps):
        for w in r.get("wallets") or []:
            if w.get("number"):
                add("wallet", w["number"], w.get("provider"), r)
        for p in r.get("phones") or []:
            if p:
                add("phone", p, None, r)
        for u in r.get("urls") or []:
            if u:
                add("url", u, None, r)

    rows = []
    for (kind, val), d in acc.items():
        n, nc = len(d["rep"]), len(d["camp"])
        ring_id = ring_of.get((kind, val))
        ring_obj = ring_by_id.get(ring_id)
        if ring_obj:
            ev_strength = _ring_strength_label(ring_obj)
            if kind == "phone" and ev_strength == "Strong":
                ev_strength = "Weak (phone only)"
        else:
            ev_strength = "Moderate" if n >= 3 else ("Weak" if n == 2 else "Single report")
        rows.append({
            "Type": kind,
            "Indicator": extract.defang(val) if kind == "url" else extract.mask(val),
            "Provider": d["provider"] or "",
            "Reports": n,
            "Campaigns": nc,
            "Ring": ring_id or "-",
            "First seen": min(d["dates"]) if d["dates"] else "-",
            "Last seen": max(d["dates"]) if d["dates"] else "-",
            "Risk": wallet_intel.risk_level(n, nc),
            "Evidence Strength": ev_strength,
            "Pyramid of Pain": PAIN[kind],
            "TLP": "AMBER",
            "_raw": val,
        })
    df = pd.DataFrame(rows)
    return df.sort_values(["Reports", "Campaigns"], ascending=False).reset_index(drop=True) if len(df) else df


def evidence(kind, raw, reps, limit=8):
    out = []
    for r in real(reps):
        hit = (
            (kind == "wallet" and raw in {w.get("number") for w in (r.get("wallets") or [])})
            or (kind == "phone" and raw in (r.get("phones") or []))
            or (kind == "url" and raw in (r.get("urls") or []))
        )
        if hit:
            out.append({
                "id": r["id"],
                "date": r.get("date", ""),
                "source": r.get("source", ""),
                "message (masked)": masked_text(r.get("text", ""))[:220],
            })
    return out[:limit]


# ---------------------------------------------------------------- PIRs
def pirs(ana=None, reps=None):
    if ana is None:
        ana, reps = load()
    rs = real(reps)
    ioc = ioc_table(ana, reps)
    out = []
    if len(ioc):
        w = ioc[ioc.Type == "wallet"].sort_values(["Campaigns", "Reports"], ascending=False)
        if len(w):
            t = w.iloc[0]
            out.append({
                "id": "PIR-1",
                "question": "Kaun se wallets sab se zyada scam campaigns se paisa lete hain?",
                "answer": f"{t['Indicator']} ({t['Provider']}) {t['Campaigns']} campaigns aur {t['Reports']} reports mein aaya; ye mule wallet ka sab se bara lead hai.",
                "df": w[["Indicator", "Provider", "Campaigns", "Reports", "Ring", "Evidence Strength"]].head(8),
                "x": "Indicator",
                "y": "Reports",
            })
    org = collections.Counter(o for r in rs for o in (r.get("orgs") or []))
    if org:
        o, n = org.most_common(1)[0]
        out.append({
            "id": "PIR-2",
            "question": "Scammers sab se zyada kis ka naam istemal karte hain?",
            "answer": f"{o} ka naam {n} reports mein istemal hua ({round(100*n/max(len(rs), 1))}% reports).",
            "df": pd.DataFrame(org.most_common(8), columns=["Organisation", "Reports"]),
            "x": "Organisation",
            "y": "Reports",
        })
    tr = collections.Counter(t for r in rs for t in (r.get("tricks") or []))
    if tr:
        t, n = tr.most_common(1)[0]
        out.append({
            "id": "PIR-3",
            "question": "Kaun si tricks (Trust-building) sab se aam hain?",
            "answer": f"'{t.replace('_', ' ')}' sab se aam hai ({n} reports).",
            "df": pd.DataFrame([(k.replace("_", " "), v) for k, v in tr.most_common(8)], columns=["Trick", "Reports"]),
            "x": "Trick",
            "y": "Reports",
        })
    if len(ioc):
        ph, wl = ioc[ioc.Type == "phone"], ioc[ioc.Type == "wallet"]
        if len(ph) and len(wl):
            out.append({
                "id": "PIR-4",
                "question": "Scammers kaun si cheez dobara istemal karte hain: phone number ya wallet?",
                "answer": f"Ek wallet ke ausat {wl.Reports.mean():.1f} reports hain jabke ek phone ke {ph.Reports.mean():.1f}. Wallet zyada dohraya jata hai, isliye wahan block asar karta hai.",
                "df": pd.DataFrame(
                    [("Wallet", len(wl), round(wl.Reports.mean(), 2)), ("Phone", len(ph), round(ph.Reports.mean(), 2))],
                    columns=["Indicator type", "Unique", "Avg reports per indicator"],
                ),
                "x": "Indicator type",
                "y": "Avg reports per indicator",
            })
    days = collections.Counter(r["date"] for r in rs if r.get("date"))
    if days:
        d, n = days.most_common(1)[0]
        out.append({
            "id": "PIR-5",
            "question": "Scam reports kab barhte hain?",
            "answer": f"Sab se zyada reports {d} ko ({n}).",
            "df": pd.DataFrame(sorted(days.items()), columns=["Date", "Reports"]),
            "x": "Date",
            "y": "Reports",
            "kind": "line",
        })
    dom = collections.Counter(extract.defang(u) for r in rs for u in (r.get("urls") or []))
    if dom:
        out.append({
            "id": "PIR-6",
            "question": "Phishing links kaun se domains par hain?",
            "answer": f"{len(dom)} alag links mile; sab se zyada: {dom.most_common(1)[0][0]}.",
            "df": pd.DataFrame(dom.most_common(8), columns=["Link (defanged)", "Reports"]),
            "x": "Link (defanged)",
            "y": "Reports",
        })
    return out


# ---------------------------------------------------------------- early warning (naye/barhte scripts)
def early_warnings(ana=None, reps=None, days=7):
    if ana is None:
        ana, reps = load()
    by = {r["id"]: r for r in reps}
    rs = real(reps)
    if not rs:
        return []
    end = max(_d(r["date"]) for r in rs if r.get("date"))
    rows = []
    for c in ana.get("campaigns", []):
        ds = [_d(by[i]["date"]) for i in c.get("report_ids", []) if i in by and by[i].get("truth") != "public" and by[i].get("date")]
        if not ds:
            continue
        recent = sum(1 for d in ds if (end - d).days < days)
        prev = sum(1 for d in ds if days <= (end - d).days < 2 * days)
        first = min(ds)
        flag = None
        if (end - first).days < days and len(ds) >= 2:
            flag = "NAYA script"
        elif recent >= 3 and recent >= 1.5 * max(prev, 1):
            flag = "BARH raha hai"
        if flag:
            rows.append({
                "Alert": flag,
                "Campaign": c["name"],
                "Reports (total)": len(ds),
                f"Aakhri {days} din": recent,
                f"Pichle {days} din": prev,
                "Pehli dafa": str(first),
            })
    return rows


# ---------------------------------------------------------------- reports (Strategic / Operational / Tactical)
def _hdr(title, tlp, audience):
    return (
        f"# {title}\n**TLP:{tlp}** | Tayyar: {datetime.date.today()} | Audience: {audience}\n\n"
        "> Investigative leads only: transparent evidence-strength ratings indicate operational overlap, "
        "not proof of criminal guilt or ownership. Data zyada tar synthetic hai.\n\n"
    )


def strategic_md(tlp="AMBER"):
    import simulate
    ana, reps = load()
    rs = real(reps)
    sim = simulate.run(verbose=False)
    ds = sorted(r["date"] for r in rs if r.get("date"))
    org = collections.Counter(o for r in rs for o in (r.get("orgs") or [])).most_common(3)
    tr = collections.Counter(t.replace("_", " ") for r in rs for t in (r.get("tricks") or [])).most_common(3)
    strong = [x for x in ana.get("rings", []) if x.get("reports", 0) >= 3]
    end = _d(ds[-1]) if ds else datetime.date.today()
    rec = sum(1 for d in ds if (end - _d(d)).days < 7)
    prev = sum(1 for d in ds if 7 <= (end - _d(d)).days < 14)
    s = _hdr("Strategic Threat Brief: Pakistan phone/wallet scams", tlp, "Managers, regulators (PTA/SBP/NCCIA)")
    s += "## Key judgments\n"
    span = f"{ds[0]} se {ds[-1]}" if ds else "n/a"
    s += f"1. {len(rs)} reports ({span}) {len(ana.get('campaigns', []))} campaigns mein bant-te hain; {len(strong)} rings mein shared-wallet/URL ka saboot milta hai.\n"
    s += "2. Sab se zyada naam: " + ", ".join(f"{o} ({n})" for o, n in org) + ". Sab se aam tricks: " + ", ".join(f"{t} ({n})" for t, n in tr) + ".\n"
    s += f"3. **Wallet hi asal choke point hai:** top-3 wallets {sim['top3_wallets_cover_pct']}% reports ka cash-out rokte hain jabke top-3 phones sirf {sim['top3_phones_cover_pct']}%. 90% ke liye {sim['wallets_needed_for_90pct']} wallets, lekin {sim['phones_needed_for_90pct']} phones chahiye.\n"
    s += f"4. Rujhan: aakhri 7 din {rec} reports, pichle 7 din {prev}.\n\n## Policy-level recommendations\n"
    s += "- Wallet operators (JazzCash/Easypaisa) ke saath mule-wallet freeze ka tez process, phone block ke bajaye.\n- Indicators STIX 2.1 mein share karein taake bank/telco/NCCIA ek hi format mein lein.\n- Awam ke liye top scripts par awareness (OTP/PIN kabhi share na karein).\n\n"
    s += "## Evidence strength aur hadein\n- Evaluation synthetic aur public datasets par hai; asli duniya mein dobara naapna zaroori hai.\n- Numbers aksar kisi aur ke naam par register hote hain: rings leads hain, kisi ko mujrim na samjhein.\n"
    return s


def operational_md(tlp="AMBER"):
    ana, reps = load()
    by = {r["id"]: r for r in reps}
    s = _hdr("Operational Report: active campaigns aur rings", tlp, "SOC / fraud analysts, wallet companies")
    for x in sorted(ana.get("rings", []), key=lambda r: -r.get("reports", 0)):
        if x.get("reports", 0) < 3:
            continue
        rids = x.get("report_ids") or [i for c in ana["campaigns"] if c["id"] in x["campaigns"] for i in c["report_ids"]]
        ds = sorted(by[i]["date"] for i in rids if i in by and by[i].get("date"))
        span = f"{ds[0]} se {ds[-1]}" if ds else "-"
        strength = x.get("evidence_strength", "Moderate")
        ev_score = x.get("evidence_score", "-")
        s += f"## {x['ring_id']} (Evidence: {strength}, score {ev_score})\n"
        s += f"- Independent reports: {x['reports']} | Campaigns: {len(x['campaigns'])} | Wallets: {len(x['wallets'])} | Links: {len(x.get('urls', []))} | Contact phones: {len(x['phones'])}\n"
        s += f"- Active: {span}\n- Kill-chain: " + " > ".join(f"{t} ({', '.join(i['id'] for i in v)})" for t, v in x.get("ttps", {}).items()) + "\n"
        s += f"- Capability: {', '.join(x['diamond']['capability'])}\n"
        for exp in x.get("evidence_explanations", [])[:4]:
            s += f"  - {exp}\n"
        s += "- **Action:** wallets freeze review (lead verification), links takedown, scripts par SMS-filter rule.\n\n"
    ew = early_warnings(ana, reps)
    s += "## Early warnings (naye/barhte scripts)\n" + ("\n".join(f"- {e['Alert']}: {e['Campaign']} ({e['Reports (total)']} reports)" for e in ew) if ew else "- Is waqt koi naya alert nahi.") + "\n"
    return s


def tactical_md(tlp="AMBER", full_numbers=False):
    ana, reps = load()
    ioc = ioc_table(ana, reps)
    s = _hdr("Tactical Report: IOC list (blocklist ke liye)", tlp, "Wallet companies, telcos, NCCIA (sirf is TLP ke mutabiq share karein)")
    s += f"Numbers {'POORE (sirf authorized parties ko)' if full_numbers else 'MASKED'} hain.\n\n"
    s += "| Type | Indicator | Provider | Reports | Ring | Evidence Strength | Risk |\n|---|---|---|---|---|---|---|\n"
    if len(ioc):
        for _, r in ioc[ioc.Reports >= 2].head(40).iterrows():
            ind = r["_raw"] if full_numbers and r["Type"] != "url" else r["Indicator"]
            s += f"| {r['Type']} | {ind} | {r['Provider']} | {r['Reports']} | {r['Ring']} | {r['Evidence Strength']} | {r['Risk']} |\n"
    rows = wallet_intel.block_priority()
    if rows:
        s += "\n## Block priority (pehle kaunsa wallet)\n" + "\n".join(
            f"{r['rank']}. {r['masked']} ({r['provider']}) > {r['new_reports_blocked']} naye reports band, cumulative {r['cumulative_pct']}%"
            for r in rows[:5]
        ) + "\n"
    return s


# ---------------------------------------------------------------- analyst feedback (lifecycle ka aakhri qadam)
def ring_key(r):
    return hashlib.sha1("|".join(sorted(r.get("wallets") or []) or sorted(r.get("campaigns") or [])).encode()).hexdigest()[:8]


def load_feedback():
    if not os.path.exists(FB_PATH):
        return {}
    with open(FB_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_feedback(ring, status, note):
    fb = load_feedback()
    fb[ring_key(ring)] = {
        "ring_id": ring["ring_id"],
        "status": status,
        "note": note,
        "date": str(datetime.date.today()),
    }
    os.makedirs("data", exist_ok=True)
    with open(FB_PATH, "w", encoding="utf-8") as f:
        json.dump(fb, f, ensure_ascii=False, indent=1)


def effective_evidence(ring):
    """Return transparent (effective_strength_label, review_source) combining model evidence and analyst feedback."""
    base = _ring_strength_label(ring)
    f = load_feedback().get(ring_key(ring))
    if not f:
        return base, "model evidence"
    return {
        "Confirmed lead": (base if base == "Strong" else "Strong (analyst verified)", "analyst confirmed lead"),
        "False positive": ("Dismissed (false positive)", "analyst: false positive"),
        "Needs more data": ("Needs more data", "analyst: needs more data"),
    }[f["status"]]


def effective_confidence(ring):
    """Backward-compatible helper returning transparent strength label and source."""
    return effective_evidence(ring)


# ---------------------------------------------------------------- pipeline (GUI se chalana)
def pipeline_status():
    ana, reps = load()
    n_sub = 0
    if os.path.exists("data/submitted.jsonl"):
        with open("data/submitted.jsonl", encoding="utf-8") as f:
            n_sub = sum(1 for l in f if l.strip())
    done = sum(1 for r in reps if r["id"].startswith("SUB"))
    mt = lambda p: datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%d %b %H:%M") if os.path.exists(p) else "-"
    return {
        "reports": len(reps),
        "sources": dict(collections.Counter(r["source"].split(":")[0] for r in reps)),
        "submitted": n_sub,
        "pending": max(0, n_sub - done),
        "campaigns": len(ana.get("campaigns", [])),
        "rings": len(ana.get("rings", [])),
        "stix": len([f for f in os.listdir("out") if f.endswith("_stix_bundle.json")]) if os.path.isdir("out") else 0,
        "last_run": mt("data/analysis.json"),
        "feedback": len(load_feedback()),
    }


def run_pipeline():
    import analyze
    import ingest
    import pseudonymize
    import stix_export

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        pseudonymize.run()
        ingest.run()
        extract.run()
        analyze.run()
        with open("data/analysis.json", encoding="utf-8") as f:
            a = json.load(f)
        for r in a["rings"]:
            if r["reports"] >= 3:
                stix_export.export(r)
        with open("report.py", encoding="utf-8") as f:
            exec(f.read(), {"__name__": "report"})
        rows = wallet_intel.block_priority()
        if rows:
            with open("out/block_priority_report.md", "w", encoding="utf-8") as f:
                f.write(wallet_intel.make_report(rows, min(5, len(rows))))
    return buf.getvalue().strip().splitlines()


# ---------------------------------------------------------------- requirements checklist (live)
def _has(mod):
    return importlib.util.find_spec(mod) is not None


def _ex(p):
    return os.path.exists(p)


def requirements():
    ana, reps = load()
    R = []

    def add(area, req, feat, status, note=""):
        R.append({"Area": area, "Requirement (PDF)": req, "Hamara feature": feat, "Status": status, "Note": note})

    tess = bool(shutil.which("tesseract")) or _ex(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    add("1 Collection", "Bot jo forwarded text lekar report banaye", "discord_bot.py (text-only) + bot.py + dashboard 'Report' button", "Done" if _ex("discord_bot.py") else "Todo", "Discord bot text-only hai with rate limiting, length check, pseudonymization, duplicate detection")
    add("1 Collection", "Screenshots OCR se (dashboard / standalone)", "ocr.py (Tesseract)", "Done" if tess else "Partial", "" if tess else "Is PC par Tesseract nahi mila (Discord bot text-only hai)")
    add("1 Collection", "Voice notes speech-to-text (standalone)", "voice.py (Whisper)", "Done" if _has("faster_whisper") else "Partial", "" if _has("faster_whisper") else "faster-whisper is Python par install nahi (Discord bot text-only hai)")
    add("1 Collection", "Phones se asli scam messages (SMS backup upload)", "dashboard 'Add Real Data' + import_sms.py", "Done" if _ex("import_sms.py") else "Todo", "Naya data purane ke upar jurta hai, dataset barhta rehta hai")
    add("1 Collection", "Public posts / official advisories", "collector.py + data/advisories", "Done" if _ex("collector.py") else "Todo", f"{len([f for f in os.listdir('data/advisories')]) if _ex('data/advisories') else 0} advisory file(s)")
    smp = extract.extract_rules("Fee 2000 Easypaisa 0345-5550102 par bhejein. Call 0399-5550999. JazzCash OTP bataein http://claim-prize.xyz")
    add("2 AI processing", "Urdu/Roman Urdu/English se numbers, wallets, links, org, kya maanga", "extract.py (rules; Urdu digits, +92 formats)", "Done" if smp["wallets"] and smp["orgs"] and smp["asks"] else "Partial", "LLM mode ON" if os.getenv("ANTHROPIC_API_KEY") else "Rules mode (LLM optional: ANTHROPIC_API_KEY)")
    add("3 Analysis", "Milte julte scripts ko campaigns mein jorna", "analyze.py (TF-IDF clustering)", "Done" if ana["campaigns"] else "Todo", f"{len(ana['campaigns'])} campaigns")
    add("3 Analysis", "Fraud-ring graph, evidence-weighted links", "analyze.py (networkx) + graph_viz.py + neo4j_load.py", "Done" if ana["rings"] else "Todo", f"{len(ana['rings'])} rings with transparent evidence strength")
    with open("ttp_matrix.json", encoding="utf-8") as f:
        ttp = json.load(f)
    add("3 Analysis", "Pakistan Scam TTP Matrix (F3 extension)", "ttp_matrix.json", "Done" if len(ttp["tactics"]) >= 5 else "Partial", f"{len(ttp['tactics'])} tactics, {sum(len(t['techniques']) for t in ttp['tactics'])} techniques")
    add("3 Analysis", "Diamond Model har campaign/ring ke liye", "ring['diamond']", "Done" if all("diamond" in r for r in ana["rings"]) else "Partial")
    bund = [f for f in os.listdir("out") if f.endswith("_stix_bundle.json")] if _ex("out") else []
    txt = open(f"out/{bund[0]}", encoding="utf-8").read() if bund else ""
    add("4 Sharing", "STIX 2.1 + custom objects (phone number, wallet account)", "stix_export.py", "Done" if "x-mobile-wallet-account" in txt and "x-phone-number" in txt else "Todo", f"{len(bund)} bundle(s)")
    add("4 Sharing", "TLP labels aur evidence tiers", "marking-definition + ordinal STIX confidence", "Done" if "tlp" in txt.lower() else "Todo")
    add("4 Sharing", "OpenCTI mein import", "opencti_import.py", "Partial", "Script tayar; OpenCTI install karke chalana baaqi")
    add("4 Sharing", "TAXII sharing server", "-", "Todo", "Abhi nahi: STIX bundles download/import se share hote hain")
    import checker
    t = checker.check("Aap ka Easypaisa account block hone wala hai. Apna OTP aur PIN bataein. Fee 2000 Easypaisa 0333-5550201 par bhejein.")
    add("5 Defense", "Roman Urdu mein jawab: known scam hai ya nahi", "checker.py + scam_score.py", "Done" if t["is_scam"] else "Partial", "Jawab wajah ke saath")
    add("5 Defense", "Naye scripts par early warning", "intel.early_warnings", "Done")
    add("5 Defense", "Banks/telcos/authorities ke liye reports", "Intel Reports + Block Priority + weekly_report", "Done" if _ex("out/weekly_report.md") else "Partial")
    for c, p in (("Intelligence lifecycle (6 stages)", "Command Center"), ("PIRs", "PIRs page"), ("IOCs", "IOC Explorer"), ("Pyramid of Pain", "Impact + IOC Explorer"), ("Strategic/Operational/Tactical intel", "Intel Reports"), ("Feedback stage", "Analyst Workbench")):
        add("CTI concepts", c, p, "Done")
    add("Ethics", "Numbers masked, rings = leads", "Sab pages par masking, transparent evidence strength", "Done")
    add("Ethics", "Scammers se baat nahi, consent, naam save nahi", "Discord bot pseudonymizes before saving; zero user IDs stored", "Done", "Policy; code user ID save nahi karta")
    add("Evaluation", "Naapna: ground truth + scale + public datasets", "Evaluation page + pytest suite", "Done" if _ex("out/dataset_eval.json") and _ex("out/scale_results.json") else "Partial")
    nreal = len(json.load(open("data/real_reports.json", encoding="utf-8"))) if _ex("data/real_reports.json") else 0
    add("Evaluation", "Asli (ijazat wale) messages par test", "pseudonymize.py + data/real_raw.txt", "Done" if nreal >= 15 else "Partial" if nreal else "Todo", f"{nreal} asli messages" if nreal else "data/real_raw.txt mein 15-20 messages daalein")
    return R
