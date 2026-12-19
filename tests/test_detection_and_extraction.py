import checker
import extract
import pseudonymize
import scam_score


def test_phone_extraction_and_normalization_formats():
    variants = [
        "0345-5550102",
        "03455550102",
        "+92 345 5550102",
        "0092-345-5550102",
        "0345 555 0102",
        "۰۳۴۵-۵۵۵۰۱۰۲",
    ]
    extracted_wallets = []
    for v in variants:
        res = extract.extract_rules(f"Fee 2000 Easypaisa {v} par bhejein")
        assert len(res["wallets"]) == 1
        extracted_wallets.append(res["wallets"][0]["number"])
        assert res["wallets"][0]["provider"] == "Easypaisa"
    assert set(extracted_wallets) == {"03455550102"}


def test_phone_vs_wallet_context_extraction():
    msg = "Fee 2000 JazzCash 0300-5550101 par bhejein. Call 0399-5550999."
    res = extract.extract_rules(msg)
    assert [w["number"] for w in res["wallets"]] == ["03005550101"]
    assert res["wallets"][0]["provider"] == "JazzCash"
    assert res["phones"] == ["03995550999"]
    for msg in ("Fee 1500 is wallet par bhejein 0345-5550102", "JazzCash fee 900 is number par bhejein: 0345-5550102"):
        assert [w["number"] for w in extract.extract_rules(msg)["wallets"]] == ["03455550102"]
    res = checker.check("is number par bhejein 0345-5550102")
    assert res["is_scam"] and res["wallet_hits"] == ["0345XXX0102"]


def test_url_extraction_normalization_and_defanging():
    msg = "Claim prize at https://www.Claim-Prize.XYZ/win?id=42 or http://bisp-help.site/login."
    res = extract.extract_rules(msg)
    assert "claim-prize.xyz" in res["urls"]
    assert "bisp-help.site" in res["urls"]
    assert extract.defang("claim-prize.xyz") == "claim-prize[.]xyz"


def test_otp_request_is_suspicious():
    assert scam_score.is_scam_text("Account block ho jayega, apna OTP bhejein") is True
    assert scam_score.is_scam_text("آپ کا اکاؤنٹ بلاک ہو جائے گا، اپنا او ٹی پی بھیجیں") is True
    scam_msg = "Aap ka Easypaisa account block hone wala hai. Verification ke liye apna OTP code abhi send karein."
    score, reasons = scam_score.score(scam_msg)
    assert score >= scam_score.THRESH
    assert scam_score.is_scam_text(scam_msg) is True
    assert any("otp" in r.lower() or "pin" in r.lower() for r in reasons)


def test_legitimate_otp_warning_not_classified_as_scam():
    legit_warnings = [
        "اپنا او ٹی پی کسی کو نہ بتائیں",
        "آپ کا او ٹی پی 482910 ہے۔ کسی کے ساتھ شیئر نہ کریں",
        "Aap ka OTP 482910 hai. Kisi ke saath share na karein.",
        "Your OTP is 482910 for JazzCash login. Do not share your OTP with anyone.",
        "Bank alert: Never disclose your OTP, PIN or password to anyone. Your OTP for transaction is 991204.",
        "JazzCash warning: apna OTP kisi ko na batayen, bank kabhi OTP nahi maangta.",
    ]
    for msg in legit_warnings:
        score, _ = scam_score.score(msg)
        assert score < scam_score.THRESH, f"False positive on legit OTP warning: {msg} (score={score})"
        assert scam_score.is_scam_text(msg) is False


def test_pseudonymize_masks_sensitive_data_deterministically(tmp_path):
    raw_file = tmp_path / "raw.txt"
    out_file = tmp_path / "real.json"
    raw_file.write_text(
        "Send 2000 to +92 300 7654321 CNIC 35202-1234567-1\n"
        "Call 0300-7654321 for prize\n",
        encoding="utf-8",
    )
    rows = pseudonymize.run(src=str(raw_file), dst=str(out_file))
    assert len(rows) == 2
    saved = out_file.read_text(encoding="utf-8")
    assert "7654321" not in saved
    assert "35202-1234567-1" not in saved
    # Same original phone maps to same synthetic 0300-555NNNN across reports
    assert rows[0]["text"].split()[3] == rows[1]["text"].split()[1]


def test_checker_detects_scam_and_handles_empty_corpus(monkeypatch):
    res = checker.check(
        "Mubarak ho! Aap ka JazzCash lucky draw mein 50,000 ka inaam nikla hai. "
        "Fee 2000 Easypaisa 0345-5550102 par bhejein."
    )
    assert res["is_scam"] is True
    assert res["ring"] is not None
    assert res["ring_evidence_strength"] in ("Strong", "Moderate", "Weak")

    safe = checker.check("Assalam o alaikum, kal subah meeting 10 baje hai.")
    assert safe["is_scam"] is False

    # Empty corpus edge case should still classify via rule scorer without crashing
    monkeypatch.setattr(checker, "load", lambda: ([], {"campaigns": [], "rings": []}))
    empty_res = checker.check("Send your OTP and PIN immediately or your account will be blocked.")
    assert empty_res["is_scam"] is True
    assert empty_res["ring"] is None
