"""Module 3: Intelligence analysis
 (a) script clustering -> campaigns
 (b) fraud-ring graph (wallet/URL links; phones corroborating only) -> rings
 (c) transparent evidence-weighted relationships & strength tiers (leads, not proof)
 (d) Pakistan Scam TTP Matrix mapping & Diamond Model per ring"""
import collections
import json
import os
import re

import networkx as nx
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_distances

import extract

MAX_SCRIPT_WALLETS = 3   # script ko 'ek gang ka nishan' tabhi maano jab usme itne ya kam wallets hon
EVIDENCE_WEIGHTS = {
    "shared_wallet": 1.0,
    "shared_url": 0.8,
    "script_similarity": 0.35,
    "shared_phone": 0.2,
}
STIX_ORDINAL_MAP = {"Strong": 75, "Moderate": 50, "Weak": 25}
LEAD_DISCLAIMER = (
    "Investigative lead only: shared indicators suggest operational overlap "
    "and are not proof of guilt or legal ownership."
)

TTP_PATH = os.path.join(os.path.dirname(__file__) or ".", "ttp_matrix.json")
with open(TTP_PATH, encoding="utf-8") as _f:
    TTP = json.load(_f)


def clean(t):
    t = re.sub(extract.URL.pattern, " URL ", extract.ascii_digits(extract.refang(t)), flags=re.I)
    t = re.sub(r"(?:\+92|0092|92|0)[ -]?3\d{2}[ -]?\d{3}[ -]?\d{4}", " NUM ", t.lower())
    t = re.sub(r"\d[\d,]*", " AMT ", t)
    return re.sub(r"[^\w\s]", " ", t)


def cluster_scripts(reports, thr=0.6):
    if not reports:
        return []
    if len(reports) == 1:
        return [0]
    cleaned = [clean(r.get("text", "")) for r in reports]
    try:
        X = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform(cleaned)
    except ValueError:
        return list(range(len(reports)))
    # precomputed cosine distance: hazaron reports par bhi chalta hai (dense n x n, chhoti memory)
    lab = AgglomerativeClustering(
        n_clusters=None,
        metric="precomputed",
        linkage="average",
        distance_threshold=thr,
    ).fit_predict(cosine_distances(X))
    return lab


def name_campaign(members):
    tr = collections.Counter(t for r in members for t in (r.get("tricks") or [])).most_common(1)
    org = collections.Counter(o for r in members for o in (r.get("orgs") or [])).most_common(1)
    return f"{org[0][0] if org else 'Unknown'} - {tr[0][0] if tr else 'unknown'}".replace("_", " ")


def _wallet_entries(report):
    out = []
    for w in report.get("wallets") or []:
        if isinstance(w, dict) and w.get("number"):
            out.append({"number": str(w["number"]), "provider": str(w.get("provider") or "Unknown")})
        elif isinstance(w, str) and w:
            out.append({"number": w, "provider": "Unknown"})
    return out


def build_graph(reports, camp_of):
    G = nx.Graph()
    for r in reports:
        rid = r["id"]
        G.add_node(rid, kind="report", date=str(r.get("date", "")), source=str(r.get("source", "")))
        c = f"camp{camp_of[rid]}"
        G.add_node(c, kind="campaign")
        G.add_edge(rid, c, relation_type="report_in_campaign", weight=EVIDENCE_WEIGHTS["script_similarity"])
        for p in r.get("phones") or []:
            if not p:
                continue
            G.add_node(p, kind="phone", masked=extract.mask(p))
            G.add_edge(rid, p, relation_type="report_uses_phone", weight=EVIDENCE_WEIGHTS["shared_phone"])
        for w in _wallet_entries(r):
            wnum = w["number"]
            G.add_node(wnum, kind="wallet", provider=w["provider"], masked=extract.mask(wnum))
            G.add_edge(rid, wnum, relation_type="report_uses_wallet", weight=EVIDENCE_WEIGHTS["shared_wallet"])
        for u in r.get("urls") or []:
            if not u:
                continue
            G.add_node(u, kind="url", defanged=extract.defang(u))
            G.add_edge(rid, u, relation_type="report_uses_url", weight=EVIDENCE_WEIGHTS["shared_url"])
    return G


