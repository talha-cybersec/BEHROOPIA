"""Pyramid of Pain simulation: kitne indicators block karke kitne % reports ka rasta band hota hai?
Phone block: scammer naya SIM leta hai (asaan). Wallet block: cash-out ka rasta band (mushkil badalna).
Metric: 'k indicators block karne par kitne % reports covered' aur '90% cover karne ko kitne indicators chahiye'."""
import json, collections

def run(verbose=True):
    reps = json.load(open("data/extracted.json", encoding="utf-8"))
    scam = [r for r in reps if r["truth"] not in ("public",) and (r["wallets"] or r["phones"])]
    def cover(key):
        cnt = collections.Counter(); rep_of = collections.defaultdict(set)
        for r in scam:
            items = {w["number"] for w in r["wallets"]} if key == "wallet" else set(r["phones"])
            for i in items: rep_of[i].add(r["id"])
        covered, order, curve = set(), [], []
        for _ in range(len(rep_of)):
            best = max(rep_of, key=lambda i: len(rep_of[i] - covered))
            if not rep_of[best] - covered: break
            covered |= rep_of[best]; order.append(best); curve.append(round(100 * len(covered) / len(scam), 1))
        return order, curve
    po, pc = cover("phone"); wo, wc = cover("wallet")
    def need(curve, pct=90): return next((i + 1 for i, v in enumerate(curve) if v >= pct), len(curve))
    res = {"reports_considered": len(scam), "phone_indicators_total": len(po), "wallet_indicators_total": len(wo),
           "phones_needed_for_90pct": need(pc), "wallets_needed_for_90pct": need(wc),
           "top3_phones_cover_pct": pc[min(2, len(pc) - 1)] if pc else 0.0, "top3_wallets_cover_pct": wc[min(2, len(wc) - 1)] if wc else 0.0,
           "phone_curve": pc[:15], "wallet_curve": wc[:15]}
    if verbose: print(json.dumps(res, indent=1))
    return res

if __name__ == "__main__": run()
