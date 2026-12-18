"""STIX bundles ko OpenCTI mein import karna. Pehle OpenCTI chalana hai (README dekho).
pip install pycti ; PowerShell: $env:OPENCTI_URL="http://localhost:8080"; $env:OPENCTI_TOKEN="admin-token"
python opencti_import.py"""
import os, glob
from pycti import OpenCTIApiClient
c = OpenCTIApiClient(os.environ["OPENCTI_URL"], os.environ["OPENCTI_TOKEN"])
for f in glob.glob("out/*_stix_bundle.json"):
    c.stix2.import_bundle_from_file(f, update=True); print("imported:", f)
print("Ho gaya. OpenCTI mein Data > Import / Knowledge > Groupings aur Indicators dekho.")
print("Note: custom x- objects ko OpenCTI ignore kar sakta hai; Indicator aur Grouping zaroor aayenge.")
