"""Discord text-only bot for BEHROOPIA scam checking and pseudonymized reporting.

Strictly text messages only (no voice, audio, screenshots, images, or OCR).
Environment variables:
  DISCORD_TOKEN               Required to connect to Discord Gateway
  DISCORD_RATE_LIMIT_COUNT    Max messages per user per window (default: 5)
  DISCORD_RATE_LIMIT_WINDOW   Rate-limit window in seconds (default: 60)
  DISCORD_MIN_MSG_LEN         Minimum message length in characters (default: 5)
  DISCORD_MAX_MSG_LEN         Maximum message length in characters (default: 2000)
  DISCORD_SUBMIT_PATH         JSONL path for pseudonymized reports (default: data/submitted.jsonl)
  DISCORD_LOG_LEVEL           Logging level (default: INFO)

CMD run:
  set DISCORD_TOKEN=your-bot-token
  python discord_bot.py
"""
import collections
import datetime
import hashlib
import json
import logging
import os
import re
import time

import discord

import checker
import pseudonymize

DEFAULT_RATE_LIMIT_COUNT = 5
DEFAULT_RATE_LIMIT_WINDOW = 60
DEFAULT_MIN_MSG_LEN = 5
DEFAULT_MAX_MSG_LEN = 2000
DEFAULT_SUBMIT_PATH = "data/submitted.jsonl"
DISCORD_REPLY_LIMIT = 1950

logger = logging.getLogger("behroopia.discord")


def configure_logging(level=None):
    lvl_name = (level or os.getenv("DISCORD_LOG_LEVEL", "INFO")).upper()
    lvl = getattr(logging, lvl_name, logging.INFO)
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=lvl,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
    logger.setLevel(lvl)
    return logger


def _int_env(name, default, minimum=1):
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        logger.warning("Invalid integer for %s=%r; using default %d", name, raw, default)
        return default


class RateLimiter:
    """In-memory per-user sliding-window rate limiter (never persisted to disk)."""

    def __init__(self, max_requests=DEFAULT_RATE_LIMIT_COUNT, window_seconds=DEFAULT_RATE_LIMIT_WINDOW, time_fn=None):
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1.0, float(window_seconds))
        self.time_fn = time_fn or time.monotonic
        self._hits = collections.defaultdict(collections.deque)

    def check(self, user_key):
        """Return (allowed, retry_after_seconds) for an ephemeral in-memory user key."""
        now = float(self.time_fn())
        q = self._hits[user_key]
        cutoff = now - self.window_seconds
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= self.max_requests:
            retry_after = max(0.1, self.window_seconds - (now - q[0]))
            return False, round(retry_after, 1)
        q.append(now)
        return True, 0.0

    def reset(self, user_key=None):
        if user_key is None:
            self._hits.clear()
        else:
            self._hits.pop(user_key, None)


def clean_discord_text(content, bot_user=None):
    """Strip bot mentions and normalize whitespace without altering scam indicators."""
    text = str(content or "")
    if bot_user is not None:
        uid = getattr(bot_user, "id", None)
        uname = getattr(bot_user, "name", None)
        if uid is not None:
            text = re.sub(rf"<@!?{re.escape(str(uid))}>", " ", text)
        if uname:
            text = text.replace(f"@{uname}", " ")
    return re.sub(r"\s+", " ", text).strip()


def validate_text_message(text, min_len=None, max_len=None):
    """Validate text-only message length and content.

    Returns (is_valid, cleaned_text, error_message).
    """
    min_l = DEFAULT_MIN_MSG_LEN if min_len is None else min_len
    max_l = DEFAULT_MAX_MSG_LEN if max_len is None else max_len
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if not cleaned:
        return False, "", "Please send a text message to check (text-only; attachments are not supported)."
    if len(cleaned) < min_l:
        return False, cleaned, f"Message is too short (minimum {min_l} characters required)."
    if len(cleaned) > max_l:
        return False, cleaned, f"Message is too long ({len(cleaned)}/{max_l} characters). Please shorten it."
    return True, cleaned, None


def normalize_for_hash(text):
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def compute_text_hash(text):
    return hashlib.sha256(normalize_for_hash(text).encode("utf-8")).hexdigest()


