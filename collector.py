"""Public advisories/news collector. data/public_sources.txt mein URLs (har line par ek), ya data/advisories/*.txt files.
Sirf public pages. Har page ke jumle jin mein scam-keywords hon, report ban jate hain."""
import re, os, json, glob, datetime, urllib.request
from bs4 import BeautifulSoup

KEYS = re.compile(r"otp|pin|cnic|jazzcash|easypaisa|bisp|lucky draw|fraud|scam|block|wallet|fee", re.I)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "BehroopiaResearchBot/1.0 (university project)"})
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
    return BeautifulSoup(html, "html.parser").get_text(" ")

def sentences(text):
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)):
        if 40 < len(s) < 400 and KEYS.search(s): yield s.strip()

def run():
    out, n = [], 0
    srcs = []
    if os.path.exists("data/public_sources.txt"):
        for u in open("data/public_sources.txt"):
            u = u.strip()
            if u.startswith("http"):
                try: srcs.append((u, fetch(u)))
                except Exception as e: print("skip", u, e)
    for f in glob.glob("data/advisories/*.txt"):
        srcs.append((os.path.basename(f), open(f, encoding="utf-8").read()))
    for name, text in srcs:
        for s in list(sentences(text))[:15]:
            n += 1; out.append({"id": f"PUB{n:03d}", "text": s, "source": "public:" + name[:60],
                                "date": str(datetime.date.today()), "_truth": "public"})
    json.dump(out, open("data/public_reports.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(out), "public reports ->", "data/public_reports.json")

if __name__ == "__main__": run()
