# Changelog

## v1.1 (December 2026, collecting more real data)
- **Add Real Data page (15th dashboard page):** upload SMS backups from phones, see the scam messages with numbers masked, untick wrong ones and add the rest. The analysis reruns at once and the page shows how the real dataset has grown.
- **The dataset only grows:** real messages, dashboard reports, bot reports and public advisories are all added on top of the old data. Nothing is replaced, and repeats are skipped.
- **Phone import command:** new `import_sms.py` reads SMS Backup & Restore files (or a list of hand-picked messages) and adds the scam messages to `data/real_raw.txt` for review. It only checks messages from ordinary phone numbers that are not saved contacts, so company ads, bank alerts, OTPs and chats are left out. On one real inbox it picked 17 of 141 phone-number messages: every scam sent from a phone number except one job scam, plus 2 normal ads that the reviewer deletes.
- **Real data fix:** `pseudonymize.py` now keeps the existing real reports, skips messages that are already there and continues the `REAL` numbering. Before this, adding new messages would have deleted the 43 real reports already in the repository. A line can start with a date (`2026-12-01 | message`).
- **Public advisories:** `collector.py` now keeps public reports it collected before, even if a source page goes offline later, and keeps their original dates.
- **Tests:** 7 new tests, 35 in total. Demo results are unchanged (261 reports, 12 rings).

## v1.0 (December 2026, first GitHub release)
- **Real-data mode:** `python run_all.py --real-only` runs the pipeline without the synthetic reports.
- **Private salt:** `BEHROOPIA_SALT` keeps saved IDs from being checked against known numbers.
- **Links disabled in stored data:** links are saved as `hxxps://example[.]xyz/removed` and are still recognised by the extractor.
- **Dashboard:** pages no longer fail when the data has no rings or wallets yet.
- **Scam Check fix:** a known scam wallet is now recognised in any wording, for example "is wallet par bhejein 0300...". Ring and accuracy results are unchanged.
- **Tests:** 4 new tests, 28 in total.
- The two evaluation datasets are not included; see `datasets/README.md`.

Earlier development notes follow.

## Development notes

### 1. Text-Only Discord Bot (`discord_bot.py`, `pseudonymize.py`, `ingest.py`)
- Enforced **strictly text-only** message handling in `discord_bot.py` (removed attachment OCR/voice handling; attachments without text are politely rejected, and attachments accompanying text are ignored).
- Added configurable per-user sliding-window rate limiting (`RateLimiter`, `DISCORD_RATE_LIMIT_COUNT`, `DISCORD_RATE_LIMIT_WINDOW`).
- Added message-length validation (`validate_text_message`, `DISCORD_MIN_MSG_LEN`, `DISCORD_MAX_MSG_LEN`) and Discord 2000-character safe reply truncation.
- Added structured logging (`configure_logging`, `DISCORD_LOG_LEVEL`) and defensive exception handling in `on_message`.
- Upgraded replies (`format_discord_response`) to include: classification, rule score & script similarity, suspicious indicators (masked/defanged), matching report counts & ring lead info, safety advice, and pipeline sync note.
- Kept original text in memory for accurate detection while pseudonymizing phone/wallet numbers, CNICs, and emails (`pseudonymize.pseudonymize_text`) **before** saving to `data/submitted.jsonl`.
- Ensured Discord usernames and user IDs are never written to disk.
- Added duplicate report detection (`compute_text_hash`, `is_duplicate_submission`) across both `discord_bot.py` and `ingest.py`.
- Removed module-level `os.environ["DISCORD_TOKEN"]` execution so `discord_bot` imports safely without credentials.

### 2. Transparent Fraud-Ring Evidence & Relationships (`analyze.py`, `intel.py`, `checker.py`, `report.py`, `stix_export.py`, `wallet_intel.py`, `evaluate.py`)
- Replaced uncalibrated confidence percentages (`confidence: 0.95`) with transparent `evidence_strength` (`Strong`, `Moderate`, `Weak`), weighted `evidence_score`, `evidence_breakdown`, `relationships`, and `evidence_explanations`.
- Distinguished evidence types and weights: `shared_wallet` (`1.0`), `shared_url` (`0.8`), `script_similarity` (`0.35`, bounded to `<= 3` wallets), and `shared_phone` (`0.2`, corroborating only).
- Prevented single shared phone numbers or single-report isolated incidents from forming false fraud rings (`min_reports=2`, phones never used as ring connectors).
- Stored consistent `report_ids` on each ring in `data/analysis.json` so graph views, STIX bundles, and reports stay aligned.
- Handled empty or incomplete reports gracefully across `analyze.py` and `checker.py`.
- Updated `stix_export.py` to derive STIX 2.1's required integer `confidence` field from an explicit ordinal tier mapping (`Strong=75`, `Moderate=50`, `Weak=25`) with a clear lead-only description.

### 3. Interactive Fraud-Ring Graph Visualization (`graph_viz.py`, `app.py`)
- Created `graph_viz.py` using NetworkX + PyVis for modular, testable graph generation.
- Visualized scam campaigns (Blue `#4da3ff`), individual reports (Grey `#8892a6`), masked wallets (Red `#ff5d5d`), defanged URLs (Yellow `#f5b942`), and masked phones (Light grey `#cbd5e1` with dashed weak-evidence edges).
- Added zooming/panning, drag-and-drop nodes, rich hover tooltips, node-type filtering, minimum-supporting-reports filtering, ring selection, click-to-inspect node details (in-canvas JS + Streamlit Node Inspector), evidence summary table, and helpful empty-data states.
- Masked all phone/wallet numbers and defanged URLs in node IDs, labels, tooltips, and rendered HTML.

### 4. Automated Testing (`tests/`)
- Added `pytest` suite across 4 test modules (`tests/test_discord_bot.py`, `tests/test_detection_and_extraction.py`, `tests/test_analyze_and_rings.py`, `tests/test_graph_and_stix.py`) using synthetic/anonymized data only.
- Marked `faster-whisper` as optional/commented in `requirements.txt` (it is only used by standalone `voice.py`, not the text-only Discord bot or dashboard, and avoids `av` build failures on newer Python versions).

### 5. Limitations
- Live Discord gateway connectivity requires a valid `DISCORD_TOKEN` and network access; it was not tested live.
- Dashboard updates from Discord submissions remain manual (`python run_all.py` or Command Center "Pipeline chalayein").
- Neo4j, OpenCTI, and live URL scraping were not executed against external services.

## Dataset and ring update (December 2026)
- **Dataset:** 215 synthetic reports with 12 planted gangs and 50 one-off scams (was 38 reports), plus 43 pseudonymized real and 3 public reports = 261. Ground truth is saved in `data/ground_truth.json`.
- **Real public complaints:** `data/public_complaints.json` holds masked totals from 3,044 complaints about 96 Pakistani numbers (whoseno.com, tellows.net), shown on the Overview page. They have no wallet numbers, so they are not used for rings.
- **Ring rule:** similar wording alone no longer joins two wallets; they must also share a contact phone. This keeps copycat gangs apart.
- **Detection:** fixed "apna" being read as "na" (no), added common Urdu-script words, "share na karein" warnings, and fee-to-wallet scams (job, parcel, loan, refund, Umrah, crypto, emergency).
- **Dashboard:** "ALL RINGS" overview map, real complaints section, ring recovery results on the Evaluation page.