def is_duplicate_submission(pseudo_text, path=None):
    """Check whether an equivalent pseudonymized report already exists in submitted.jsonl."""
    target = path or os.getenv("DISCORD_SUBMIT_PATH", DEFAULT_SUBMIT_PATH)
    if not os.path.exists(target):
        return False
    target_hash = compute_text_hash(pseudo_text)
    try:
        with open(target, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                row_hash = row.get("text_hash") or compute_text_hash(row.get("text", ""))
                if row_hash == target_hash:
                    return True
    except OSError as exc:
        logger.warning("Could not read submission log for duplicate check: %s", exc)
    return False


def save_submission(raw_text, source="discord-text", path=None, check_duplicate=True):
    """Pseudonymize sensitive identifiers and persist text submission without any user metadata.

    Never stores Discord usernames, display names, or user IDs.
    """
    target = path or os.getenv("DISCORD_SUBMIT_PATH", DEFAULT_SUBMIT_PATH)
    pseudo_text = pseudonymize.pseudonymize_text(raw_text)
    text_hash = compute_text_hash(pseudo_text)
    if check_duplicate and is_duplicate_submission(pseudo_text, path=target):
        return {
            "saved": False,
            "duplicate": True,
            "text_hash": text_hash,
            "pseudonymized_text": pseudo_text,
        }

    parent = os.path.dirname(target)
    if parent:
        os.makedirs(parent, exist_ok=True)
    entry = {
        "text": pseudo_text,
        "date": str(datetime.date.today()),
        "source": source,
        "text_hash": text_hash,
    }
    with open(target, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {
        "saved": True,
        "duplicate": False,
        "text_hash": text_hash,
        "pseudonymized_text": pseudo_text,
    }


def format_discord_response(result, duplicate=False, saved=True):
    """Format a structured, safe Discord reply with classification, indicators, matches, and advice."""
    is_scam = bool(result.get("is_scam"))
    score = result.get("score", 0)
    sim_pct = int(round(float(result.get("similarity", 0.0)) * 100))
    similar = int(result.get("similar_reports", 0))
    extracted = result.get("extracted") or {}

    classification = "🚨 **SCAM SUSPECTED (Shubha wala message)**" if is_scam else "✅ **NO KNOWN SCAM PATTERN (Ehtiyat phir bhi zaroori)**"
    lines = [
        classification,
        f"**Score / Similarity:** rule score `{score}` | script similarity `{sim_pct}%`",
    ]

    # Suspicious indicators
    ind_parts = []
    if result.get("wallet_hits"):
        ind_parts.append("Known wallets: " + ", ".join(result["wallet_hits"][:4]))
    elif extracted.get("wallets"):
        ind_parts.append("Wallets (masked): " + ", ".join(w.get("number", "")[:4] + "XXX" + w.get("number", "")[-4:] for w in extracted["wallets"][:4] if w.get("number")))
    if result.get("phone_hits"):
        ind_parts.append("Known phones: " + ", ".join(result["phone_hits"][:4]))
    if result.get("url_hits"):
        ind_parts.append("Known URLs: " + ", ".join(result["url_hits"][:4]))
    elif extracted.get("urls"):
        ind_parts.append("URLs (defanged): " + ", ".join(u.replace(".", "[.]") for u in extracted["urls"][:4]))
    if extracted.get("orgs"):
        ind_parts.append("Impersonated orgs: " + ", ".join(extracted["orgs"][:4]))
    if extracted.get("asks"):
        ind_parts.append("Requests: " + ", ".join(extracted["asks"][:4]))
    if result.get("reasons"):
        ind_parts.append("Signals: " + "; ".join(result["reasons"][:4]))

    lines.append("**Suspicious indicators:** " + (" | ".join(ind_parts) if ind_parts else "None extracted"))

    # Matching report information
    match_parts = [f"{similar} similar report(s) in intelligence store"]
    if result.get("ring"):
        strength = result.get("ring_evidence_strength") or "lead"
        match_parts.append(f"Matched ring: `{result['ring']}` (evidence: {strength}; investigative lead only, not proof of guilt)")
    lines.append("**Matching reports:** " + " | ".join(match_parts))

    # Safety advice
    if is_scam:
        lines.append("**Safety advice:** Apna OTP, PIN, CNIC ya koi fee kisi ko na bhejein. Official helpline se khud tasdeeq karein.")
    else:
        lines.append("**Safety advice:** Koi known scam pattern nahi mila, phir bhi OTP/PIN/CNIC share na karein aur paise bhejne se pehle tasdeeq karein.")

    # Pipeline status note (honest about manual pipeline sync)
    if duplicate:
        lines.append("_Note: Equivalent anonymized report was already queued; dashboard updates when the analyst pipeline (`run_all.py`) is run._")
    elif saved:
        lines.append("_Note: Pseudonymized report saved (no username/ID stored). Dashboard updates after running `run_all.py` or Command Center pipeline._")

    reply = "\n".join(lines)
    if len(reply) > DISCORD_REPLY_LIMIT:
        reply = reply[: DISCORD_REPLY_LIMIT - 3] + "..."
    return reply


def process_message_text(raw_text, user_key, rate_limiter=None, submit_path=None, check_fn=None, min_len=None, max_len=None):
    """End-to-end text-only processing pipeline for a single user submission.

    Keeps original text in memory for detection, pseudonymizes before persistent storage,
    and enforces rate limiting and length bounds.
    """
    if rate_limiter is not None:
        allowed, retry_after = rate_limiter.check(user_key)
        if not allowed:
            return {
                "ok": False,
                "rate_limited": True,
                "reply": f"Rate limit reached. Please wait {retry_after:.0f}s before sending another message.",
            }

    valid, cleaned, err = validate_text_message(raw_text, min_len=min_len, max_len=max_len)
    if not valid:
        return {"ok": False, "rate_limited": False, "reply": err}

    checker_callable = check_fn or checker.check
    result = checker_callable(cleaned)
    sub = save_submission(cleaned, source="discord-text", path=submit_path, check_duplicate=True)
    reply = format_discord_response(result, duplicate=sub["duplicate"], saved=sub["saved"])
    return {
        "ok": True,
        "rate_limited": False,
        "result": result,
        "submission": sub,
        "reply": reply,
    }


def create_client():
    """Create and configure the text-only Discord client without starting the event loop."""
    intents = discord.Intents.default()
    intents.message_content = True  # Developer Portal mein "Message Content Intent" ON karna zaroori
    client = discord.Client(intents=intents)
    limiter = RateLimiter(
        max_requests=_int_env("DISCORD_RATE_LIMIT_COUNT", DEFAULT_RATE_LIMIT_COUNT),
        window_seconds=_int_env("DISCORD_RATE_LIMIT_WINDOW", DEFAULT_RATE_LIMIT_WINDOW),
    )
    min_len = _int_env("DISCORD_MIN_MSG_LEN", DEFAULT_MIN_MSG_LEN)
    max_len = _int_env("DISCORD_MAX_MSG_LEN", DEFAULT_MAX_MSG_LEN, minimum=20)
    submit_path = os.getenv("DISCORD_SUBMIT_PATH", DEFAULT_SUBMIT_PATH)

    @client.event
    async def on_ready():
        logger.info("BEHROOPIA text-only Discord bot connected as %s", client.user)

    @client.event
    async def on_message(msg: discord.Message):
        if msg.author == client.user or getattr(msg.author, "bot", False):
            return
        is_dm = isinstance(msg.channel, discord.DMChannel)
        is_mention = client.user is not None and client.user in getattr(msg, "mentions", [])
        if not (is_dm or is_mention):
            return

        has_attachments = bool(getattr(msg, "attachments", []))
        cleaned = clean_discord_text(getattr(msg, "content", "") or getattr(msg, "clean_content", ""), client.user)

        if has_attachments and not cleaned:
            await msg.reply("Text-only bot: attachments, screenshots, images, and voice/audio files are not supported. Please send text only.")
            return

        try:
            # User ID is used strictly as an ephemeral in-memory rate-limit key and is never stored.
            outcome = process_message_text(
                cleaned,
                user_key=msg.author.id,
                rate_limiter=limiter,
                submit_path=submit_path,
                min_len=min_len,
                max_len=max_len,
            )
            reply = outcome["reply"]
            if has_attachments and outcome["ok"]:
                reply = "Note: Attachments were ignored (text-only mode).\n" + reply
                if len(reply) > DISCORD_REPLY_LIMIT:
                    reply = reply[: DISCORD_REPLY_LIMIT - 3] + "..."
            await msg.reply(reply)
        except Exception:
            logger.exception("Error handling Discord text message")
            try:
                await msg.reply("Could not analyze this message right now due to an internal error. Please try again later.")
            except Exception:
                logger.exception("Failed to send error reply on Discord")

    return client


def main():
    configure_logging()
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token:
        logger.error(
            "DISCORD_TOKEN environment variable is not set. "
            "Run START_DISCORD_BOT.bat, or in CMD: set DISCORD_TOKEN=your-bot-token"
        )
        raise SystemExit(1)
    client = create_client()
    client.run(token, log_handler=None)


if __name__ == "__main__":
    main()