def find_rings(G, min_campaigns=1, min_reports=2):
    """Ring = wallets aur URLs (hard indicators) jo ek hi report mein saath aayen ya share hon, connected component.

    Phone connector nahi hai: ek shared phone number criminal association ka saboot nahi hota.
    Aam script bhi akeli connector nahi: do wallets tab jurte hain jab script specific ho (<= MAX_SCRIPT_WALLETS wallets)
    aur usi script mein dono ka contact phone bhi ek ho (do kamzor clues mil kar).
    """
    core = nx.Graph()
    for rep, d in G.nodes(data=True):
        if d.get("kind") != "report":
            continue
        ind = [n for n in G.neighbors(rep) if G.nodes[n].get("kind") in ("wallet", "url")]
        for n in ind:
            core.add_node(n, **G.nodes[n])
        if len(ind) > 1:
            for x in ind[1:]:
                w = (
                    EVIDENCE_WEIGHTS["shared_wallet"]
                    if G.nodes[ind[0]].get("kind") == "wallet" and G.nodes[x].get("kind") == "wallet"
                    else EVIDENCE_WEIGHTS["shared_url"]
                )
                core.add_edge(ind[0], x, relation_type="co_occurrence", weight=w)

    # Script sirf shared phone ke saath mil kar wallets jorti hai, akeli nahi.
    for c, d in G.nodes(data=True):
        if d.get("kind") != "campaign":
            continue
        camp_reports = [rep for rep in G.neighbors(c) if G.nodes[rep].get("kind") == "report"]
        if len(camp_reports) < 2:
            continue
        ws = sorted({
            w for rep in camp_reports for w in G.neighbors(rep)
            if G.nodes[w].get("kind") == "wallet"
        })
        if len(ws) <= MAX_SCRIPT_WALLETS:
            ws = [w for w in ws if sum(G.nodes[n].get("kind") == "report" for n in G.neighbors(w)) >= 2]
        if 2 <= len(ws) <= MAX_SCRIPT_WALLETS:
            phones = {
                w: {
                    p for rep in G.neighbors(w) if rep in camp_reports
                    for p in G.neighbors(rep) if G.nodes[p].get("kind") == "phone"
                }
                for w in ws
            }
            for i, w1 in enumerate(ws):
                for w2 in ws[i + 1:]:
                    if phones[w1] & phones[w2]:
                        core.add_edge(w1, w2, relation_type="script_and_phone", weight=EVIDENCE_WEIGHTS["script_similarity"])

    comms = [set(c) for c in nx.connected_components(core)]
    out = []
    for c in comms:
        if not any(core.nodes[n].get("kind") == "wallet" for n in c):
            continue
        rep_ids = {
            rep for n in c for rep in G.neighbors(n)
            if G.nodes[rep].get("kind") == "report"
        }
        if len(rep_ids) < min_reports:
            continue
        if min_campaigns > 1:
            cids = {
                nb for rid in rep_ids for nb in G.neighbors(rid)
                if G.nodes[nb].get("kind") == "campaign"
            }
            if len(cids) < min_campaigns:
                continue
        out.append(c)
    return out


def tag_ttps(members):
    found = {}
    asks = {a for r in members for a in (r.get("asks") or [])}
    tricks = {t for r in members for t in (r.get("tricks") or [])}
    orgs = {o for r in members for o in (r.get("orgs") or [])}
    for tactic in TTP["tactics"]:
        for tech in tactic["techniques"]:
            if (
                (set(tech.get("tricks", [])) & tricks)
                or (set(tech.get("asks", [])) & asks)
                or (set(tech.get("orgs", [])) & orgs)
                or tech.get("always")
            ):
                found.setdefault(tactic["name"], []).append({"id": tech["id"], "name": tech["name"]})
    return found


