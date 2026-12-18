"""Poora pipeline ek saath chalata hai.
  python run_all.py               demo: synthetic + real + public + submitted reports
  python run_all.py --real-only   sirf asli data (real_raw.txt, advisories, submitted), synthetic ke baghair"""
import json
import os
import sys

if "--real-only" in sys.argv:
    os.makedirs("data", exist_ok=True)
    with open("data/reports.json", "w", encoding="utf-8") as f:
        json.dump([], f)
    print("Real-only mode: synthetic reports shamil nahi")
else:
    import generate_data

import analyze
import collector
import extract
import ingest
import pseudonymize
import stix_export

collector.run()
pseudonymize.run()
ingest.run()
extract.run()
analyze.run()
with open("data/analysis.json", encoding="utf-8") as f:
    a = json.load(f)
os.makedirs("out", exist_ok=True)
for name in os.listdir("out"):                       # purane rings ke bundles hata do
    if name.startswith("RING-") and name.endswith("_stix_bundle.json"):
        os.remove(os.path.join("out", name))
for r in a["rings"]:
    if r["reports"] >= 3:
        stix_export.export(r)
exec(open("report.py", encoding="utf-8").read())
print("\nSab ho gaya. Ab chalao: python -m streamlit run app.py")
