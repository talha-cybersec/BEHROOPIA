"""Scale test: hazaron nakli reports par poora pipeline (extraction -> clustering -> graph -> rings).
Ye asli data nahi hai. Maqsad: (1) pipeline hazaron reports sambhalta hai? (2) planted rings wapas milti hain?
Do mode:
  distinct : har gang ki apni script (aasan)
  shared   : bohat si gangs ek jaisi script copy karti hain (mushkil: script-share se rings ghalat jud sakti hain)
Chalane ke liye:  python scale.py            (3000 reports)
                  python scale.py 5000"""
import json, random, sys, time, collections, os
import extract, analyze

OPEN = ["Mubarak ho!", "Congratulations!", "Alert!", "Zaroori khabar:", "Aap ke liye khushkhabri:", "Urgent:"]
BODY = ["Aap ka JazzCash lucky draw mein {amt} ka inaam nikla hai", "BISP ki taraf se {amt} ka imdad payment manzoor hua hai",
        "Aap ka Easypaisa account block hone wala hai", "Ghar baithe job offer: rozana {amt} kamayein",
        "PTA ki taraf se aap ki SIM block ho jayegi", "Army welfare scheme se aap ka inaam nikla hai",
        "Your wallet prize of Rs {amt} is ready", "Bank officer bol raha hoon, aap ke card par shubha activity hai"]
ASK = ["Apna OTP bata dein", "CNIC aur PIN bhejein", "Code verify karwayein", "Documents ki tasdeeq karein", ""]
PAY = ["Fee {fee} {wn} {w} par bhejein", "Processing fee {fee} {w} ({wn}) mein jama karwaein", "Send Rs {fee} to {wn} {w}", "Charges {fee} {wn} account {w}"]
CALL = ["Call {n}", "Rabta: {n}", "Number {n}", "Contact {n}"]
TLDS = ["xyz", "top", "site", "online", "info", "click"]
WORDS = ["claim", "prize", "verify", "bonus", "paisa", "inaam", "support", "unblock", "bisp", "jazz", "easy"]

def fmt(prefix, serial):  # 555 pattern: clearly fake, format 03XX-555XXXX
    return f"03{prefix}{serial % 10}-555{serial // 10:04d}"

def make_dataset(n=3000, n_rings=40, mode="distinct", seed=1):
    rnd = random.Random(seed); reports, truth = [], {}
    # har ring: wallets, phones, links, scripts
    used_wallet, used_phone = set(), set()
    def uniq(pool, prefixes):
        while True:
            x = fmt(rnd.choice(prefixes), rnd.randint(0, 9999))
            if x not in pool: pool.add(x); return x
    shared_scripts = [(rnd.choice(OPEN), rnd.choice(BODY), rnd.choice(ASK), rnd.choice(PAY), rnd.choice(CALL)) for _ in range(6)]
    rings = []
    for k in range(n_rings):
        if mode == "distinct":
            scripts = [(rnd.choice(OPEN), rnd.choice(BODY), rnd.choice(ASK), rnd.choice(PAY), rnd.choice(CALL)) for _ in range(rnd.randint(1, 2))]
        else:
            scripts = rnd.sample(shared_scripts, rnd.randint(1, 2))
        rings.append({"wallets": [uniq(used_wallet, "0134") for _ in range(rnd.randint(2, 4))],
                      "phones": [uniq(used_phone, "0134") for _ in range(rnd.randint(5, 12))],
                      "urls": [f"{rnd.choice(WORDS)}-{rnd.choice(WORDS)}{rnd.randint(1, 99)}.{rnd.choice(TLDS)}" for _ in range(rnd.randint(1, 2))],
                      "scripts": scripts})
    n_noise = int(n * 0.2); n_ring_reports = n - n_noise
    def build(script, wallet, phone, url):
        o, b, a, p, c = script
        parts = [o, b.format(amt=rnd.choice(["50,000", "1 lakh", "25,000"])) + ".", a + ("." if a else ""),
                 p.format(fee=rnd.choice(["1500", "2000", "3000"]), wn=rnd.choice(["JazzCash", "Easypaisa"]), w=wallet), c.format(n=phone)]
        if url and rnd.random() < 0.5: parts.append(f"Link: https://{url}/x")
        return " ".join(x for x in parts if x)
    for i in range(n_ring_reports):
        k = rnd.randrange(n_rings); r = rings[k]
        txt = build(rnd.choice(r["scripts"]), rnd.choice(r["wallets"]), rnd.choice(r["phones"]), rnd.choice(r["urls"]))
        reports.append({"id": f"S{i:05d}", "text": txt, "source": "synthetic", "date": "2026-11-15"}); truth[f"S{i:05d}"] = k
    for j in range(n_noise):   # akeli scams: apna wallet, apna phone
        i = n_ring_reports + j
        txt = build(rnd.choice(shared_scripts), uniq(used_wallet, "0134"), uniq(used_phone, "0134"), None)
        reports.append({"id": f"S{i:05d}", "text": txt, "source": "synthetic", "date": "2026-11-15"}); truth[f"S{i:05d}"] = -1
    rnd.shuffle(reports)
    return reports, truth, rings