def evaluate_ring_evidence(comm, reports, camp_of, G):
    """Compute transparent evidence-weighted relationships and explanations for a detected ring."""
    wal = sorted(n for n in comm if G.nodes[n].get("kind") == "wallet")
    urls = sorted(n for n in comm if G.nodes[n].get("kind") == "url")
    comm_set = set(comm)
    members = [
        r for r in reports
        if comm_set & ({w["number"] for w in _wallet_entries(r)} | set(r.get("urls") or []))
    ]
    member_ids = sorted(r["id"] for r in members)
    cids = sorted({f"camp{camp_of[r['id']]}" for r in members})
    phones = sorted({p for r in members for p in (r.get("phones") or []) if p})

    w_reps = collections.defaultdict(set)
    w_camps = collections.defaultdict(set)
    w_prov = collections.defaultdict(collections.Counter)
    u_reps = collections.defaultdict(set)
    u_camps = collections.defaultdict(set)
    p_reps = collections.defaultdict(set)
    p_camps = collections.defaultdict(set)
    camp_wallets = collections.defaultdict(set)
    camp_reps = collections.defaultdict(set)

    for r in members:
        rid = r["id"]
        cid = f"camp{camp_of[rid]}"
        camp_reps[cid].add(rid)
        for w in _wallet_entries(r):
            num = w["number"]
            if num in comm_set:
                w_reps[num].add(rid)
                w_camps[num].add(cid)
                camp_wallets[cid].add(num)
                if w["provider"] != "Unknown":
                    w_prov[num][w["provider"]] += 1
        for u in r.get("urls") or []:
            if u in comm_set:
                u_reps[u].add(rid)
                u_camps[u].add(cid)
        for p in r.get("phones") or []:
            if p:
                p_reps[p].add(rid)
                p_camps[p].add(cid)

    relationships = []
    for w in wal:
        n_rep = len(w_reps[w])
        n_camp = len(w_camps[w])
        prov = w_prov[w].most_common(1)[0][0] if w_prov[w] else "Unknown"
        strength = "Strong" if (n_rep >= 3 or n_camp >= 2) else ("Moderate" if n_rep >= 2 else "Weak")
        relationships.append({
            "indicator": extract.mask(w),
            "kind": "wallet",
            "provider": prov,
            "relation_type": "shared_wallet",
            "weight": EVIDENCE_WEIGHTS["shared_wallet"],
            "supporting_reports": n_rep,
            "supporting_campaigns": n_camp,
            "report_ids": sorted(w_reps[w]),
            "strength": strength,
            "explanation": (
                f"Masked wallet {extract.mask(w)} ({prov}) appears in {n_rep} independent "
                f"report(s) across {n_camp} campaign(s)."
            ),
        })

    for u in urls:
        n_rep = len(u_reps[u])
        n_camp = len(u_camps[u])
        strength = "Moderate" if n_rep >= 2 else "Weak"
        relationships.append({
            "indicator": extract.defang(u),
            "kind": "url",
            "provider": "",
            "relation_type": "shared_url",
            "weight": EVIDENCE_WEIGHTS["shared_url"],
            "supporting_reports": n_rep,
            "supporting_campaigns": n_camp,
            "report_ids": sorted(u_reps[u]),
            "strength": strength,
            "explanation": (
                f"Defanged URL {extract.defang(u)} appears in {n_rep} independent "
                f"report(s) across {n_camp} campaign(s)."
            ),
        })

    script_links = 0
    for cid in cids:
        if 2 <= len(camp_wallets[cid]) <= MAX_SCRIPT_WALLETS and len(camp_reps[cid]) >= 2:
            script_links += 1
            relationships.append({
                "indicator": cid,
                "kind": "campaign",
                "provider": "",
                "relation_type": "script_similarity",
                "weight": EVIDENCE_WEIGHTS["script_similarity"],
                "supporting_reports": len(camp_reps[cid]),
                "supporting_campaigns": 1,
                "report_ids": sorted(camp_reps[cid]),
                "strength": "Weak",
                "explanation": (
                    f"Campaign {cid} shares a specific script across {len(camp_wallets[cid])} wallets "
                    f"in {len(camp_reps[cid])} reports (supporting lead only)."
                ),
            })

    shared_phones = 0
    for p in phones:
        n_rep = len(p_reps[p])
        if n_rep >= 2:
            shared_phones += 1
            relationships.append({
                "indicator": extract.mask(p),
                "kind": "phone",
                "provider": "",
                "relation_type": "shared_phone",
                "weight": EVIDENCE_WEIGHTS["shared_phone"],
                "supporting_reports": n_rep,
                "supporting_campaigns": len(p_camps[p]),
                "report_ids": sorted(p_reps[p]),
                "strength": "Weak (corroborating only)",
                "explanation": (
                    f"Masked phone {extract.mask(p)} appears in {n_rep} reports within this ring "
                    "(disposable SIM indicator; corroborating only, never sufficient alone)."
                ),
            })

    shared_wallet_count = sum(1 for w in wal if len(w_reps[w]) >= 2)
    shared_url_count = sum(1 for u in urls if len(u_reps[u]) >= 2)
    cross_campaign_bridges = (
        sum(1 for w in wal if len(w_camps[w]) >= 2)
        + sum(1 for u in urls if len(u_camps[u]) >= 2)
    )

    score = 0.0
    for w in wal:
        cnt = len(w_reps[w])
        score += EVIDENCE_WEIGHTS["shared_wallet"] * min(cnt, 5) if cnt >= 2 else 0.4
    for u in urls:
        cnt = len(u_reps[u])
        score += EVIDENCE_WEIGHTS["shared_url"] * min(cnt, 5) if cnt >= 2 else 0.25
    score += 1.5 * cross_campaign_bridges
    score += min(1.05, EVIDENCE_WEIGHTS["script_similarity"] * script_links)
    score += min(0.6, EVIDENCE_WEIGHTS["shared_phone"] * shared_phones)
    score = round(score, 2)

    n_rep = len(members)
    if n_rep >= 5 and (shared_wallet_count >= 1 or cross_campaign_bridges >= 1) and score >= 6.0:
        strength = "Strong"
    elif n_rep >= 2 and (shared_wallet_count >= 1 or shared_url_count >= 1) and score >= 2.0:
        strength = "Moderate"
    else:
        strength = "Weak"

    explanations = [
        f"Supported by {n_rep} independent report(s) across {len(cids)} scam campaign(s).",
    ]
    if shared_wallet_count:
        top_w = max(wal, key=lambda x: len(w_reps[x]))
        explanations.append(
            f"{shared_wallet_count} shared wallet indicator(s) anchor cash-out links "
            f"(strongest: {extract.mask(top_w)} in {len(w_reps[top_w])} reports across {len(w_camps[top_w])} campaign(s))."
        )
    if shared_url_count:
        explanations.append(f"{shared_url_count} shared phishing domain(s) corroborate infrastructure overlap.")
    if cross_campaign_bridges:
        explanations.append(f"{cross_campaign_bridges} hard indicator(s) bridge multiple scam campaigns.")
    if script_links:
        explanations.append(f"{script_links} specific campaign script(s) provide secondary corroboration.")
    if shared_phones:
        explanations.append(
            f"{shared_phones} contact phone number(s) repeat inside this ring (weak/disposable SIM signal only)."
        )
    explanations.append(LEAD_DISCLAIMER)

    breakdown = {
        "independent_reports": n_rep,
        "campaigns_linked": len(cids),
        "shared_wallet_links": shared_wallet_count,
        "shared_url_links": shared_url_count,
        "script_similarity_links": script_links,
        "shared_phone_links": shared_phones,
        "cross_campaign_bridges": cross_campaign_bridges,
        "weights": dict(EVIDENCE_WEIGHTS),
    }

    return {
        "wallets": wal,
        "urls": urls,
        "phones": phones,
        "campaigns": cids,
        "report_ids": member_ids,
        "reports": n_rep,
        "evidence_strength": strength,
        "evidence_score": score,
        "evidence_breakdown": breakdown,
        "relationships": relationships,
        "evidence_explanations": explanations,
        "lead_disclaimer": LEAD_DISCLAIMER,
        "members": members,
    }


