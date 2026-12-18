import json
import os
import shutil
import subprocess
import sys

import extract
import pseudonymize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESSAGES = [
    "Mubarak ho! JazzCash lucky draw mein inaam nikla hai. Fee 2500 JazzCash 0301-5551234 par bhejein. Call 0331-5551111",
    "BISP payment manzoor, registration fee 1500 JazzCash +92 301 5551234 par bhejein. Number 0315-5552222",
    "Kal shaam ko milte hain, gaari le aana https://example.xyz/abc",
]


def _run(tmp_path, lines):
    work = tmp_path / "project"
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".venv", ".git", "__pycache__", "docs", "wheels"))
    for name in ("real_reports.json", "submitted.jsonl"):
        (work / "data" / name).unlink(missing_ok=True)
    if lines:
        (work / "data" / "real_raw.txt").write_text("\n".join(lines), encoding="utf-8")
    env = {**os.environ, "PYTHONUTF8": "1"}
    subprocess.run([sys.executable, "run_all.py", "--real-only"], cwd=work, env=env, check=True, capture_output=True)
    saved = (work / "data" / "all_reports.json").read_text(encoding="utf-8")
    analysis = json.loads((work / "data" / "analysis.json").read_text(encoding="utf-8"))
    return saved, analysis


def test_real_only_links_two_stories_by_wallet(tmp_path):
    saved, analysis = _run(tmp_path, MESSAGES)
    assert len(analysis["rings"]) == 1
    assert analysis["rings"][0]["reports"] == 2
    assert "5551234" not in saved and "https://" not in saved


def test_real_only_without_wallets_gives_no_ring(tmp_path):
    _, analysis = _run(tmp_path, [])
    assert analysis["rings"] == []


def test_defanged_links_are_still_recognised():
    safe = extract.defang_links("Verify karein: https://jazz-claim.xyz/login?id=7")
    assert safe == "Verify karein: hxxps://jazz-claim[.]xyz/removed"
    assert extract.extract_rules(safe)["urls"] == ["jazz-claim.xyz"]


def test_private_salt_changes_the_saved_number(monkeypatch):
    before = pseudonymize.fake("03015551234")
    monkeypatch.setattr(pseudonymize, "SALT", "another-secret")
    assert pseudonymize.fake("03015551234") != before
