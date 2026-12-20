import json

import import_sms
import pseudonymize

XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<smses count="7">
  <sms address="+923015551234" type="1" date="1735689600000" contact_name="(Unknown)" body="Mubarak ho! JazzCash lucky draw mein inaam nikla hai. Fee 2500 JazzCash 0301-5559876 par bhejein. Call 0331-5551111" />
  <sms address="+923025551234" type="1" date="1735689600000" contact_name="(Unknown)" body="Your shipment is on hold. Update your address: https://pk-post-track.cc/login" />
  <sms address="+923035551234" type="1" date="1735689600000" contact_name="Ali Bhai" body="Mubarak ho bhai, inaam jeet liya! Kal milte hain" />
  <sms address="+923045551234" type="1" date="1735689600000" contact_name="(Unknown)" body="Kal shaam ko aa jana, chai peete hain" />
  <sms address="OPTP" type="1" date="1735689600000" contact_name="(Unknown)" body="Get a FREE gift! Mubarak ho, claim now at https://optp.example.xyz/win" />
  <sms address="8558" type="1" date="1735689600000" contact_name="(Unknown)" body="Rs.500 deposited in your JazzCash account. TRX ID 123. Never share your PIN or OTP." />
  <sms address="+923015551234" type="2" date="1735689600000" contact_name="(Unknown)" body="Lucky draw inaam fee bhejein 0301-5559876 par" />
</smses>"""


def test_sms_backup_keeps_only_scams_from_unknown_phone_numbers(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "phone.xml").write_text(XML, encoding="utf-8")
    added = import_sms.run(["phone.xml"])
    bodies = [b for _, b in added]
    assert len(bodies) == 2
    assert any("lucky draw" in b for b in bodies)
    assert any("shipment" in b for b in bodies)
    assert not any("chai" in b or "Ali" in b or "OPTP" in b or "TRX" in b for b in bodies)
    raw = (tmp_path / "data" / "real_raw.txt").read_text(encoding="utf-8").splitlines()
    assert raw[0].startswith("2025-01-01 | ")
    assert import_sms.run(["phone.xml"]) == []


def test_company_senders_only_with_all_senders_flag(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "phone.xml").write_text(XML, encoding="utf-8")
    bodies = [b for _, b in import_sms.run(["phone.xml"], all_senders=True)]
    assert any("OPTP" not in b and "FREE gift" in b for b in bodies)
    assert not any("TRX" in b for b in bodies)


def test_text_list_in_message_blocks_is_read(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "list.txt").write_text(
        "Message 1\nDate: 01-10-2024 12:58 PM\nFrom: +923000000000\nText: BISP 8171 fund receive karein 0341-5552657 WhatsApp\n\n"
        + "-" * 60 + "\nMessage 2\nDate: 07-11-2024 01:42 PM\nFrom: +923000000001\nText: Update your address https://bad-post.icu/pk\n",
        encoding="utf-8")
    added = import_sms.run(["list.txt"])
    assert [d for d, _ in added] == ["2024-10-01", "2024-11-07"]


def test_new_real_messages_are_added_to_old_ones(tmp_path):
    dst = tmp_path / "real_reports.json"
    dst.write_text(json.dumps([{"id": "REAL007", "text": "purana report", "source": "crowd", "date": "2026-12-18", "_truth": "real"}]), encoding="utf-8")
    src = tmp_path / "real_raw.txt"
    src.write_text("2026-11-30 | Fee 1500 JazzCash 0301-5551234 par bhejein\npurana report\n\nFee 1500 JazzCash 0301-5551234 par bhejein\n", encoding="utf-8")
    out = pseudonymize.run(str(src), str(dst))
    assert [r["id"] for r in out] == ["REAL007", "REAL008"]
    assert out[1]["date"] == "2026-11-30"
    assert "5551234" not in json.dumps(out)
    assert len(pseudonymize.run(str(src), str(dst))) == 2


def test_uploaded_text_and_added_date(tmp_path):
    found, checked = import_sms.from_text("\ufeffFee 1500 JazzCash 0301-5551234 par bhejein\nBISP 8171 inaam 0341-5552657 WhatsApp\n")
    assert checked == 2
    added, out = pseudonymize.add_messages(found, dst=str(tmp_path / "r.json"))
    assert len(added) == 2 and all(r["added"] == r["added"][:10] for r in added)
    again, out = pseudonymize.add_messages(found, dst=str(tmp_path / "r.json"))
    assert again == [] and len(out) == 2


def test_public_collector_keeps_old_reports(tmp_path, monkeypatch):
    import collector
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data" / "advisories").mkdir(parents=True)
    old = [{"id": "PUB001", "text": "Purani advisory: BISP ke naam par fee maangna fraud hai, OTP kisi ko na dein.", "source": "public:old", "date": "2026-12-01", "_truth": "public"}]
    (tmp_path / "data" / "public_reports.json").write_text(json.dumps(old), encoding="utf-8")
    (tmp_path / "data" / "advisories" / "new.txt").write_text("PTA ne kaha hai ke JazzCash wallet block hone ki jali calls par apna PIN kisi ko na batayen.", encoding="utf-8")
    collector.run()
    collector.run()
    out = json.loads((tmp_path / "data" / "public_reports.json").read_text(encoding="utf-8"))
    assert [r["id"] for r in out] == ["PUB001", "PUB002"]
    assert out[0]["date"] == "2026-12-01"


def test_add_real_data_page_opens():
    import os
    from streamlit.testing.v1 import AppTest
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cwd = os.getcwd()
    os.chdir(root)
    try:
        at = AppTest.from_file(os.path.join(root, "app.py"), default_timeout=60).run()
        at.sidebar.radio[0].set_value("Add Real Data").run()
        assert not at.exception
        assert at.title[0].value == "Add Real Data"
    finally:
        os.chdir(cwd)