def analyze_reports(reports, thr=0.6, min_reports=2):
    """Run full campaign clustering, graph construction, and fraud-ring evidence evaluation in memory."""
    lab = cluster_scripts(reports, thr=thr)
    camp_of = {r["id"]: int(l) for r, l in zip(reports, lab)}
    G = build_graph(reports, camp_of)
    rings = find_rings(G, min_reports=min_reports)

    camps = collections.defaultdict(list)
    for r in reports:
        camps[camp_of[r["id"]]].append(r)
    campaigns = [
        {
            "id": f"camp{k}",
            "name": name_campaign(v),
            "reports": len(v),
            "report_ids": [r["id"] for r in v],
        }
        for k, v in camps.items()
    ]

    evaluated = [evaluate_ring_evidence(comm, reports, camp_of, G) for comm in rings]
    evaluated.sort(key=lambda e: (-e["reports"], -e["evidence_score"], -len(e["wallets"])))

    out = []
    for i, ev in enumerate(evaluated, 1):
        members = ev.pop("members")
        out.append({
            "ring_id": f"RING-{i:02d}",
            **ev,
            "ttps": tag_ttps(members),
            "diamond": {
                "adversary": "Unknown scam group (investigative lead only, not proof of guilt)",
                "capability": sorted({t for r in members for t in (r.get("tricks") or [])}),
                "infrastructure": {
                    "wallets": len(ev["wallets"]),
                    "phones": len(ev["phones"]),
                    "urls": len(ev["urls"]),
                },
                "victim": "Mobile-wallet users in Pakistan",
            },
        })
    return campaigns, out, camp_of, G


def run():
    with open("data/extracted.json", encoding="utf-8") as f:
        reports = json.load(f)
    campaigns, out, camp_of, G = analyze_reports(reports)
    with open("data/analysis.json", "w", encoding="utf-8") as f:
        json.dump({"campaigns": campaigns, "rings": out}, f, ensure_ascii=False, indent=1)
    nx.write_gml(G, "data/graph.gml")
    print(f"{len(campaigns)} campaigns, {len(out)} rings -> data/analysis.json")
    return reports, camp_of, G, out


if __name__ == "__main__":
    run()
