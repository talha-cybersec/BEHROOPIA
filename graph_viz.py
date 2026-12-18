"""Interactive fraud-ring threat-intelligence graph builder (NetworkX + PyVis).

Visual conventions:
  - Scam campaigns : Blue   (#4da3ff)
  - Reports        : Grey   (#8892a6)
  - Wallets (masked): Red   (#ff5d5d)
  - URLs (defanged): Yellow (#f5b942)
  - Phones (masked): Light grey (#cbd5e1), dashed weak-evidence edges

Sensitive phone/wallet numbers are masked and URLs defanged in all node IDs, labels,
tooltips, and generated HTML.
"""
import collections
import hashlib
import html
import json

import networkx as nx
from pyvis.network import Network

import extract

NODE_COLORS = {
    "campaign": "#4da3ff",
    "report": "#8892a6",
    "wallet": "#ff5d5d",
    "url": "#f5b942",
    "phone": "#cbd5e1",
    "ring": "#2ecc71",
}

NODE_SHAPES = {
    "campaign": "dot",
    "report": "box",
    "wallet": "diamond",
    "url": "square",
    "phone": "triangle",
    "ring": "star",
}


def _safe_id(prefix, raw_value):
    digest = hashlib.sha1(str(raw_value).encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{digest}"


def _mask_text_inline(text):
    return extract.PHONE.sub(lambda m: extract.mask(extract.norm(m.group())), extract.ascii_digits(str(text or "")))


def _esc(s):
    return html.escape(str(s or ""))


def build_ring_subgraph(
    ring,
    rep_by_id,
    camp_by_id,
    include_types=("campaign", "report", "wallet", "url", "phone"),
    min_indicator_reports=1,
):
    """Build a NetworkX graph for a single ring using consistent ring report_ids and masked attributes."""
    G = nx.Graph()
    if not ring:
        return G

    include = set(include_types or ())
    rids = list(ring.get("report_ids") or [])
    if not rids:
        # Fallback if a ring dict omits report_ids
        wset = set(ring.get("wallets") or [])
        uset = set(ring.get("urls") or [])
        for cid in ring.get("campaigns") or []:
            camp = camp_by_id.get(cid, {})
            for rid in camp.get("report_ids", []):
                rep = rep_by_id.get(rid)
                if not rep:
                    continue
                rw = {w.get("number") for w in (rep.get("wallets") or []) if w.get("number")}
                ru = set(rep.get("urls") or [])
                if (rw & wset) or (ru & uset):
                    rids.append(rid)
        rids = sorted(set(rids))

    members = [rep_by_id[rid] for rid in rids if rid in rep_by_id]
    if not members:
        return G

    # Map each report to its campaign within the ring
    rep_to_camp = {}
    for cid in ring.get("campaigns") or []:
        camp = camp_by_id.get(cid, {})
        for rid in camp.get("report_ids", []):
            rep_to_camp[rid] = cid

    # Count supporting reports per indicator within this ring
    w_reps = collections.defaultdict(set)
    w_prov = collections.defaultdict(collections.Counter)
    u_reps = collections.defaultdict(set)
    p_reps = collections.defaultdict(set)
    c_reps = collections.defaultdict(set)

    for rep in members:
        rid = rep["id"]
        cid = rep_to_camp.get(rid)
        if cid:
            c_reps[cid].add(rid)
        for w in rep.get("wallets") or []:
            num = w.get("number")
            if num and (not ring.get("wallets") or num in ring["wallets"]):
                w_reps[num].add(rid)
                if w.get("provider") and w.get("provider") != "Unknown":
                    w_prov[num][w["provider"]] += 1
        for u in rep.get("urls") or []:
            if u and (not ring.get("urls") or u in ring["urls"]):
                u_reps[u].add(rid)
        for p in rep.get("phones") or []:
            if p and (not ring.get("phones") or p in ring["phones"]):
                p_reps[p].add(rid)

    # Add campaign nodes
    if "campaign" in include:
        for cid in ring.get("campaigns") or []:
            camp = camp_by_id.get(cid, {"id": cid, "name": cid, "reports": len(c_reps[cid])})
            n_in_ring = len(c_reps[cid])
            if n_in_ring == 0:
                continue
            nid = _safe_id("camp", cid)
            G.add_node(
                nid,
                kind="campaign",
                label=f"{cid}: {camp.get('name', cid)}",
                display_name=camp.get("name", cid),
                supporting_reports=n_in_ring,
                color=NODE_COLORS["campaign"],
                shape=NODE_SHAPES["campaign"],
                size=18 + min(n_in_ring, 12) * 1.5,
                title=(
                    f"Campaign: {_esc(camp.get('name', cid))} ({_esc(cid)})<br>"
                    f"Supporting reports in ring: {n_in_ring}<br>"
                    "Role: Script-similarity cluster"
                ),
            )

    # Add wallet, URL, phone nodes (respecting min_indicator_reports)
    ind_node_of = {}
    if "wallet" in include:
        for w, wr in sorted(w_reps.items()):
            if len(wr) < min_indicator_reports:
                continue
            masked_w = extract.mask(w)
            prov = w_prov[w].most_common(1)[0][0] if w_prov[w] else "Unknown"
            strength = "Strong" if len(wr) >= 3 else ("Moderate" if len(wr) >= 2 else "Weak")
            nid = _safe_id("wal", w)
            ind_node_of[("wallet", w)] = nid
            G.add_node(
                nid,
                kind="wallet",
                label=masked_w,
                display_name=f"{masked_w} ({prov})",
                provider=prov,
                supporting_reports=len(wr),
                evidence_strength=strength,
                color=NODE_COLORS["wallet"],
                shape=NODE_SHAPES["wallet"],
                size=15 + min(len(wr), 10) * 1.8,
                title=(
                    f"Wallet (masked): {_esc(masked_w)}<br>"
                    f"Provider: {_esc(prov)}<br>"
                    f"Supporting reports: {len(wr)}<br>"
                    f"Evidence strength: {strength} (cash-out indicator)"
                ),
            )

    if "url" in include:
        for u, ur in sorted(u_reps.items()):
            if len(ur) < min_indicator_reports:
                continue
            defanged_u = extract.defang(u)
            strength = "Moderate" if len(ur) >= 2 else "Weak"
            nid = _safe_id("url", u)
            ind_node_of[("url", u)] = nid
            G.add_node(
                nid,
                kind="url",
                label=defanged_u,
                display_name=defanged_u,
                supporting_reports=len(ur),
                evidence_strength=strength,
                color=NODE_COLORS["url"],
                shape=NODE_SHAPES["url"],
                size=14 + min(len(ur), 8) * 1.5,
                title=(
                    f"Phishing URL (defanged): {_esc(defanged_u)}<br>"
                    f"Supporting reports: {len(ur)}<br>"
                    f"Evidence strength: {strength}"
                ),
            )

    if "phone" in include:
        for p, pr in sorted(p_reps.items()):
            if len(pr) < min_indicator_reports:
                continue
            masked_p = extract.mask(p)
            nid = _safe_id("ph", p)
            ind_node_of[("phone", p)] = nid
            G.add_node(
                nid,
                kind="phone",
                label=masked_p,
                display_name=masked_p,
                supporting_reports=len(pr),
                evidence_strength="Weak (corroborating only)",
                color=NODE_COLORS["phone"],
                shape=NODE_SHAPES["phone"],
                size=10 + min(len(pr), 6),
                title=(
                    f"Contact phone (masked): {_esc(masked_p)}<br>"
                    f"Supporting reports: {len(pr)}<br>"
                    "Evidence: Weak / disposable SIM (corroborating only)"
                ),
            )

    # Add report nodes and report->campaign / report->indicator edges
    if "report" in include:
        for rep in members:
            rid = rep["id"]
            nid = _safe_id("rep", rid)
            snippet = _mask_text_inline(rep.get("text", ""))[:140]
            G.add_node(
                nid,
                kind="report",
                label=rid,
                display_name=f"{rid} ({rep.get('source', 'unknown')}, {rep.get('date', '')})",
                date=rep.get("date", ""),
                source=rep.get("source", ""),
                masked_excerpt=snippet,
                color=NODE_COLORS["report"],
                shape=NODE_SHAPES["report"],
                size=11,
                title=(
                    f"Report: {_esc(rid)}<br>"
                    f"Source: {_esc(rep.get('source', ''))} | Date: {_esc(rep.get('date', ''))}<br>"
                    f"Excerpt (masked): {_esc(snippet)}"
                ),
            )
            cid = rep_to_camp.get(rid)
            if cid and "campaign" in include:
                camp_nid = _safe_id("camp", cid)
                if camp_nid in G:
                    G.add_edge(
                        nid,
                        camp_nid,
                        relation_type="report_in_campaign",
                        weight=0.35,
                        color="#4da3ff",
                        width=1.4,
                        dashes=False,
                        title=f"Report {rid} clustered into campaign {cid}",
                    )
            for w in rep.get("wallets") or []:
                wnum = w.get("number")
                w_nid = ind_node_of.get(("wallet", wnum))
                if w_nid:
                    n_sup = len(w_reps[wnum])
                    G.add_edge(
                        nid,
                        w_nid,
                        relation_type="report_uses_wallet",
                        weight=1.0,
                        color="#ff5d5d",
                        width=2.0 + min(n_sup, 6) * 0.4,
                        dashes=False,
                        title=f"Strong wallet link: {rid} -> {extract.mask(wnum)} ({n_sup} supporting reports)",
                    )
            for u in rep.get("urls") or []:
                u_nid = ind_node_of.get(("url", u))
                if u_nid:
                    n_sup = len(u_reps[u])
                    G.add_edge(
                        nid,
                        u_nid,
                        relation_type="report_uses_url",
                        weight=0.8,
                        color="#f5b942",
                        width=1.8 + min(n_sup, 5) * 0.3,
                        dashes=False,
                        title=f"URL link: {rid} -> {extract.defang(u)} ({n_sup} supporting reports)",
                    )
            for p in rep.get("phones") or []:
                p_nid = ind_node_of.get(("phone", p))
                if p_nid:
                    n_sup = len(p_reps[p])
                    G.add_edge(
                        nid,
                        p_nid,
                        relation_type="report_uses_phone",
                        weight=0.2,
                        color="#94a3b8",
                        width=1.0,
                        dashes=True,
                        title=f"Weak phone link (corroborating only): {rid} -> {extract.mask(p)} ({n_sup} reports)",
                    )
    elif "campaign" in include:
        # When report nodes are filtered out, connect campaigns directly to indicators with report-count weights
        camp_ind_counts = collections.Counter()
        for rep in members:
            cid = rep_to_camp.get(rep["id"])
            if not cid:
                continue
            for w in rep.get("wallets") or []:
                if w.get("number") and ("wallet", w["number"]) in ind_node_of:
                    camp_ind_counts[(cid, ("wallet", w["number"]))] += 1
            for u in rep.get("urls") or []:
                if u and ("url", u) in ind_node_of:
                    camp_ind_counts[(cid, ("url", u))] += 1
            for p in rep.get("phones") or []:
                if p and ("phone", p) in ind_node_of:
                    camp_ind_counts[(cid, ("phone", p))] += 1
        for (cid, ind_key), cnt in camp_ind_counts.items():
            camp_nid = _safe_id("camp", cid)
            ind_nid = ind_node_of[ind_key]
            if camp_nid not in G or ind_nid not in G:
                continue
            kind = ind_key[0]
            color = {"wallet": "#ff5d5d", "url": "#f5b942", "phone": "#94a3b8"}[kind]
            G.add_edge(
                camp_nid,
                ind_nid,
                relation_type=f"campaign_links_{kind}",
                weight={"wallet": 1.0, "url": 0.8, "phone": 0.2}[kind],
                color=color,
                width=1.0 if kind == "phone" else 1.8 + min(cnt, 6) * 0.4,
                dashes=(kind == "phone"),
                title=f"{cid} -> {G.nodes[ind_nid]['label']} ({cnt} supporting reports)",
            )

    return G


def build_overview_graph(rings, rep_by_id, camp_by_id, min_indicator_reports=1):
    """All rings on one canvas: every island is one ring (campaigns, wallets and URLs only)."""
    out = nx.Graph()
    for ring in rings or []:
        G = build_ring_subgraph(ring, rep_by_id, camp_by_id, include_types=("campaign", "wallet", "url"), min_indicator_reports=min_indicator_reports)
        rid = ring["ring_id"]
        hub = f"ring_{rid}"
        G = nx.relabel_nodes(G, {n: f"{rid}_{n}" for n in G})
        for _, d in G.nodes(data=True):
            d["title"] = f"{rid}<br>{d.get('title', '')}"
        camps = [n for n, d in G.nodes(data=True) if d["kind"] == "campaign"]
        G.add_node(hub, kind="ring", label=rid, display_name=rid, supporting_reports=ring.get("reports", 0), evidence_strength=ring.get("evidence_strength"),
                   color=NODE_COLORS["ring"], shape=NODE_SHAPES["ring"], size=26 + min(ring.get("reports", 0), 30) * 0.5,
                   title=f"{rid}<br>{ring.get('reports', 0)} reports, {len(ring.get('wallets', []))} wallets<br>Evidence: {_esc(ring.get('evidence_strength'))}")
        for c in camps:
            G.add_edge(hub, c, relation_type="ring_contains", color="#2ecc71", width=1.2, dashes=False, title=f"{c} in {rid}")
        out = nx.compose(out, G)
    return out


def render_pyvis_html(G, height="560px", fit=False):
    """Render a NetworkX ring subgraph into interactive PyVis HTML with click-inspection."""
    if G.number_of_nodes() == 0:
        return ""

    net = Network(
        height=height,
        width="100%",
        bgcolor="#0e1117",
        font_color="#e8ecf3",
        cdn_resources="in_line",
    )
    net.set_options(json.dumps({
        "nodes": {
            "font": {"color": "#e8ecf3", "size": 13},
            "borderWidth": 1.5,
            "borderWidthSelected": 3,
        },
        "edges": {
            "smooth": {"type": "dynamic"},
        },
        "physics": {
            "enabled": True,
            "barnesHut": {
                "gravitationalConstant": -2200 if fit else -6500,
                "centralGravity": 0.9 if fit else 0.3,
                "springLength": 70 if fit else 145,
                "springConstant": 0.04,
                "damping": 0.2,
            },
            "stabilization": {"iterations": 120},
        },
        "interaction": {
            "dragNodes": True,
            "dragView": True,
            "zoomView": True,
            "hover": True,
            "navigationButtons": True,
            "keyboard": True,
            "tooltipDelay": 100,
        },
    }))

    node_meta = {}
    for nid, d in G.nodes(data=True):
        net.add_node(
            nid,
            label=d.get("label", nid),
            title=d.get("title", ""),
            color=d.get("color", "#8892a6"),
            shape=d.get("shape", "dot"),
            size=d.get("size", 14),
            font={"color": "#e8ecf3", "size": 30 if d.get("kind") == "ring" else 13},
        )
        neighbors = [G.nodes[nb].get("label", nb) for nb in G.neighbors(nid)]
        node_meta[nid] = {
            "kind": d.get("kind", ""),
            "label": d.get("display_name") or d.get("label", nid),
            "supporting_reports": d.get("supporting_reports"),
            "strength": d.get("evidence_strength"),
            "excerpt": d.get("masked_excerpt"),
            "neighbors": neighbors[:15],
        }

    for u, v, d in G.edges(data=True):
        net.add_edge(
            u,
            v,
            color=d.get("color", "#5a6478"),
            width=d.get("width", 1.5),
            dashes=bool(d.get("dashes", False)),
            title=d.get("title", ""),
        )

    raw_html = net.generate_html()
    inspector_snippet = f"""
<div id="behroopia-inspector" style="background:#171c26;border:1px solid #262d3b;border-radius:10px;padding:10px 14px;margin-top:8px;color:#e8ecf3;font-family:sans-serif;font-size:13px;">
  <strong>Node Inspector:</strong> Click any node above to inspect its connected reports and indicators (sensitive numbers masked).
</div>
<script>
(function() {{
  var meta = {json.dumps(node_meta)};
  function attach() {{
    if (typeof network === "undefined") {{ setTimeout(attach, 150); return; }}
    if ({str(fit).lower()}) {{ setTimeout(function() {{ network.fit(); }}, 1500); setTimeout(function() {{ network.fit(); }}, 5000); }}
    network.on("click", function(params) {{
      var box = document.getElementById("behroopia-inspector");
      if (!params.nodes || !params.nodes.length) return;
      var info = meta[params.nodes[0]];
      if (!info) return;
      var html = "<strong>[" + info.kind.toUpperCase() + "] " + info.label + "</strong>";
      if (info.supporting_reports !== null && info.supporting_reports !== undefined) {{
        html += " &nbsp;|&nbsp; Supporting reports: <b>" + info.supporting_reports + "</b>";
      }}
      if (info.strength) {{
        html += " &nbsp;|&nbsp; Evidence: <b>" + info.strength + "</b>";
      }}
      if (info.excerpt) {{
        html += "<br><span style='color:#94a3b8'>Masked excerpt: " + info.excerpt + "</span>";
      }}
      if (info.neighbors && info.neighbors.length) {{
        html += "<br><span style='color:#cbd5e1'>Connected (" + info.neighbors.length + "): " + info.neighbors.join(", ") + "</span>";
      }}
      box.innerHTML = html;
    }});
  }}
  attach();
}})();
</script>
"""
    if "</body>" in raw_html:
        return raw_html.replace("</body>", inspector_snippet + "\n</body>")
    return raw_html + inspector_snippet


def inspect_node(G, node_id):
    """Return structured inspection summary for a node in the ring subgraph (all values masked)."""
    if node_id not in G:
        return None
    d = G.nodes[node_id]
    connected_reports = []
    connected_indicators = []
    connected_campaigns = []
    for nb in G.neighbors(node_id):
        nd = G.nodes[nb]
        edge = G.edges[node_id, nb]
        kind = nd.get("kind")
        if kind == "report":
            connected_reports.append({
                "Report": nd.get("label", nb),
                "Date": nd.get("date", ""),
                "Source": nd.get("source", ""),
                "Relation": edge.get("relation_type", ""),
                "Masked Excerpt": nd.get("masked_excerpt", ""),
            })
        elif kind == "campaign":
            connected_campaigns.append({
                "Campaign": nd.get("label", nb),
                "Supporting Reports": nd.get("supporting_reports", 0),
            })
        else:
            connected_indicators.append({
                "Type": kind,
                "Indicator": nd.get("display_name") or nd.get("label", nb),
                "Evidence": nd.get("evidence_strength", ""),
                "Supporting Reports": nd.get("supporting_reports", 0),
            })
    return {
        "node_id": node_id,
        "kind": d.get("kind"),
        "label": d.get("display_name") or d.get("label", node_id),
        "supporting_reports": d.get("supporting_reports"),
        "evidence_strength": d.get("evidence_strength"),
        "connected_reports": connected_reports,
        "connected_indicators": connected_indicators,
        "connected_campaigns": connected_campaigns,
    }


def ring_evidence_rows(ring):
    """Return masked, user-ready evidence summary rows for a ring."""
    rows = []
    for rel in ring.get("relationships") or []:
        rows.append({
            "Type": rel.get("kind", ""),
            "Indicator (masked/defanged)": rel.get("indicator", ""),
            "Relation": rel.get("relation_type", ""),
            "Evidence Strength": rel.get("strength", ""),
            "Weight": rel.get("weight", 0.0),
            "Supporting Reports": rel.get("supporting_reports", 0),
            "Campaigns": rel.get("supporting_campaigns", 0),
            "Explanation": rel.get("explanation", ""),
        })
    return rows
