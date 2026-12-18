import analyze


def _rep(rid, text, wallets=None, urls=None, phones=None, tricks=None, asks=None, orgs=None):
    return {
        "id": rid,
        "text": text,
        "source": "synthetic",
        "date": "2026-12-10",
        "truth": "synth",
        "wallets": [{"number": w, "provider": "Easypaisa"} for w in (wallets or [])],
        "urls": urls or [],
        "phones": phones or [],
        "tricks": tricks or [],
        "asks": asks or [],
        "orgs": orgs or [],
    }


def test_shared_wallet_and_url_create_explainable_ring():
    reports = [
        _rep("T1", "JazzCash prize fee 2000 send to 03005550101", wallets=["03005550101"], urls=["prize-claim.xyz"], tricks=["fake_prize"], orgs=["JazzCash"], asks=["FEE"]),
        _rep("T2", "JazzCash lucky draw fee 1500 send to 03005550101", wallets=["03005550101"], urls=["prize-claim.xyz"], tricks=["fake_prize"], orgs=["JazzCash"], asks=["FEE"]),
        _rep("T3", "BISP payment fee 3000 send to 03005550101", wallets=["03005550101"], tricks=["fake_govt_payment"], orgs=["BISP"], asks=["FEE"]),
    ]
    campaigns, rings, _, _ = analyze.analyze_reports(reports)
    assert len(campaigns) >= 1
    assert len(rings) == 1

    ring = rings[0]
    assert ring["ring_id"] == "RING-01"
    assert "confidence" not in ring
    assert ring["evidence_strength"] in ("Strong", "Moderate", "Weak")
    assert ring["evidence_score"] > 0
    assert ring["evidence_breakdown"]["shared_wallet_links"] == 1
    assert ring["evidence_breakdown"]["shared_url_links"] == 1
    assert ring["evidence_breakdown"]["independent_reports"] == 3
    assert any("0300XXX0101" in exp for exp in ring["evidence_explanations"])
    assert "lead" in ring["lead_disclaimer"].lower()
    rel_types = {r["relation_type"] for r in ring["relationships"]}
    assert "shared_wallet" in rel_types
    assert "shared_url" in rel_types


def test_single_shared_phone_does_not_merge_unrelated_reports():
    # Two completely distinct reports sharing only a phone number must NOT form a fraud ring.
    reports = [
        _rep("P1", "BISP imdad registration fee 2000 send to 03005551111", wallets=["03005551111"], phones=["03995550001"], orgs=["BISP"]),
        _rep("P2", "PTA SIM block verification fee 1500 send to 03455552222", wallets=["03455552222"], phones=["03995550001"], orgs=["PTA"]),
    ]
    _, rings, _, _ = analyze.analyze_reports(reports)
    assert rings == []


def test_unrelated_reports_with_distinct_wallets_stay_separate():
    reports = [
        _rep("A1", "JazzCash prize 50000 fee 2000 to 03005551001", wallets=["03005551001"], urls=["a-prize.xyz"]),
        _rep("A2", "JazzCash prize 75000 fee 2500 to 03005551001", wallets=["03005551001"], urls=["a-prize.xyz"]),
        _rep("B1", "Easypaisa account block unblock fee 1500 to 03335552002", wallets=["03335552002"], urls=["b-unblock.online"]),
        _rep("B2", "Easypaisa account suspend unblock fee 2000 to 03335552002", wallets=["03335552002"], urls=["b-unblock.online"]),
    ]
    _, rings, _, _ = analyze.analyze_reports(reports)
    assert len(rings) == 2
    wallet_sets = [set(r["wallets"]) for r in rings]
    assert {"03005551001"} in wallet_sets
    assert {"03335552002"} in wallet_sets


def test_incomplete_or_missing_indicators_handled_gracefully():
    camps0, rings0, camp_of0, G0 = analyze.analyze_reports([])
    assert camps0 == []
    assert rings0 == []
    assert camp_of0 == {}
    assert G0.number_of_nodes() == 0

    single = [{"id": "ONLY1", "text": "   "}]
    camps, rings, _, G = analyze.analyze_reports(single)
    assert len(camps) == 1
    assert rings == []
    assert G.number_of_nodes() >= 1
