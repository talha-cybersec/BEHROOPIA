"""BEHROOPIA dashboard. Chalane ke liye:  python -m streamlit run app.py
"""
import os, io, json, datetime, tempfile, collections
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import checker, extract, wallet_intel, intel, graph_viz, pseudonymize, import_sms

st.set_page_config(page_title="BEHROOPIA", page_icon="🕵️", layout="wide")

RED, BLUE, GREY, GREEN = "#ff5d5d", "#4da3ff", "#8892a6", "#2ecc71"
st.markdown("""
<style>
.block-container{padding-top:1.4rem;max-width:1250px}
.kpi{background:#171c26;border:1px solid #262d3b;border-radius:14px;padding:16px 18px}
.kpi .v{font-size:2rem;font-weight:700;line-height:1.1}
.kpi .l{color:#8892a6;font-size:.85rem;margin-top:4px}
.verdict{border-radius:14px;padding:18px 22px;margin:10px 0;font-size:1.05rem;border:1px solid}
.v-bad{background:#2a1417;border-color:#ff5d5d}
.v-ok{background:#12261b;border-color:#2ecc71}
.chip{display:inline-block;padding:2px 10px;border-radius:99px;background:#262d3b;margin:2px 4px 2px 0;font-size:.8rem}
.small{color:#8892a6;font-size:.85rem}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load_data():
    ana = json.load(open("data/analysis.json", encoding="utf-8"))
    reps = json.load(open("data/extracted.json", encoding="utf-8"))
    ttp = json.load(open("ttp_matrix.json", encoding="utf-8"))
    return ana, reps, ttp

ana, reps, ttp = load_data()
camp_by_id = {c["id"]: c for c in ana["campaigns"]}
rep_by_id = {r["id"]: r for r in reps}


def kpi(col, value, label):
    col.markdown(f'<div class="kpi"><div class="v">{value}</div><div class="l">{label}</div></div>', unsafe_allow_html=True)


def wallet_counts():
    cnt = collections.Counter()
    for r in reps:
        if r["truth"] == "public": continue
        for w in {w["number"] for w in r["wallets"]}: cnt[w] += 1
    return cnt


# ---------------- sidebar ----------------
st.sidebar.markdown("## 🕵️ BEHROOPIA")
st.sidebar.caption("Pakistan Scam Network Unmasking")
page = st.sidebar.radio("Menu", ["Command Center", "Overview", "Scam Check", "Add Real Data", "Wallet Check", "Fraud Rings", "IOC Explorer", "PIRs", "Intel Reports", "Block Priority", "Impact", "TTP & STIX", "Analyst Workbench", "Evaluation", "Requirements"], label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption("Prototype. Data zyada tar synthetic hai. Rings = investigative leads (evidence strength ke saath), saboot nahi. Numbers masked.")

# ---------------- Overview ----------------
if page == "Overview":
    st.title("Overview")
    wc = wallet_counts()
    scam_reps = [r for r in reps if r["truth"] != "public"]
    n_urls = len({u for r in scam_reps for u in r.get("urls", [])})
    c = st.columns(5)
    kpi(c[0], len(reps), "Total reports"); kpi(c[1], len(ana["campaigns"]), "Campaigns (script groups)")
    kpi(c[2], len(ana["rings"]), "Fraud rings"); kpi(c[3], len(wc), "Mule wallets"); kpi(c[4], n_urls, "Phishing links")
    st.write("")
    l, r = st.columns(2)
    with l:
        st.subheader("Sabse zyada istemal hone wale wallets")
        df = pd.DataFrame([(extract.mask(w), n) for w, n in wc.most_common(8)], columns=["Wallet (masked)", "Reports"])
        fig = px.bar(df[::-1], x="Reports", y="Wallet (masked)", orientation="h", color_discrete_sequence=[RED])
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark")
        st.plotly_chart(fig, width="stretch")
    with r:
        st.subheader("Reports date ke hisaab se")
        d = collections.Counter(x["date"] for x in scam_reps)
        df = pd.DataFrame(sorted(d.items()), columns=["Date", "Reports"])
        fig = px.line(df, x="Date", y="Reports", markers=True, color_discrete_sequence=[BLUE])
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark")
        st.plotly_chart(fig, width="stretch")
    l, r = st.columns(2)
    with l:
        st.subheader("Rings ek nazar mein")
        df = pd.DataFrame([{
            "Ring": x["ring_id"],
            "Reports": x["reports"],
            "Campaigns": len(x["campaigns"]),
            "Wallets": len(x["wallets"]),
            "Links": len(x.get("urls", [])),
            "Phones": len(x["phones"]),
            "Evidence": f"{x.get('evidence_strength', 'Moderate')} ({x.get('evidence_score', '-')})",
        } for x in ana["rings"]])
        st.dataframe(df, hide_index=True, width="stretch")
    with r:
        st.subheader("Scam ki qismein")
        t = collections.Counter(tr for x in scam_reps for tr in x["tricks"])
        if t:
            fig = px.pie(names=list(t.keys()), values=list(t.values()), hole=0.55)
            fig.update_layout(height=260, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark")
            st.plotly_chart(fig, width="stretch")

    if os.path.exists("data/public_complaints.json"):
        pc = json.load(open("data/public_complaints.json", encoding="utf-8"))
        st.subheader("Asli public shikayatein (Pakistan)")
        st.caption(f"{', '.join(pc['sources'])} se jama ki gayi asli shikayatein ({pc['first']} se {pc['last']}). Ye call/SMS numbers ki shikayatein hain, in mein wallet numbers nahi, isliye ye fraud rings mein shamil nahi. Shikayat saboot nahi hoti.")
        c = st.columns(4)
        kpi(c[0], f"{pc['complaints']:,}", "Asli shikayatein"); kpi(c[1], pc["numbers"], "Alag numbers")
        kpi(c[2], pc["scam_complaints"], "Scam/fraud wali shikayatein"); kpi(c[3], pc["scam_numbers"], "Numbers jin par scam ki shikayat")
        st.write("")
        l, r = st.columns(2)
        with l:
            df = pd.DataFrame(pc["top_numbers"])
            fig = px.bar(df[::-1], x="scam_complaints", y="number", orientation="h", color_discrete_sequence=[RED], labels={"scam_complaints": "Scam shikayatein", "number": "Number (masked)"})
            fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark"); fig.update_yaxes(type="category")
            st.plotly_chart(fig, width="stretch")
        with r:
            df = pd.DataFrame(list(pc["scam_by_month"].items()), columns=["Month", "Scam shikayatein"])
            fig = px.bar(df, x="Month", y="Scam shikayatein", color_discrete_sequence=[BLUE])
            fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark")
            st.plotly_chart(fig, width="stretch")

# ---------------- Scam Check ----------------
elif page == "Scam Check":
    st.title("Scam Check")
    st.caption("Koi bhi shak wala message paste karein (Roman Urdu / Urdu / English) ya screenshot upload karein.")
    msg = st.text_area("Message", height=140, key="msg", placeholder="Mubarak ho! Aap ka JazzCash lucky draw mein inaam nikla hai...")
    img = st.file_uploader("Ya screenshot (OCR)", type=["png", "jpg", "jpeg"])
    c1, c2 = st.columns([1, 1])
    if c1.button("🔍 Check karein", type="primary"):
        text = msg
        if img is not None:
            try:
                import ocr
                with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as f:
                    f.write(img.getvalue()); p = f.name
                text = (text + "\n" + ocr.image_to_text(p)).strip()
                os.unlink(p)
                st.info("Screenshot se text: " + (text[:300] or "(khali)"))
            except Exception as e:
                st.warning(f"OCR nahi chala (Tesseract installed hai?): {e}")
        if text.strip():
            st.session_state["res"] = checker.check(text); st.session_state["res_text"] = text; st.session_state["reported"] = False
        else:
            st.warning("Pehle message likhein ya screenshot daalein.")
    res = st.session_state.get("res")
    if res:
        cls = "v-bad" if res["is_scam"] else "v-ok"
        icon = "🚨" if res["is_scam"] else "✅"
        st.markdown(f'<div class="verdict {cls}">{icon} {res["reply"]}</div>', unsafe_allow_html=True)
        if res.get("reasons"): st.markdown("**Wajah:** " + " · ".join(res["reasons"]) + f"  (score {res.get('score', 0)})")
        m = st.columns(4)
        kpi(m[0], f"{int(res['similarity']*100)}%", "Known script se milta-julta")
        kpi(m[1], res["similar_reports"], "Milte-julte reports")
        kpi(m[2], res["ring"] or "-", "Ring")
        kpi(m[3], len(res["wallet_hits"]) + len(res.get("url_hits", [])), "Known wallets/links mile")
        e = res["extracted"]
        st.write("")
        chips = "".join(f'<span class="chip">{x}</span>' for x in
                        [f"Org: {o}" for o in e.get("orgs", [])] + [f"Trick: {t}" for t in e.get("tricks", [])] +
                        [f"Maangta hai: {a}" for a in e.get("asks", [])] +
                        [f"Wallet: {extract.mask(w['number'])}" for w in e.get("wallets", [])] +
                        [f"Link: {extract.defang(u)}" for u in e.get("urls", [])])
        if chips: st.markdown(chips, unsafe_allow_html=True)
        st.write("")
        if not st.session_state.get("reported"):
            if st.button("📣 Is message ko report karein"):
                os.makedirs("data", exist_ok=True)
                pseudo = pseudonymize.pseudonymize_text(st.session_state["res_text"])
                with open("data/submitted.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({"text": pseudo, "date": str(datetime.date.today()), "source": "dashboard"}, ensure_ascii=False) + "\n")
                st.session_state["reported"] = True; st.rerun()
        else:
            st.success("Report save ho gayi (naam ya ID save nahi hoti).")
            if st.button("⚙️ Abhi graph mein shamil karein"):
                with st.spinner("Pipeline chal rahi hai (extraction, clustering, rings, STIX)..."): intel.run_pipeline()
                st.cache_data.clear(); st.success("Ho gaya. Command Center, Fraud Rings aur IOC Explorer mein dekhein.")
        with st.expander("Technical detail"):
            st.json({k: res[k] for k in ("similarity", "similar_reports", "wallet_hits", "url_hits", "phone_hits", "ring")})

# ---------------- Add Real Data ----------------
elif page == "Add Real Data":
    st.title("Add Real Data")
    st.caption("Doston ke phones se asli scam messages laayen. Har naya message purane data ke upar jurta hai: purana data kabhi nahi hat-ta, dataset barhta rehta hai.")
    real = pseudonymize.load()
    real_ids = {r["id"] for r in real}
    real_rings = [x for x in ana["rings"] if set(x.get("report_ids", [])) & real_ids]
    today = str(datetime.date.today())
    c = st.columns(4)
    kpi(c[0], len(real), "Asli reports (kul)")
    kpi(c[1], sum(1 for r in real if r.get("added") == today), "Aaj jure")
    kpi(c[2], sum(1 for r in real if extract.extract_rules(r["text"])["wallets"]), "Asli reports jin mein wallet hai")
    kpi(c[3], len(real_rings), "Rings jin mein asli reports")
    if st.session_state.get("add_result"):
        n_new, n_total, rings_before = st.session_state.pop("add_result")
        st.success(f"{n_new} naye asli reports jur gaye (kul {n_total}). Pipeline dobara chali: rings {rings_before} se {len(ana['rings'])}.")
    if real:
        grow = collections.Counter(r.get("added", "v1.0 data") for r in real)
        keys = sorted(grow, key=lambda k: (k != "v1.0 data", k))
        tot, rows = 0, []
        for k in keys:
            tot += grow[k]; rows.append({"Kab jure": k, "Asli reports (kul)": tot})
        fig = px.bar(pd.DataFrame(rows), x="Kab jure", y="Asli reports (kul)", color_discrete_sequence=[GREEN])
        fig.update_layout(height=230, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark"); fig.update_xaxes(type="category")
        st.plotly_chart(fig, width="stretch")
    with st.expander("Phone se SMS backup kaise banayein"):
        st.markdown("1. Android par **SMS Backup & Restore** (SyncTech) install karein.\n"
                    "2. **Keep this phone backed up** → sirf **Messages** on → phone mein save → **Back up now**.\n"
                    "3. Banne wali `.xml` file yahan upload karein. File sirf aap ke laptop par parhi jati hai, online nahi jati, aur save nahi hoti.")
    files = st.file_uploader("SMS backup (.xml) ya scam messages ki list (.txt)", type=["xml", "txt"], accept_multiple_files=True)
    all_senders = st.checkbox("Company names / short codes (OPTP, Ufone, 8558) wale messages bhi dekhein")
    st.caption("Sirf anjaan phone numbers (03xx/landline) se aaye scam jaise messages chune jate hain. Saved contacts, bank/wallet alerts, OTP aur aam chats chhor diye jate hain.")
    if files:
        have = {r["text"] for r in real}
        picked, seen = [], set()
        for f in files:
            if f.name.lower().endswith(".xml"):
                try:
                    found, checked = import_sms.from_xml(io.BytesIO(f.getvalue()), all_senders)
                except Exception:
                    st.error(f"{f.name} parhi nahi ja saki. Kya yeh SMS Backup & Restore ki .xml file hai?"); continue
            else:
                found, checked = import_sms.from_text(f.getvalue().decode("utf-8", "ignore"))
            st.caption(f"{f.name}: {checked} messages dekhe, {len(found)} scam jaise mile")
            for date, body in found:
                safe = pseudonymize.safe_text(body)
                if safe in seen: continue
                seen.add(safe)
                picked.append({"Shamil karein": safe not in have, "Date": date or "-", "Message (numbers masked)": import_sms.masked(body),
                               "Halat": "naya" if safe not in have else "pehle se project mein", "_body": body})
        if not picked:
            st.info("In files mein koi scam jaisa message nahi mila.")
        else:
            st.warning("Har message dekh lein: jo scam nahi, ya jis mein kisi ka naam ho, uska tick hata dein.")
            edited = st.data_editor(pd.DataFrame(picked).drop(columns=["_body"]), hide_index=True, width="stretch", key="add_editor",
                                    disabled=["Date", "Message (numbers masked)", "Halat"],
                                    column_config={"Shamil karein": st.column_config.CheckboxColumn(width="small"),
                                                   "Message (numbers masked)": st.column_config.TextColumn(width="large")})
            chosen = [(picked[i]["Date"] if picked[i]["Date"] != "-" else "", picked[i]["_body"]) for i in range(len(picked))
                      if bool(edited.iloc[i]["Shamil karein"]) and picked[i]["Halat"] == "naya"]
            if st.button(f"➕ {len(chosen)} messages project mein shamil karein", type="primary", disabled=not chosen):
                added, out = pseudonymize.add_messages(chosen)
                rings_before = len(ana["rings"])
                with st.spinner("Pipeline chal rahi hai (extraction, clustering, rings, STIX)..."):
                    st.session_state["plog"] = intel.run_pipeline()
                st.cache_data.clear()
                st.session_state["add_result"] = (len(added), len(out), rings_before)
                st.rerun()
    st.caption("Asli numbers save nahi hote: har number ek nakli ID (03XX-555NNNN) se badal jata hai, links band kar diye jate hain. Sirf unhi logon ke messages jinhon ne ijazat di ho.")

# ---------------- Wallet Check ----------------
elif page == "Wallet Check":
    st.title("Wallet Check: paisa bhejne se pehle")
    st.caption("Kisi ne kaha 'is number par bhej do'? Bhejne se pehle number yahan daal kar dekhein ke us par shikayatein hain ya nahi.")
    num = st.text_input("Wallet / mobile number", placeholder="0345-5550102  ya  +92 345 5550102")
    if st.button("🔎 Check karein", type="primary") and num.strip():
        st.session_state["wres"] = wallet_intel.lookup(num)
    w = st.session_state.get("wres")
    if w:
        if not w["valid"]:
            st.warning(w["reply"])
        elif w["reports"] == 0:
            st.markdown('<div class="verdict v-ok">ℹ️ Is number par hamare paas koi shikayat nahi. <b>Iska matlab ye nahi ke ye safe hai</b>, sirf ye ke hamare data mein nahi. Paisa bhejne se pehle jis ne maanga hai usay kisi doosre zariye (call, khud mil kar) confirm karein.</div>', unsafe_allow_html=True)
        else:
            lv = {"high": ("v-bad", "🚨 Khatra zyada", "Is number par kai shikayatein hain. Paisa mat bhejein."),
                  "medium": ("v-bad", "⚠️ Shak wala", "Is number par kuch shikayatein hain. Bhejne se pehle confirm karein."),
                  "low": ("v-ok", "⚠️ Ek shikayat", "Sirf ek shikayat mili. Ehtiyat karein.")}[w["risk"]]
            role = "wallet account" if w["role"] == "wallet" else "contact phone (ye scammers badalte rehte hain)"
            st.markdown(f'<div class="verdict {lv[0]}"><b>{lv[1]}</b>: {w["masked"]} ({w["provider"] or "provider ?"}, {role}). {lv[2]}</div>', unsafe_allow_html=True)
            m = st.columns(4)
            kpi(m[0], w["reports"], "Shikayatein"); kpi(m[1], len(w["campaigns"]), "Alag scam scripts")
            kpi(m[2], w["ring"] or "-", "Ring"); kpi(m[3], f'{w["first_seen"][5:]} se {w["last_seen"][5:]}', "Pehli se aakhri baar")
            st.write("")
            chips = "".join(f'<span class="chip">{t}: {n}</span>' for t, n in w["tricks"].items()) + \
                    "".join(f'<span class="chip">Maanga: {a} ({n})</span>' for a, n in w["asks"].items()) + \
                    "".join(f'<span class="chip">Link: {u}</span>' for u in w["links"])
            st.markdown(chips, unsafe_allow_html=True)
            if w["ring"]:
                st.info(f'Ye number {w["ring"]} ka hissa hai ({w["ring_wallets"]} wallets). Yaani ek hi gang ke kai wallets mein se ek.')
            df = pd.DataFrame(sorted(w["dates"].items()), columns=["Date", "Reports"])
            fig = px.bar(df, x="Date", y="Reports", color_discrete_sequence=[RED]); fig.update_layout(height=220, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark")
            st.plotly_chart(fig, width="stretch")
        st.caption("Ye prototype hai aur data zyada tar synthetic hai. Result 'lead' hai, kisi ke gunah ka saboot nahi.")

# ---------------- Block Priority ----------------
elif page == "Block Priority":
    st.title("Block Priority: pehle kaunsa wallet band karein?")
    st.caption("Wallet company ya fraud analyst ke liye: kam se kam wallets block karke zyada se zyada reports ka cash-out rasta band.")
    rows = wallet_intel.block_priority()
    if not rows:
        st.info("Data mein abhi koi wallet number nahi. Wallet wali reports shamil karke pipeline dobara chalayein.")
        st.stop()
    top_n = st.slider("Kitne wallets block karne hain", 1, min(10, len(rows)), min(5, len(rows))) if len(rows) > 1 else 1
    fig = go.Figure()
    fig.add_bar(x=[f"#{r['rank']} {r['masked']}" for r in rows[:10]], y=[r["new_reports_blocked"] for r in rows[:10]], name="Naye reports band", marker_color=RED)
    fig.add_scatter(x=[f"#{r['rank']} {r['masked']}" for r in rows[:10]], y=[r["cumulative_pct"] for r in rows[:10]], name="Cumulative %", yaxis="y2", mode="lines+markers", line=dict(color=BLUE, width=3))
    fig.update_layout(template="plotly_dark", height=340, margin=dict(l=0, r=0, t=10, b=0), yaxis2=dict(overlaying="y", side="right", range=[0, 105], title="Cumulative %"), yaxis=dict(title="Reports"), legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")
    c = st.columns(3)
    kpi(c[0], top_n, "Wallets block karein"); kpi(c[1], f"{rows[top_n - 1]['cumulative_pct']}%", "Reports ka rasta band")
    kpi(c[2], len(wallet_intel.takedown_links(rows[:top_n])), "Phishing links takedown")
    st.write("")
    st.dataframe(pd.DataFrame([{"Priority": r["rank"], "Wallet": r["masked"], "Provider": r["provider"], "Ring": r["ring"], "Reports": r["reports_total"],
                                "Naye band": r["new_reports_blocked"], "Cumulative %": r["cumulative_pct"], "Pehli": r["first_seen"], "Aakhri": r["last_seen"]} for r in rows[:top_n]]),
                 hide_index=True, width="stretch")
    st.subheader("Wallet company ko bhejne wali report")
    full = st.checkbox("Poore numbers dikhayein (sirf us wallet company ko bhejne ke liye jo karwai kare)", value=False)
    rep_md = wallet_intel.make_report(rows, top_n, full_numbers=full)
    st.download_button("⬇️ Report download (.md)", rep_md, file_name="block_priority_report.md")
    with st.expander("Report ka preview"):
        st.markdown(rep_md)

# ---------------- Fraud Rings ----------------
elif page == "Fraud Rings":
    st.title("Fraud Rings")
    st.caption(
        "Interactive threat-intelligence graph. Relationships are investigative leads based on shared "
        "indicators — not proof of criminal guilt or account ownership. All phone/wallet numbers are masked."
    )
    all_rings = ana.get("rings") or []
    if not all_rings or not reps:
        st.info("No fraud-ring graph data available yet. Run the intelligence pipeline (`python run_all.py` or Command Center) to generate ring analysis.")
    else:
        only_multi = st.checkbox("Show multi-report rings only (3+ independent reports)", value=True)
        strong = [r for r in all_rings if r.get("reports", 0) >= 3]
        show = (strong if only_multi else all_rings) or all_rings
        names = [
            f"{r['ring_id']} — {r.get('evidence_strength', 'Moderate')} evidence "
            f"({r.get('reports', 0)} reports, {len(r.get('wallets', []))} wallets, {len(r.get('campaigns', []))} campaigns)"
            for r in show
        ]
        ALL_VIEW = f"ALL RINGS — overview map ({len(show)} rings)"
        pick = st.selectbox("Select fraud ring", names + [ALL_VIEW])
        if pick == ALL_VIEW:
            ring_df = pd.DataFrame([{
                "Ring": r["ring_id"],
                "Scam story": ", ".join(t.replace("_", " ") for t, _ in collections.Counter(t for i in r["report_ids"] if i in rep_by_id for t in rep_by_id[i]["tricks"]).most_common(2)),
                "Reports": r["reports"], "Wallets": len(r["wallets"]), "Links": len(r.get("urls", [])), "Phones": len(r["phones"]),
                "Evidence": f"{r['evidence_strength']} ({r['evidence_score']})",
            } for r in show])
            k = st.columns(4)
            kpi(k[0], len(show), "Fraud rings"); kpi(k[1], sum(r["reports"] for r in show), "Reports in rings")
            kpi(k[2], sum(len(r["wallets"]) for r in show), "Cash-out wallets (masked)"); kpi(k[3], sum(len(r.get("urls", [])) for r in show), "Phishing links")
            st.write("")
            components.html(graph_viz.render_pyvis_html(graph_viz.build_overview_graph(show, rep_by_id, camp_by_id), height="640px", fit=True), height=730, scrolling=False)
            st.caption("Each island is one ring. ⭐ Green: ring | 🔵 Blue: campaigns | 🔴 Red: wallets (masked) | 🟨 Yellow: suspicious URLs (defanged). Islands do not touch because they share no wallet or link.")
            st.dataframe(ring_df, hide_index=True, width="stretch")
            st.stop()
        ring = show[names.index(pick)]

        k1, k2, k3, k4, k5 = st.columns(5)
        kpi(k1, ring.get("evidence_strength", "Moderate"), "Evidence strength")
        kpi(k2, ring.get("evidence_score", "-"), "Weighted evidence score")
        kpi(k3, ring.get("reports", 0), "Independent reports")
        kpi(k4, len(ring.get("wallets", [])), "Wallets (masked)")
        kpi(k5, len(ring.get("campaigns", [])), "Campaigns")
        st.write("")

        f1, f2 = st.columns([3, 1])
        type_map = {
            "Campaigns (Blue)": "campaign",
            "Reports (Grey)": "report",
            "Wallets - masked (Red)": "wallet",
            "Suspicious URLs - defanged (Yellow)": "url",
            "Phones - masked (Light grey, weak)": "phone",
        }
        chosen_labels = f1.multiselect(
            "Filter node types",
            list(type_map.keys()),
            default=[
                "Campaigns (Blue)",
                "Reports (Grey)",
                "Wallets - masked (Red)",
                "Suspicious URLs - defanged (Yellow)",
            ],
        )
        include_types = [type_map[lbl] for lbl in chosen_labels]
        min_ind_reps = f2.number_input("Min supporting reports per indicator", min_value=1, max_value=20, value=1, step=1)

        G_sub = graph_viz.build_ring_subgraph(
            ring,
            rep_by_id,
            camp_by_id,
            include_types=include_types,
            min_indicator_reports=int(min_ind_reps),
        )

        if G_sub.number_of_nodes() == 0:
            st.warning("No graph nodes match the current filter settings. Try enabling more node types or lowering the minimum supporting reports.")
        else:
            graph_html = graph_viz.render_pyvis_html(G_sub, height="540px")
            components.html(graph_html, height=630, scrolling=False)
            st.caption(
                "🔵 Blue: Scam campaigns | ⚪ Grey: Reports | 🔴 Red: Wallets (masked, solid strong edges) | "
                "🟨 Yellow: Suspicious URLs (defanged) | ⬜ Light grey: Masked phones (dashed weak/corroborating edges). "
                "Drag nodes, scroll to zoom, pan canvas, hover for tooltips, or click a node to inspect."
            )

            with st.expander("Inspect node connections (reports & indicators)", expanded=False):
                node_options = sorted(
                    G_sub.nodes(),
                    key=lambda nid: (G_sub.nodes[nid].get("kind", ""), G_sub.nodes[nid].get("label", "")),
                )
                node_labels = [
                    f"[{G_sub.nodes[nid].get('kind', '').upper()}] {G_sub.nodes[nid].get('display_name') or G_sub.nodes[nid].get('label', nid)}"
                    for nid in node_options
                ]
                sel_label = st.selectbox("Select node to inspect", node_labels)
                details = graph_viz.inspect_node(G_sub, node_options[node_labels.index(sel_label)])
                if details:
                    st.markdown(
                        f"**{details['kind'].upper()}:** `{details['label']}`"
                        + (f" | Supporting reports: **{details['supporting_reports']}**" if details["supporting_reports"] is not None else "")
                        + (f" | Evidence: **{details['evidence_strength']}**" if details["evidence_strength"] else "")
                    )
                    c_left, c_right = st.columns(2)
                    with c_left:
                        st.markdown("**Connected reports (masked)**")
                        if details["connected_reports"]:
                            st.dataframe(pd.DataFrame(details["connected_reports"]), hide_index=True, width="stretch")
                        else:
                            st.caption("No connected report nodes in current view.")
                    with c_right:
                        st.markdown("**Connected indicators / campaigns**")
                        combined = details["connected_indicators"] + details["connected_campaigns"]
                        if combined:
                            st.dataframe(pd.DataFrame(combined), hide_index=True, width="stretch")
                        else:
                            st.caption("No connected indicator or campaign nodes in current view.")

        st.subheader("Why this ring was detected (evidence explanations)")
        for exp in ring.get("evidence_explanations", []):
            st.markdown(f"- {exp}")

        st.subheader("Evidence summary table")
        ev_rows = graph_viz.ring_evidence_rows(ring)
        if ev_rows:
            st.dataframe(pd.DataFrame(ev_rows), hide_index=True, width="stretch")
        else:
            st.info("No relationship breakdown recorded for this ring.")

        a, b = st.columns(2)
        with a:
            st.subheader("Diamond Model")
            d = ring["diamond"]
            st.markdown(
                f"**Adversary:** {d['adversary']}  \n**Capability:** {', '.join(d['capability'])}  \n"
                f"**Infrastructure:** {d['infrastructure']['wallets']} wallets, {d['infrastructure'].get('urls', 0)} links, {d['infrastructure']['phones']} phones  \n"
                f"**Victim:** {d['victim']}"
            )
        with b:
            st.subheader("Ring Wallets (masked)")
            w_counts = collections.Counter()
            for rid in ring.get("report_ids", []):
                if rid in rep_by_id:
                    for w in {x.get("number") for x in rep_by_id[rid].get("wallets", []) if x.get("number")}:
                        w_counts[w] += 1
            st.dataframe(
                pd.DataFrame([(extract.mask(w), w_counts[w]) for w in ring.get("wallets", [])], columns=["Wallet (masked)", "Supporting Reports"]),
                hide_index=True,
                width="stretch",
            )

# ---------------- Impact ----------------
elif page == "Impact":
    import simulate
    st.title("Pyramid of Pain: number block vs wallet block")
    sim = simulate.run(verbose=False)
    k = max(len(sim["phone_curve"]), len(sim["wallet_curve"]))
    pad = lambda c: c + [c[-1] if c else 0] * (k - len(c))
    x = list(range(1, k + 1))
    fig = go.Figure()
    fig.add_scatter(x=x, y=pad(sim["wallet_curve"]), name="Wallet block", mode="lines+markers", line=dict(color=RED, width=3))
    fig.add_scatter(x=x, y=pad(sim["phone_curve"]), name="Phone block", mode="lines+markers", line=dict(color=GREY, width=3))
    fig.update_layout(template="plotly_dark", height=380, xaxis_title="Kitne indicators block kiye", yaxis_title="% reports ka rasta band", margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, width="stretch")
    c = st.columns(4)
    kpi(c[0], f"{sim['top3_wallets_cover_pct']}%", "Top-3 wallets block: reports covered")
    kpi(c[1], f"{sim['top3_phones_cover_pct']}%", "Top-3 phones block: reports covered")
    kpi(c[2], sim["wallets_needed_for_90pct"], "Wallets for 90% coverage")
    kpi(c[3], sim["phones_needed_for_90pct"], "Phones for 90% coverage")
    st.write("")
    st.info("Phone number badalna asaan hai (nayi SIM). Wallet badalna mushkil hai kyunke paisa wahin se nikalna hai. Isliye wallet block zyada asar karta hai. Ye synthetic data par naapa gaya hai.")

# ---------------- TTP & STIX ----------------
elif page == "TTP & STIX":
    st.title("TTP Matrix aur STIX")
    ids = [r["ring_id"] for r in ana["rings"]]
    if not ids:
        st.info("Abhi koi ring nahi mili. Ring ke liye kam se kam do reports mein ek hi wallet ya website chahiye.")
        st.stop()
    rid = st.selectbox("Ring", ids)
    ring = next(r for r in ana["rings"] if r["ring_id"] == rid)
    cols = st.columns(len(ring["ttps"]))
    for col, (tactic, techs) in zip(cols, ring["ttps"].items()):
        col.markdown(f"**{tactic}**")
        for t in techs:
            col.markdown(f'<div class="chip" style="border-left:3px solid {RED}">{t["id"]}<br>{t["name"]}</div>', unsafe_allow_html=True)
        if not techs: col.caption("-")
    st.divider()
    st.subheader("STIX 2.1 bundles")
    files = sorted(f for f in os.listdir("out") if f.endswith(".json")) if os.path.isdir("out") else []
    for f in files:
        c1, c2 = st.columns([3, 1])
        c1.write(f)
        c2.download_button("Download", open(f"out/{f}", encoding="utf-8").read(), file_name=f, key=f)
    if files:
        with st.expander("Bundle ka preview"):
            st.json(json.load(open(f"out/{files[0]}", encoding="utf-8")))
    st.subheader("Weekly report")
    if os.path.exists("out/weekly_report.md"):
        st.markdown(open("out/weekly_report.md", encoding="utf-8").read())


# ---------------- Command Center ----------------
elif page == "Command Center":
    st.title("Command Center")
    st.caption("Intelligence lifecycle: Direction → Collection → Processing → Analysis → Dissemination → Feedback")
    ps = intel.pipeline_status(); ioc = intel.ioc_table(ana, reps)
    stages = [("1 Direction", f"{len(intel.pirs(ana, reps))}", "PIRs (kya jaanna hai)"), ("2 Collection", ps["reports"], "reports (bot, dataset, advisories)"),
              ("3 Processing", len(ioc), "IOCs nikale (wallet/phone/link)"), ("4 Analysis", f"{ps['campaigns']} / {ps['rings']}", "campaigns / rings"),
              ("5 Dissemination", ps["stix"], "STIX bundles + 3 tarah ki reports"), ("6 Feedback", ps["feedback"], "analyst reviews")]
    cols = st.columns(6)
    for col, (name, v, label) in zip(cols, stages): kpi(col, v, f"<b>{name}</b><br>{label}")
    st.write("")
    a, b = st.columns([3, 1])
    a.markdown(f"**Naye reports jo abhi graph mein nahi:** {ps['pending']}  ·  Aakhri run: {ps['last_run']}  ·  Sources: " + ", ".join(f"{k} {v}" for k, v in ps["sources"].items()))
    if b.button("▶ Pipeline chalayein", type="primary", width="stretch"):
        with st.spinner("Extraction, clustering, rings, STIX, reports..."): st.session_state["plog"] = intel.run_pipeline()
        st.cache_data.clear(); st.rerun()
    if st.session_state.get("plog"):
        with st.expander("Pipeline log"): st.code("\n".join(st.session_state["plog"]))
    st.subheader("Early warning: naye ya barhte scam scripts")
    days = st.slider("Kitne din ki window", 3, 14, 7)
    ew = intel.early_warnings(ana, reps, days)
    if ew: st.dataframe(pd.DataFrame(ew), hide_index=True, width="stretch")
    else: st.success("Is window mein koi naya ya barhta script nahi.")
    st.subheader("Aaj ke sab se zaroori findings (PIRs se)")
    for p in intel.pirs(ana, reps)[:4]: st.markdown(f"- **{p['id']}** {p['answer']}")

# ---------------- PIRs ----------------
elif page == "PIRs":
    st.title("Priority Intelligence Requirements")
    st.caption("Direction stage ke sawal, jinka jawab data se live nikalta hai.")
    for i, p in enumerate(intel.pirs(ana, reps)):
        with st.expander(f"{p['id']}: {p['question']}", expanded=(i == 0)):
            st.markdown(f"**Jawab:** {p['answer']}")
            c1, c2 = st.columns([3, 2])
            fig = (px.line if p.get("kind") == "line" else px.bar)(p["df"], x=p["x"], y=p["y"], color_discrete_sequence=[RED])
            fig.update_layout(height=260, margin=dict(l=0, r=0, t=10, b=0), template="plotly_dark"); c1.plotly_chart(fig, width="stretch", key=f"pir{i}")
            c2.dataframe(p["df"], hide_index=True, width="stretch")

# ---------------- IOC Explorer ----------------
elif page == "IOC Explorer":
    st.title("IOC Explorer")
    st.caption("Saare indicators (wallet, phone, link) ek jagah. Numbers masked, links defanged. Har indicator Pyramid of Pain par kahan aata hai.")
    ioc = intel.ioc_table(ana, reps)
    f1, f2, f3, f4 = st.columns(4)
    types = f1.multiselect("Type", ["wallet", "phone", "url"], default=["wallet", "phone", "url"])
    rings = f2.multiselect("Ring", sorted(ioc["Ring"].unique()))
    risks = f3.multiselect("Risk", ["high", "medium", "low"])
    q = f4.text_input("Search", placeholder="0345 ya jazzcash...")
    v = ioc[ioc.Type.isin(types)]
    if rings: v = v[v.Ring.isin(rings)]
    if risks: v = v[v.Risk.isin(risks)]
    if q: v = v[v.Indicator.str.contains(q.replace(" ", ""), case=False, regex=False) | v.Provider.str.contains(q, case=False)]
    m = st.columns(4)
    kpi(m[0], len(v), "Indicators"); kpi(m[1], int((v.Type == "wallet").sum()), "Wallets"); kpi(m[2], int((v.Type == "phone").sum()), "Phones"); kpi(m[3], int((v.Type == "url").sum()), "Links")
    st.write("")
    show = v.drop(columns="_raw")
    st.dataframe(show, hide_index=True, width="stretch")
    st.download_button("⬇️ CSV download (masked)", show.to_csv(index=False), file_name="behroopia_iocs_masked.csv")
    st.subheader("Saboot dekhein")
    if len(v):
        labels = [f"{r.Type} | {r.Indicator} | {r.Reports} reports" for r in v.itertuples()]
        pick = st.selectbox("Indicator chunein", labels); row = v.iloc[labels.index(pick)]
        st.dataframe(pd.DataFrame(intel.evidence(row["Type"], row["_raw"], reps)), hide_index=True, width="stretch")
        st.caption("Messages mein phone numbers masked dikhte hain.")

# ---------------- Intel Reports ----------------
elif page == "Intel Reports":
    st.title("Intelligence Reports")
    st.caption("Teen audiences ke liye teen reports: Strategic (managers/regulators), Operational (analysts), Tactical (blocklist).")
    tlp = st.selectbox("TLP label", ["WHITE", "GREEN", "AMBER", "RED"], index=2)
    t1, t2, t3 = st.tabs(["Strategic", "Operational", "Tactical"])
    with t1:
        md = intel.strategic_md(tlp); st.download_button("⬇️ Download (.md)", md, file_name="strategic_report.md"); st.markdown(md)
    with t2:
        md = intel.operational_md(tlp); st.download_button("⬇️ Download (.md)", md, file_name="operational_report.md"); st.markdown(md)
    with t3:
        full = st.checkbox("Poore numbers (sirf wallet company/NCCIA ko bhejne ke liye)", value=False)
        if full and tlp in ("WHITE", "GREEN"): st.error("Poore numbers ke saath TLP AMBER ya RED rakhein.")
        else:
            md = intel.tactical_md(tlp, full_numbers=full); st.download_button("⬇️ Download (.md)", md, file_name="tactical_report.md"); st.markdown(md)

# ---------------- Analyst Workbench ----------------
elif page == "Analyst Workbench":
    st.title("Analyst Workbench")
    st.caption("Feedback stage: rings ka review, naye reports ki queue, aur bahut saare messages ek saath check.")
    w1, w2, w3 = st.tabs(["Ring review", "Report queue", "Batch check"])
    with w1:
        rs_ = sorted(ana["rings"], key=lambda r: -r["reports"])
        if not rs_:
            st.info("Abhi koi ring nahi mili.")
        else:
            names = [f"{r['ring_id']} ({r['reports']} reports)" for r in rs_]
            r = rs_[names.index(st.selectbox("Ring", names))]
            eff, why = intel.effective_evidence(r)
            m = st.columns(4)
            kpi(m[0], r.get("evidence_strength", "Moderate"), f"Model evidence (score {r.get('evidence_score', '-')})")
            kpi(m[1], eff, f"Status ({why})")
            kpi(m[2], len(r["wallets"]), "Wallets")
            kpi(m[3], len(r["campaigns"]), "Campaigns")
            st.write("")
            status = st.radio("Aapka faisla", intel.STATUSES, horizontal=True)
            note = st.text_input("Note (optional)")
            if st.button("💾 Review save karein", type="primary"):
                intel.save_feedback(r, status, note); st.success("Save ho gaya."); st.rerun()
            fb = intel.load_feedback()
            if fb: st.dataframe(pd.DataFrame(fb.values()), hide_index=True, width="stretch")
    with w2:
        p = "data/submitted.jsonl"
        if os.path.exists(p):
            rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
            done_texts = {x["text"] for x in reps}
            st.dataframe(pd.DataFrame([{"Date": x["date"], "Source": x["source"], "Message (masked)": intel.masked_text(x["text"])[:140], "Graph mein": "haan" if x["text"] in done_texts else "pending"} for x in rows]), hide_index=True, width="stretch")
            if st.button("▶ Pending reports ko graph mein shamil karein"):
                with st.spinner("Pipeline chal rahi hai..."): intel.run_pipeline()
                st.cache_data.clear(); st.rerun()
        else:
            st.info("Abhi koi submitted report nahi. Scam Check se ya bot se report karein.")
    with w3:
        txt = st.text_area("Har line par ek message", height=160)
        up = st.file_uploader("Ya CSV/TXT (CSV mein 'text' column)", type=["csv", "txt"])
        msgs = [l.strip() for l in txt.splitlines() if l.strip()]
        if up is not None:
            if up.name.endswith(".csv"):
                d = pd.read_csv(up); msgs += [str(x) for x in d[d.columns[0] if "text" not in d.columns else "text"].dropna()]
            else: msgs += [l.strip() for l in up.getvalue().decode("utf-8", "ignore").splitlines() if l.strip()]
        if st.button("🔍 Sab check karein", type="primary") and msgs:
            out = []; bar = st.progress(0.0)
            for i, m_ in enumerate(msgs[:200]):
                x = checker.check(m_); out.append({"Message": intel.masked_text(m_)[:110], "Verdict": "SCAM" if x["is_scam"] else "ok", "Score": x.get("score"), "Ring": x["ring"] or "-", "Wajah": "; ".join(x.get("reasons", [])[:2])}); bar.progress((i + 1) / min(len(msgs), 200))
            df = pd.DataFrame(out); st.dataframe(df, hide_index=True, width="stretch")
            kpi(st.columns(3)[0], f"{(df.Verdict == 'SCAM').sum()} / {len(df)}", "scam flag hue")
            st.download_button("⬇️ Results CSV", df.to_csv(index=False), file_name="batch_results.csv")

# ---------------- Requirements ----------------
elif page == "Requirements":
    st.title("Project Requirements Checklist")
    st.caption("PDF ki har requirement aur hamara feature, live check ke saath. Jo adhoora hai wo bhi saaf likha hai.")
    R = pd.DataFrame(intel.requirements()); icon = {"Done": "✅ Done", "Partial": "🟡 Partial", "Todo": "❌ Todo"}
    cnt = R.Status.value_counts(); m = st.columns(4)
    kpi(m[0], len(R), "Requirements"); kpi(m[1], int(cnt.get("Done", 0)), "Done"); kpi(m[2], int(cnt.get("Partial", 0)), "Partial"); kpi(m[3], int(cnt.get("Todo", 0)), "Todo")
    st.write(""); st.progress(float(cnt.get("Done", 0)) / len(R))
    area = st.multiselect("Area", list(dict.fromkeys(R.Area)), default=list(dict.fromkeys(R.Area)))
    V = R[R.Area.isin(area)].copy(); V["Status"] = V.Status.map(icon)
    st.dataframe(V, hide_index=True, width="stretch")
    st.download_button("⬇️ Checklist (.csv)", R.to_csv(index=False), file_name="requirements_checklist.csv")
    with st.expander("5-minute demo script (PDF ka plan)"):
        st.markdown("""1. **Scam Check** mein scam message paste karein (ya bot ko bhejein) → Roman Urdu jawab, wajah aur ring.
2. **Fraud Rings** → ring ka graph (wallets laal, campaigns neele).
3. **TTP & STIX** → Scam TTP Matrix aur STIX bundle (x-mobile-wallet-account).
4. **Intel Reports** → Strategic / Operational / Tactical.
5. **Block Priority** + **Impact** → pehle kaunsa wallet block karein (top-3 wallets vs top-3 phones ka farq Impact page par).
6. **Command Center** → naya report 'Pipeline chalayein' se graph mein judta hua.""")
    with st.expander("Hadein (sach)"):
        st.markdown("- Data zyada tar synthetic; public datasets sirf naapne ke liye.\\n- Extraction rules par hai (LLM optional).\\n- TAXII server nahi; OpenCTI import script tayar lekin install nahi.\\n- Rings leads hain, saboot nahi; numbers masked.".replace("\\n", "\n"))

# ---------------- Evaluation ----------------
elif page == "Evaluation":
    import evaluate
    st.title("Evaluation")
    ev = evaluate.run(verbose=False)
    c = st.columns(3)
    kpi(c[0], f"{ev['wallet_precision']:.2f}", "Wallet precision"); kpi(c[1], f"{ev['wallet_recall_per_report']:.2f}", "Wallet recall")
    kpi(c[2], f"{ev['campaign_purity']:.2f}", "Campaign purity")
    st.write("")
    c = st.columns(4)
    kpi(c[0], f"{ev['gangs_recovered_exactly']} / {ev['planted_gangs']}", "Planted gangs theek mile"); kpi(c[1], f"{ev['ring_pair_precision']:.2f}", "Ring precision")
    kpi(c[2], f"{ev['ring_pair_recall']:.2f}", "Ring recall"); kpi(c[3], ev["lone_scams_wrongly_in_rings"], "Akele scams ghalat ring mein")
    st.write("")
    st.write("Copy ki hui script wali doosri gang (K) alag ring mein:", "✅" if ev["copycat_script_kept_separate"] else "❌")
    st.write("Ek hi phone wali do gangs (E aur L) alag rings mein:", "✅" if ev["shared_phone_kept_separate"] else "❌")
    st.write("A aur B ek ring mein:", "✅" if ev["A_and_B_merged_into_one_ring"] else "❌")
    st.write("C alag ring mein:", "✅" if ev["C_kept_separate"] else "❌")
    st.write("Number-format robustness (6 formats, ek number):", "✅ PASS" if evaluate.robustness() else "❌ FAIL")
    st.subheader("Scale test (hazaron reports)")
    if os.path.exists("out/scale_results.json"):
        sc = json.load(open("out/scale_results.json", encoding="utf-8"))
        rows = [{"Mode": x["mode"], "Reports": x["reports"], "Planted rings": x["planted_rings"], "Rings mile": x["rings_found"],
                 "Precision": x["pairwise_precision"], "Recall": x["pairwise_recall"], "Total waqt (s)": round(sum(x["seconds"].values()), 1)} for x in sc]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("distinct = har gang ki apni script. shared = bohat si gangs ek jaisi script copy karti hain (mushkil case). Isse chalane ke liye: python scale.py 5000")
    else:
        st.info("Pehle chalayein: python scale.py")
    st.subheader("Public datasets par test (asli labels)")
    if os.path.exists("out/dataset_eval.json"):
        de = json.load(open("out/dataset_eval.json", encoding="utf-8"))
        for name, v in de.items():
            st.markdown(f"**{name}**  ·  dev {v['n_dev']} / test {v['n_test']} (test half tuning mein istemal nahi hua)")
            rows = []
            for tag, label in (("baseline_test", "Pehle (v7 checker) - test"), ("improved_test", "Ab (scam_score) - test"), ("improved_dev", "Ab - dev (tuning wala hissa)")):
                x = v[tag]; rows.append({"Version": label, "Precision": x["precision"], "Recall": x["recall"], "F1": x["f1"], "False-positive rate": x["false_positive_rate"], "Galat alarm": x["fp"], "Chhoote scams": x["fn"]})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            with st.expander("Kaun se message-types scam kahe gaye (test half) aur galtiyon ki misalein"):
                t = v["improved_test"]
                g = pd.DataFrame({"messages": t["group_sizes"], "scam kehne ka share": t["flagged_share_by_group"]}); st.dataframe(g, width="stretch")
                st.write("**Galat alarm (asli ko scam kaha):**"); [st.caption("- " + x) for x in t["fp_examples"]] or st.caption("koi nahi")
                st.write("**Chhoote scams:**"); [st.caption("- " + x) for x in t["fn_examples"]] or st.caption("koi nahi")
        st.info("Roman Urdu dataset ke messages saaf template jaise hain, isliye wahan 1.00 score is baat ka saboot hai ke dataset aasan hai, ye nahi ke system asli duniya mein perfect hai. English SMS dataset zyada mushkil hai aur wahan label noise bhi hai (kuch UK spam messages 'Normal' likhe hain). Sources: phishing_dataset_1000.xlsx (Roman Urdu dataset, original source not recorded) aur rafiyz/Spam-SMS (github.com/rafiyz/Spam-SMS).")
    else:
        st.info("Pehle chalayein: python dataset_eval.py")
    st.warning("Ye scores synthetic data par hain (maine khud rings planted ki thin), isliye asli duniya ki guarantee nahi. Asli messages par dobara naapna zaroori hai.")
