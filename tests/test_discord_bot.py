import json
import os

import discord_bot
import pseudonymize


def test_import_without_discord_token(monkeypatch):
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    client = discord_bot.create_client()
    assert client is not None


def test_discord_bot_has_no_ocr_or_voice_support():
    src = open(os.path.join(os.path.dirname(__file__), "..", "discord_bot.py"), encoding="utf-8").read()
    assert "import ocr" not in src
    assert "import voice" not in src
    assert "image_to_text" not in src
    assert "audio_to_text" not in src


def test_clean_discord_text_strips_mentions():
    class FakeBot:
        id = 123456789
        name = "BehroopiaBot"

    cleaned = discord_bot.clean_discord_text("  <@!123456789>  @BehroopiaBot   Mubarak ho   OTP bhejein  ", FakeBot())
    assert cleaned == "Mubarak ho OTP bhejein"


def test_validate_text_message_bounds():
    ok, _, err = discord_bot.validate_text_message("   ", min_len=5, max_len=200)
    assert not ok and "text message" in err.lower()

    ok, _, err = discord_bot.validate_text_message("hi", min_len=5, max_len=200)
    assert not ok and "too short" in err.lower()

    ok, _, err = discord_bot.validate_text_message("a" * 201, min_len=5, max_len=200)
    assert not ok and "too long" in err.lower()

    ok, cleaned, err = discord_bot.validate_text_message("  Valid   scam   check  ", min_len=5, max_len=200)
    assert ok and err is None and cleaned == "Valid scam check"


def test_rate_limiter_per_user_and_window_reset():
    now = [100.0]
    limiter = discord_bot.RateLimiter(max_requests=2, window_seconds=30, time_fn=lambda: now[0])

    assert limiter.check("user-a")[0] is True
    assert limiter.check("user-a")[0] is True
    allowed, retry = limiter.check("user-a")
    assert allowed is False
    assert retry > 0

    # Independent user is unaffected
    assert limiter.check("user-b")[0] is True

    # Advances past window -> allowed again
    now[0] += 31.0
    assert limiter.check("user-a")[0] is True


def test_save_submission_pseudonymizes_and_omits_user_metadata(tmp_path):
    submit_file = tmp_path / "submitted.jsonl"
    raw = (
        "Mubarak ho! Fee 2000 Easypaisa 0345-9876543 par bhejein. "
        "CNIC 35202-1234567-1 aur email victim.person@example.com bhejein."
    )
    res = discord_bot.save_submission(raw, source="discord-text", path=str(submit_file))
    assert res["saved"] is True
    assert res["duplicate"] is False

    content = submit_file.read_text(encoding="utf-8")
    assert "0345-9876543" not in content
    assert "03459876543" not in content
    assert "35202-1234567-1" not in content
    assert "victim.person@example.com" not in content
    assert "username" not in content
    assert "user_id" not in content

    row = json.loads(content.strip())
    assert row["source"] == "discord-text"
    assert set(row.keys()) == {"text", "date", "source", "text_hash"}
    # Linkability: deterministic synthetic 0345-555NNNN matches pseudonymize.fake
    assert pseudonymize.fake("03459876543") in row["text"]


def test_duplicate_report_detection(tmp_path):
    submit_file = tmp_path / "submitted.jsonl"
    msg1 = "JazzCash lucky draw fee 2000 send to 0345-9876543"
    msg2 = "  jazzcash lucky draw   fee 2000 send to 0345-9876543  "

    r1 = discord_bot.save_submission(msg1, path=str(submit_file))
    r2 = discord_bot.save_submission(msg2, path=str(submit_file))

    assert r1["saved"] is True and r1["duplicate"] is False
    assert r2["saved"] is False and r2["duplicate"] is True
    lines = [l for l in submit_file.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1


def test_process_message_text_keeps_raw_in_memory_and_pseudonymizes_storage(tmp_path):
    submit_file = tmp_path / "submitted.jsonl"
    seen_in_memory = []

    def fake_check(txt):
        seen_in_memory.append(txt)
        return {
            "is_scam": True,
            "score": 4.5,
            "similarity": 0.81,
            "similar_reports": 3,
            "wallet_hits": ["0345XXX0102"],
            "phone_hits": [],
            "url_hits": ["jazzcash-inaam[.]xyz"],
            "ring": "RING-01",
            "ring_evidence_strength": "Strong",
            "reasons": ["fee/charges bhejne ko kaha"],
            "extracted": {"wallets": [], "urls": [], "orgs": ["JazzCash"], "asks": ["FEE"]},
        }

    raw = "Send Rs 2000 to Easypaisa 0345-1112233 immediately!"
    out = discord_bot.process_message_text(
        raw,
        user_key=999,
        rate_limiter=discord_bot.RateLimiter(max_requests=5, window_seconds=60),
        submit_path=str(submit_file),
        check_fn=fake_check,
    )
    assert out["ok"] is True
    assert seen_in_memory == [raw]
    saved_text = submit_file.read_text(encoding="utf-8")
    assert "0345-1112233" not in saved_text
    assert "SCAM SUSPECTED" in out["reply"]
    assert "RING-01" in out["reply"]
    assert "investigative lead only" in out["reply"].lower()
    assert "OTP, PIN, CNIC" in out["reply"]
    assert len(out["reply"]) <= discord_bot.DISCORD_REPLY_LIMIT


def test_process_message_text_rate_limit_blocks_spammer(tmp_path):
    submit_file = tmp_path / "submitted.jsonl"
    limiter = discord_bot.RateLimiter(max_requests=1, window_seconds=60)
    r1 = discord_bot.process_message_text(
        "Hello safe message",
        user_key=42,
        rate_limiter=limiter,
        submit_path=str(submit_file),
        check_fn=lambda t: {"is_scam": False, "score": 0, "similarity": 0.0, "similar_reports": 0, "reasons": [], "extracted": {}},
    )
    r2 = discord_bot.process_message_text(
        "Second message immediately",
        user_key=42,
        rate_limiter=limiter,
        submit_path=str(submit_file),
        check_fn=lambda t: {"is_scam": False, "score": 0, "similarity": 0.0, "similar_reports": 0, "reasons": [], "extracted": {}},
    )
    assert r1["ok"] is True
    assert r2["ok"] is False and r2["rate_limited"] is True
    assert "rate limit" in r2["reply"].lower()
