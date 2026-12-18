"""Module 5: weekly report (authorities / wallet companies ke liye). Numbers masked."""
import datetime
import json
import os
import extract

with open("data/analysis.json", encoding="utf-8") as f:
    a = json.load(f)

L = [
    f"# BEHROOPIA Weekly Threat Report ({datetime.date.today()})",
    "",
    "**TLP:AMBER** - sirf authorities aur wallet companies ke liye. Detected rings investigative leads hain, gunah ya malkiyat ka saboot nahi.",
    "",
]
strong = [r for r in a["rings"] if r["reports"] >= 3]
L += [
    f"- Campaigns detected: {len(a['campaigns'])}",
    f"- Rings with 3+ independent reports: {len(strong)}",
    "",
]
for r in strong:
    strength = r.get("evidence_strength", "Unknown")
    score = r.get("evidence_score", "-")
    L += [
        f"## {r['ring_id']} (Evidence: {strength}, score {score})",
        f"- Independent reports: {r['reports']} | Campaigns linked: {len(r['campaigns'])}",
        "- Mule wallets to review (masked): " + (", ".join(extract.mask(w) for w in r.get("wallets", [])) or "none"),
        "- Phishing links (defanged): " + (", ".join(extract.defang(u) for u in r.get("urls", [])) or "none"),
        "- Contact numbers seen (weak/disposable SIMs): " + str(len(r.get("phones", []))),
        "- TTPs: " + "; ".join(f"{t}: " + ", ".join(x["id"] for x in v) for t, v in r.get("ttps", {}).items()),
    ]
    for exp in r.get("evidence_explanations", [])[:4]:
        L.append(f"  - {exp}")
    L.append("")

L += [
    "## Recommendation",
    "Contact numbers badalna aasaan hai; wallets par action zyada asar karega (Pyramid of Pain). "
    "All links and associations are investigative leads requiring provider verification.",
]
os.makedirs("out", exist_ok=True)
with open("out/weekly_report.md", "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("out/weekly_report.md bana")
