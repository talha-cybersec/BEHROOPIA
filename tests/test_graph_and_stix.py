import json

import graph_viz
import stix_export


def _sample_ring_and_maps():
    reps = [
        {
            "id": "R1",
            "text": "JazzCash inaam fee 2000 to 0300-5550101. Call 0399-5550999 Link: https://scam-link.xyz",
            "source": "sms",
            "date": "2026-12-01",
            "wallets": [{"number": "03005550101", "provider": "JazzCash"}],
            "urls": ["scam-link.xyz"],
            "phones": ["03995550999"],
        },
        {
            "id": "R2",
            "text": "JazzCash prize fee 3000 to 0300-5550101. Call 0399-5550999",
            "source": "discord-text",
            "date": "2026-12-02",
            "wallets": [{"number": "03005550101", "provider": "JazzCash"}],
            "urls": [],
            "phones": ["03995550999"],
        },
    ]
    camps = [{"id": "camp0", "name": "JazzCash - fake prize", "reports": 2, "report_ids": ["R1", "R2"]}]
    ring = {
        "ring_id": "RING-01",
        "campaigns": ["camp0"],
        "wallets": ["03005550101"],
        "urls": ["scam-link.xyz"],
        "phones": ["03995550999"],
        "report_ids": ["R1", "R2"],
        "reports": 2,
        "evidence_strength": "Moderate",
        "evidence_score": 3.45,
        "relationships": [
            {
                "indicator": "0300XXX0101",
                "kind": "wallet",
                "relation_type": "shared_wallet",
                "weight": 1.0,
                "supporting_reports": 2,
                "supporting_campaigns": 1,
                "strength": "Moderate",
                "explanation": "Masked wallet 0300XXX0101 appears in 2 independent reports.",
            }
        ],
        "ttps": {"Pretext": [{"id": "PK-PT01", "name": "Wallet company impersonation"}]},
    }
    return ring, {r["id"]: r for r in reps}, {c["id"]: c for c in camps}


def test_graph_nodes_edges_colors_and_masking():
    ring, rep_by_id, camp_by_id = _sample_ring_and_maps()
    G = graph_viz.build_ring_subgraph(
        ring,
        rep_by_id,
        camp_by_id,
        include_types=("campaign", "report", "wallet", "url", "phone"),
    )
    kinds = {d["kind"] for _, d in G.nodes(data=True)}
    assert kinds == {"campaign", "report", "wallet", "url", "phone"}

    colors_by_kind = {d["kind"]: d["color"] for _, d in G.nodes(data=True)}
    assert colors_by_kind["campaign"] == graph_viz.NODE_COLORS["campaign"]
    assert colors_by_kind["report"] == graph_viz.NODE_COLORS["report"]
    assert colors_by_kind["wallet"] == graph_viz.NODE_COLORS["wallet"]
    assert colors_by_kind["url"] == graph_viz.NODE_COLORS["url"]
    assert colors_by_kind["phone"] == graph_viz.NODE_COLORS["phone"]

    # Weak phone edges must be dashed; wallet edges must be solid
    phone_edges = [d for _, _, d in G.edges(data=True) if d.get("relation_type") == "report_uses_phone"]
    wallet_edges = [d for _, _, d in G.edges(data=True) if d.get("relation_type") == "report_uses_wallet"]
    assert phone_edges and all(e["dashes"] is True for e in phone_edges)
    assert wallet_edges and all(e["dashes"] is False for e in wallet_edges)

    html = graph_viz.render_pyvis_html(G)
    assert "0300XXX0101" in html
    assert "0399XXX0999" in html
    assert "scam-link[.]xyz" in html
    # Raw phone/wallet numbers must never leak into the rendered HTML
    assert "03005550101" not in html
    assert "03995550999" not in html
    assert "0300-5550101" not in html
    assert "0399-5550999" not in html


def test_graph_filtering_and_empty_handling():
    ring, rep_by_id, camp_by_id = _sample_ring_and_maps()
    G_no_reports = graph_viz.build_ring_subgraph(
        ring, rep_by_id, camp_by_id, include_types=("campaign", "wallet")
    )
    assert {d["kind"] for _, d in G_no_reports.nodes(data=True)} == {"campaign", "wallet"}
    assert G_no_reports.number_of_edges() == 1

    G_empty = graph_viz.build_ring_subgraph(None, rep_by_id, camp_by_id)
    assert G_empty.number_of_nodes() == 0
    assert graph_viz.render_pyvis_html(G_empty) == ""


def test_node_inspector_returns_connected_reports_and_indicators():
    ring, rep_by_id, camp_by_id = _sample_ring_and_maps()
    G = graph_viz.build_ring_subgraph(ring, rep_by_id, camp_by_id)
    wal_nid = next(n for n, d in G.nodes(data=True) if d["kind"] == "wallet")
    info = graph_viz.inspect_node(G, wal_nid)
    assert info["kind"] == "wallet"
    assert len(info["connected_reports"]) == 2
    assert all("0300-5550101" not in r["Masked Excerpt"] for r in info["connected_reports"])


def test_stix_export_masks_indicators_and_includes_custom_observables(tmp_path):
    ring, _, _ = _sample_ring_and_maps()
    out_path = tmp_path / "RING-01_stix_bundle.json"
    written = stix_export.export(ring, path=str(out_path))
    assert written == str(out_path)

    raw_text = out_path.read_text(encoding="utf-8")
    assert "03005550101" not in raw_text
    assert "03995550999" not in raw_text
    assert "0300XXX0101" in raw_text
    assert "0399XXX0999" in raw_text
    assert "scam-link[.]xyz" in raw_text

    bundle = json.loads(raw_text)
    types = {obj["type"] for obj in bundle["objects"]}
    assert "marking-definition" in types
    assert "x-mobile-wallet-account" in types
    assert "x-phone-number" in types
    assert "indicator" in types
    assert "grouping" in types
