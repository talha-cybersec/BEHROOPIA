"""Module 4: STIX 2.1 export + custom extension (phone-number, mobile-wallet-account).
Note: STIX 2.1 mein phone/wallet ka standard object nahi hai -> custom objects."""
import json
import os
from stix2 import Bundle, CustomObservable, Grouping, Identity, Indicator, TLP_AMBER, URL as StixURL
from stix2.properties import StringProperty

import analyze
import extract


@CustomObservable("x-phone-number", [("value", StringProperty(required=True)),
                                     ("country_code", StringProperty())])
class PhoneNumber:
    pass


@CustomObservable("x-mobile-wallet-account", [("value", StringProperty(required=True)),
                                              ("provider", StringProperty())])
class WalletAccount:
    pass


def _stix_ordinal_confidence(ring):
    """Map transparent evidence_strength tier to STIX 2.1 ordinal 0-100 scale (not calibrated probability)."""
    strength = ring.get("evidence_strength")
    if strength in analyze.STIX_ORDINAL_MAP:
        return analyze.STIX_ORDINAL_MAP[strength]
    if "confidence" in ring:
        return int(round(float(ring["confidence"]) * 100))
    return 50


def export(ring, path=None):
    me = Identity(name="BEHROOPIA", identity_class="system")
    objs, refs = [me], []
    wallets = ring.get("wallets") or []
    phones = ring.get("phones") or []
    urls = ring.get("urls") or []

    for w in wallets:
        o = WalletAccount(value=extract.mask(w), provider="mobile-wallet")
        objs.append(o)
        refs.append(o.id)
    for p in phones:
        o = PhoneNumber(value=extract.mask(p), country_code="PK")
        objs.append(o)
        refs.append(o.id)
    for u in urls:
        o = StixURL(value="hxxps://" + extract.defang(u))
        objs.append(o)
        refs.append(o.id)

    conf = _stix_ordinal_confidence(ring)
    strength = ring.get("evidence_strength", "Moderate")
    if wallets:
        pattern = f"[x-mobile-wallet-account:value = '{extract.mask(wallets[0])}']"
    elif urls:
        pattern = f"[url:value = 'hxxps://{extract.defang(urls[0])}']"
    elif phones:
        pattern = f"[x-phone-number:value = '{extract.mask(phones[0])}']"
    else:
        pattern = f"[x-mobile-wallet-account:value = '{ring['ring_id']}']"

    ind = Indicator(
        name=f"{ring['ring_id']} mule wallets ({strength} evidence)",
        created_by_ref=me.id,
        confidence=conf,
        pattern=pattern,
        pattern_type="stix",
        valid_from="2026-12-01T00:00:00Z",
        object_marking_refs=[TLP_AMBER.id],
        description=(
            f"Investigative lead only (evidence strength: {strength}, "
            f"supporting reports: {ring.get('reports', 0)}; STIX confidence={conf} is an ordinal tier, "
            "not calibrated probability or proof of guilt). Numbers masked."
        ),
    )
    objs.append(ind)
    g = Grouping(
        name=ring["ring_id"],
        context="suspicious-activity",
        created_by_ref=me.id,
        object_refs=refs + [ind.id],
        confidence=conf,
        object_marking_refs=[TLP_AMBER.id],
        labels=[t for t in ring.get("ttps", {})] or ["scam-ring"],
        allow_custom=True,
    )
    objs.append(g)
    b = Bundle(objects=[TLP_AMBER] + objs, allow_custom=True)
    path = path or f"out/{ring['ring_id']}_stix_bundle.json"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(b.serialize(pretty=True))
    return path


if __name__ == "__main__":
    with open("data/analysis.json", encoding="utf-8") as f:
        a = json.load(f)
    for r in a["rings"]:
        if r["reports"] >= 3:
            print("STIX ->", export(r))
