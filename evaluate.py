"""Naapne wali evaluation: extraction, clustering aur ring recovery ground truth ke khilaf.
Ground truth: generate_data.py ke planted wallets/campaigns. (Synthetic data par; asli data par numbers badal sakte hain.)"""
import collections, json, os
from math import comb
import extract

TRUTH_WALLETS = {k: set(v) for k, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ground_truth.json"))).items()}

def run(verbose=True):
    reps = json.load(open("data/extracted.json", encoding="utf-8"))
    ana = json.load(open("data/analysis.json"))
    synth = [r for r in reps if r["truth"] in TRUTH_WALLETS]
    # 1) wallet extraction: har synthetic report mein planted wallet mila? aur koi ghalat wallet nahi?
    tp = fp = fn = 0
    for r in synth:
        got = {w["number"] for w in r["wallets"]}; exp = TRUTH_WALLETS[r["truth"]]
        hit = got & exp; tp += len(hit); fp += len(got - exp); fn += 1 if not hit else 0
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = sum(1 for r in synth if {w["number"] for w in r["wallets"]} & TRUTH_WALLETS[r["truth"]]) / len(synth) if synth else 0.0
    # 2) campaign purity
    camp_of = {rid: c["id"] for c in ana["campaigns"] for rid in c["report_ids"]}
    cl = collections.defaultdict(list)
    for r in reps: cl[camp_of[r["id"]]].append(r["truth"])
    purity = sum(collections.Counter(v).most_common(1)[0][1] for v in cl.values()) / len(reps) if reps else 0.0
    gang = lambda t: "AB" if t in ("A", "B") else t
    ring_of = {i: r["ring_id"] for r in ana["rings"] for i in r["report_ids"]}
    cell = collections.Counter((gang(r["truth"]), ring_of.get(r["id"])) for r in synth)
    planted, found = collections.Counter(), collections.Counter()
    for (g, f), n in cell.items(): planted[g] += n; found[f] += n
    home = {g: {f for (gg, f) in cell if gg == g} for g in planted}
    alone = [g for g in planted if len(home[g]) == 1 and None not in home[g] and not any(home[g] & home[o] for o in planted if o != g)]
    pairs = sum(comb(n, 2) for (g, f), n in cell.items() if f)
    noise_in = sum(1 for r in reps if r["truth"] == "noise" and r["id"] in ring_of)
    res = {"wallet_precision": round(prec, 3), "wallet_recall_per_report": round(rec, 3), "campaign_purity": round(purity, 3),
           "A_and_B_merged_into_one_ring": len(home.get("AB", ())) == 1, "C_kept_separate": "C" in alone,
           "copycat_script_kept_separate": "K" in alone, "shared_phone_kept_separate": "E" in alone and "L" in alone,
           "planted_gangs": len(planted), "gangs_recovered_exactly": len(alone),
           "ring_pair_precision": round(pairs / max(1, sum(comb(n, 2) for f, n in found.items() if f)), 3),
           "ring_pair_recall": round(pairs / max(1, sum(comb(n, 2) for n in planted.values())), 3),
           "lone_scams_wrongly_in_rings": noise_in}
    if verbose: print(json.dumps(res, indent=1))
    return res

def robustness():
    """Number ke alag alag likhne ke tareeqe ek hi number banate hain?"""
    variants = ["0345-5550102", "03455550102", "+92 345 5550102", "0092-345-5550102", "0345 555 0102", "۰۳۴۵-۵۵۵۰۱۰۲"]
    out = {}
    for v in variants:
        e = extract.extract_rules("Fee 2000 Easypaisa " + v + " par bhejein")
        out[v] = e["wallets"][0]["number"] if e["wallets"] else None
    ok = len(set(out.values())) == 1
    print("Number format robustness:", "PASS" if ok else "FAIL"); print(json.dumps(out, ensure_ascii=False, indent=1))
    return ok

if __name__ == "__main__":
    run(); robustness()
