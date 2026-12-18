"""Sab sources ko ek file mein jorta hai: nakli + asli(pseudonymized) + public + bot se aaye reports."""
import datetime
import hashlib
import json
import os
import re


def load(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _norm_hash(text):
    collapsed = re.sub(r"\s+", " ", str(text or "").strip().lower())
    return hashlib.sha256(collapsed.encode("utf-8")).hexdigest()


def run():
    allr = load("data/reports.json") + load("data/real_reports.json") + load("data/public_reports.json")
    seen_sub_hashes = set()
    if os.path.exists("data/submitted.jsonl"):
        sub_idx = 0
        with open("data/submitted.jsonl", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                txt = str(d.get("text", "")).strip()
                if not txt:
                    continue
                h = d.get("text_hash") or _norm_hash(txt)
                if h in seen_sub_hashes:
                    continue
                seen_sub_hashes.add(h)
                sub_idx += 1
                allr.append({
                    "id": f"SUB{sub_idx:03d}",
                    "text": txt,
                    "source": d.get("source", "bot"),
                    "date": d.get("date", str(datetime.date.today())),
                    "_truth": "submitted",
                })
    os.makedirs("data", exist_ok=True)
    with open("data/all_reports.json", "w", encoding="utf-8") as f:
        json.dump(allr, f, ensure_ascii=False, indent=1)
    print(len(allr), "reports (sab sources) -> data/all_reports.json")
    return allr


if __name__ == "__main__":
    run()