def run(n=3000, n_rings=40, mode="distinct", verbose=True):
    reports, truth, rings = make_dataset(n, n_rings, mode)
    t0 = time.time()
    ext = []
    for r in reports:
        e = extract.extract_rules(r["text"]); ext.append({**r, **e})
    t_ext = time.time() - t0; t1 = time.time()
    lab = analyze.cluster_scripts(ext)
    camp_of = {r["id"]: int(l) for r, l in zip(ext, lab)}
    t_clu = time.time() - t1; t2 = time.time()
    G = analyze.build_graph(ext, camp_of)
    found = analyze.find_rings(G)
    t_gr = time.time() - t2
    # har report kis found ring mein? (uske wallet ya link se)
    ring_of = {}
    for idx, comm in enumerate(found):
        for node in comm: ring_of[node] = idx
    rep_ring = {}
    for r in ext:
        keys = [w["number"] for w in r["wallets"]] + r.get("urls", [])
        hit = [ring_of[k] for k in keys if k in ring_of]
        if hit: rep_ring[r["id"]] = hit[0]
    # pairwise precision/recall (sirf planted-ring reports par): do reports ek hi gang ki hon to ek hi found ring mein hon
    from math import comb
    cont = collections.Counter((truth[r], rep_ring.get(r)) for r in truth if truth[r] >= 0)
    pl = collections.Counter(); fo = collections.Counter()
    for (t, f), c in cont.items(): pl[t] += c; fo[f] += c
    tp = sum(comb(c, 2) for c in cont.values())
    prec = tp / sum(comb(c, 2) for c in fo.values()); rec = tp / sum(comb(c, 2) for c in pl.values())
    fully = sum(1 for t in pl if len({f for (tt, f) in cont if tt == t}) == 1)
    n_found = len({f for (t, f) in cont if f is not None})
    planted_rings_idx = {f for (t, f) in cont if f is not None}
    noise_in_rings = sum(1 for r in truth if truth[r] < 0 and rep_ring.get(r) in planted_rings_idx)   # noise jo kisi asli ring mein ghus gaya
    res = {"mode": mode, "reports": len(reports), "planted_rings": n_rings, "rings_found": n_found,
           "planted_rings_in_one_piece": fully, "pairwise_precision": round(prec, 3), "pairwise_recall": round(rec, 3),
           "noise_reports_wrongly_in_rings": noise_in_rings, "campaigns": len(set(lab)),
           "seconds": {"extract": round(t_ext, 1), "cluster": round(t_clu, 1), "graph": round(t_gr, 1)}}
    if verbose: print(json.dumps(res, indent=1))
    return res

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    out = [run(n, 40, "distinct"), run(n, 40, "shared")]
    os.makedirs("out", exist_ok=True)
    json.dump(out, open("out/scale_results.json", "w"), indent=1)
    print("saved -> out/scale_results.json")
