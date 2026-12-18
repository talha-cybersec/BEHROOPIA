"""Asli (public) datasets par checker ka imtihaan.
  1) datasets/phishing_dataset_1000.xlsx  : Roman Urdu, Labels 1=scam 0=asli, Source_Type
  2) datasets/sms_rafiyz.csv              : github.com/rafiyz/Spam-SMS (Fraud / Promotional / Normal, zyada tar English)
Ye datasets pipeline/graph mein NAHI jaate; sirf naapne ke liye hain (leakage nahi: checker ka reference data alag hai).
Dataset files repo mein shamil nahi hain; datasets/README.md dekhein.
Credit: github.com/rafiyz/Spam-SMS
Chalane ke liye:  python dataset_eval.py"""
import json, os, collections, functools
import pandas as pd
import hashlib
import checker, checker_baseline, extract, re

PHISH = "datasets/phishing_dataset_1000.xlsx"
SMS = "datasets/sms_rafiyz.csv"

def safe_example(t):
    """Misal dikhane se pehle: lambe numbers chhupao aur links be-kaar karo."""
    t = re.sub(r"\d[\d -]{6,}\d", lambda m: m.group()[:4] + "XXX" + m.group()[-2:], extract.ascii_digits(t))
    return extract.defang_links(t)[:140]

def load_phishing():
    d = pd.read_excel(PHISH).dropna(subset=["Raw_text"]).drop_duplicates("Raw_text")
    return [{"text": str(t), "y": int(y), "group": str(g)} for t, y, g in zip(d["Raw_text"], d["Labels"], d["Source_Type"])]

def load_sms():
    s = pd.read_csv(SMS, header=0, names=["label", "text"], on_bad_lines="skip").dropna()
    s = s[s["label"].str.lower() != "label"].drop_duplicates("text")        # header aur dohraye hue messages hatao
    return [{"text": str(t), "y": 1 if l.strip().lower() == "fraud" else 0, "group": l.strip()} for l, t in zip(s["label"], s["text"])]

def _cached_checker():
    checker.load = functools.lru_cache(maxsize=1)(checker.load)

def evaluate(rows, check=None):
    check = check or (lambda t: checker.check(t)["is_scam"])
    tp = fp = tn = fn = 0; by = collections.defaultdict(lambda: [0, 0]); fps, fns = [], []
    for r in rows:
        p = bool(check(r["text"]))
        by[r["group"]][0] += 1; by[r["group"]][1] += int(p)          # group mein se kitne ko scam kaha
        if r["y"] and p: tp += 1
        elif r["y"] and not p: fn += 1; fns.append(r)
        elif not r["y"] and p: fp += 1; fps.append(r)
        else: tn += 1
    prec = tp / (tp + fp) if tp + fp else 0.0; rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"n": len(rows), "scam": tp + fn, "legit": tn + fp, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
            "false_positive_rate": round(fp / (fp + tn), 3) if fp + tn else 0.0,
            "flagged_share_by_group": {g: round(v[1] / v[0], 3) for g, v in sorted(by.items())},
            "group_sizes": {g: v[0] for g, v in sorted(by.items())},
            "fp_examples": [safe_example(x["text"]) for x in fps[:6]], "fn_examples": [safe_example(x["text"]) for x in fns[:6]]}

def split(rows):
    """Pakka (hash-based) 50/50: dev = tuning, test = sirf aakhir mein ek dafa."""
    dev, test = [], []
    for r in rows: (dev if int(hashlib.sha1(r["text"].encode()).hexdigest(), 16) % 2 == 0 else test).append(r)
    return dev, test

def run(save=True):
    _cached_checker(); checker_baseline.load = functools.lru_cache(maxsize=1)(checker_baseline.load)
    new = lambda t: checker.check(t)["is_scam"]; old = lambda t: checker_baseline.check(t)["is_scam"]
    out = {}
    for name, path, loader in (("phishing_dataset_1000 (Roman Urdu)", PHISH, load_phishing), ("rafiyz Spam-SMS (mostly English)", SMS, load_sms)):
        if not os.path.exists(path): continue
        rows = loader(); dev, test = split(rows)
        out[name] = {"baseline_test": evaluate(test, old), "improved_test": evaluate(test, new), "improved_dev": evaluate(dev, new), "n_dev": len(dev), "n_test": len(test)}
    if save:
        os.makedirs("out", exist_ok=True); json.dump(out, open("out/dataset_eval.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out

if __name__ == "__main__":
    res = run(); keys = ("precision", "recall", "f1", "false_positive_rate", "tp", "fp", "tn", "fn")
    for k, v in res.items():
        print("\n==", k, "| dev", v["n_dev"], "| test", v["n_test"], "(test sirf ek dafa)")
        for tag in ("baseline_test", "improved_test", "improved_dev"): print(f"  {tag:14s}", {x: v[tag][x] for x in keys})
