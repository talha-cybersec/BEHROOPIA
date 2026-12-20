# BEHROOPIA

**Threat intelligence for Pakistani mobile-wallet scams: it connects scam messages to the wallet behind them.**

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![STIX](https://img.shields.io/badge/STIX-2.1-5C2D91?style=flat)
![Tests](https://img.shields.io/badge/tests-35%20passing-2EA44F?style=flat)
![Status](https://img.shields.io/badge/status-v1.0%20complete-2EA44F?style=flat)

A *behroopia* is a performer who keeps changing his disguise. Online scammers do the same: one day a JazzCash lucky draw, the next day a BISP officer, always from a new SIM. **The story and the phone number change, but the money still has to reach a wallet.** BEHROOPIA follows that wallet.

It reads scam messages in **Roman Urdu, Urdu and English**, pulls out the wallets, phones and links, groups messages that belong to the same gang, and tells citizens, wallet companies and investigators what to do next.

> Semester project for **Cyber Threat Intelligence**, Department of Cyber Security, Air University Islamabad.
> Full project report: [`docs/BEHROOPIA_Project_Report.pdf`](docs/BEHROOPIA_Project_Report.pdf)
>
> Demo video (2.5 minutes): [`docs/BEHROOPIA_Demo.mp4`](docs/BEHROOPIA_Demo.mp4)

![All fraud rings found in the demo data](docs/images/all_rings.png)

## 📌 Project status

The system is **complete and working**. What it needs to become more useful is **more real scam data**.

- The demo data is mostly **synthetic**: 215 made-up reports with 12 gangs planted inside, so that we could check whether the system finds them. It also has 43 real messages and 3 sample advisory lines.
- The same code **runs on real data**. Upload friends' SMS backups on the **Add Real Data** page, or put messages in one text file: see [Use your own real data](#-use-your-own-real-data). New data is always **added on top**, so the dataset keeps growing and nothing old is lost.
- None of our 43 real messages contained a wallet number, so **no real gang has been identified yet**. With real, consented reports from a wallet company, a telecom company or the public, the same pipeline can look for real gangs.

## ✨ Features

| Feature | What it does |
|---|---|
| **Scam Check** | Paste a message and get a verdict with the reasons. It knows the difference between *"send your OTP"* (scam) and *"do not share your OTP"* (real bank alert) |
| **Add Real Data** | Upload an SMS backup from a phone. The scam messages are picked out, you tick the ones to keep, and the analysis reruns with them |
| **Wallet Check** | Type a number before sending money and see how many reports it has |
| **Fraud Rings** | Interactive map that links reports through shared wallets and websites |
| **Block Priority** | Shows a wallet company which wallets to check first to cut off the most scams |
| **Intelligence reports** | Strategic, operational and tactical reports, plus a weekly report |
| **STIX 2.1 export** | One TLP:AMBER file per ring, which other security tools can read |
| **Scam TTP matrix** | Pakistani scam techniques in a MITRE style, plus a Diamond Model for each ring |
| **Discord bot** | Forward a message to the bot and get the same check in chat |
| **Privacy by design** | Phone numbers, CNICs and emails are replaced **before** anything is saved |

## 📸 Screenshots

| Scam Check | One ring up close |
|---|---|
| ![Scam Check](docs/images/scam_check.png) | ![RING-01](docs/images/ring_01.png) |
| **Wallet Check** | **Block Priority** |
| ![Wallet Check](docs/images/wallet_check.png) | ![Block Priority](docs/images/block_priority.png) |
| **Overview** | **Wallet blocking vs number blocking** |
| ![Overview](docs/images/overview.png) | ![Impact](docs/images/impact.png) |
| **Add Real Data** (made-up backup) | |
| ![Add Real Data](docs/images/add_real_data.png) | |

The dashboard text is in Roman Urdu, because it is made for Pakistani users.

## ⚙️ How it works

![Pipeline: collect, protect, extract, group, connect, share](docs/images/pipeline.png)

### What is allowed to join two reports

| Evidence | Weight | Can it join reports into one ring? |
|---|---|---|
| Same wallet | 1.0 | Yes |
| Same website | 0.8 | Yes |
| Similar wording | 0.35 | Only if the wallets also share a contact phone, and the script is used by 3 wallets or fewer |
| Same phone | 0.2 | Never on its own, because SIMs are cheap and change hands |

A ring needs at least 2 reports. Each ring is rated **Strong, Moderate or Weak**, with the reasons written next to it.

## 📊 Results

| Test | Result |
|---|---|
| Planted gangs found (261 reports) | **12 of 12**, none mixed together, and no lone scam placed inside a ring |
| Wallet extraction on the synthetic reports | precision 1.00, recall 1.00 |
| Scale test: 6,000 reports, 40 gangs, each with its own script | 40 of 40 gangs found |
| Scale test: same size, gangs copying each other's scripts | 39 rings, because two gangs were joined |
| Scam Check on public, mostly English SMS (2,388 unseen messages) | precision **0.98**, recall **0.73**, F1 0.84 |
| Scam Check on a Roman Urdu dataset (508 unseen messages) | precision 1.00, recall 1.00 |
| Blocking 15 wallets vs 15 phone numbers | cuts off **57%** vs 35% of reports |

**Please read these honestly.** Ring results are on synthetic data. The Roman Urdu dataset looks template-based, so its perfect score will not hold on every real message. The English result shows what the system still misses: about one scam in four. In both scale tests, 7 of the 1,200 lone scams were wrongly placed inside a ring.

## 🚀 Getting started

You need **Python 3.11, 3.12 or 3.13** and internet for the first run (about 170 MB of packages).

### Windows, the easy way

1. Click **Code → Download ZIP** on this page and extract it.
2. Double-click **`START_BEHROOPIA.bat`**.

It installs everything, runs the pipeline and opens the dashboard at `http://localhost:8501`. Help for common problems is in [`HOW_TO_RUN.txt`](HOW_TO_RUN.txt).

### Any system, from the terminal

```bash
git clone https://github.com/talha-cybersec/BEHROOPIA.git
cd BEHROOPIA
python -m venv .venv
.venv\Scripts\activate            # Linux / macOS: source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
python -m streamlit run app.py
```

## 🔎 Use your own real data

Real rings need **real scam messages that contain a wallet number**. Public news and complaint sites almost never show the full wallet, so the best source is people's phones. One phone usually has 5 to 20 scam SMS. A ring only appears when the same wallet or link shows up on **different** phones, so collect from as many phones as you can (15 to 30 is a good target).

### From phones, on the dashboard (easiest)

1. On each Android phone, install **SMS Backup & Restore** (by SyncTech), choose **Keep this phone backed up**, turn on **Messages** only and back up to the phone. Copy the `.xml` file to the laptop.
2. Open the dashboard and go to **Add Real Data**. Upload one or more backup files.
3. The scam messages are shown with numbers masked. Untick any that are not scams or that contain someone's name.
4. Click **Add to project**. The messages are added on top of the old data and the analysis reruns, so new rings show up straight away.

The file is read on your own laptop. It is not uploaded anywhere and not saved; only the ticked messages are kept, in pseudonymized form.

### From phones, with a command

When you have many files at once:

   ```bash
   python import_sms.py phone_ali.xml phone_sara.xml
   ```

   Both ways read only the inbox, and only messages from **ordinary phone numbers** (03xx or landline) that are not saved contacts. Company senders such as *OPTP*, *Ufone* or *8558*, bank and wallet alerts, OTPs and normal chats are left out. A message from an unknown number needs one red flag (a link, a block threat, a prize, a fee) to be picked. Add `--all-senders` to also check company names and short codes.
3. The picked messages are **added** to `data/real_raw.txt` with their date. Open that file and delete any line that is not a scam or that contains someone's name.
4. Run `python run_all.py --real-only` and open the dashboard.

`import_sms.py` also reads a text file of hand-picked messages, either one per line or in `Date: ... / Text: ...` blocks.

### By hand

Create `data/real_raw.txt` with **one message per line**. You can start a line with the date, like `2026-12-01 | message`. [`data/real_raw.example.txt`](data/real_raw.example.txt) shows the format. Then run `python run_all.py --real-only`.

New messages are **added** to `data/real_reports.json`. Messages that are already there are skipped, so running it twice is safe.

### About the salt

The 43 real messages in this repository were saved with the **default salt**. New messages link to them only if you keep the default. For a real deployment with new data, start fresh with your own private salt, so nobody can check a known number against your saved IDs:

```bat
set BEHROOPIA_SALT=any-long-private-text
```

On Linux or macOS use `export BEHROOPIA_SALT=any-long-private-text`. Keep the same salt for every run and for the dashboard.

To go back to the demo data, run `python run_all.py`. Reports sent through the dashboard or the Discord bot are included in both modes.

**Before you load real messages**

- Use only messages from people who agreed to share them, and remove names by hand. The system replaces numbers, CNICs and emails, but not names.
- `data/real_raw.txt` and the `.xml` backups hold the original numbers and private messages. They are in `.gitignore` and must never be uploaded. Delete the backups once they are imported.
- Original numbers are not kept after processing. A company that wants to act on a wallet has to look it up in its own records.
- Saved IDs have the form `03XX-555NNNN`, which gives 10,000 IDs per network prefix. That is fine for a prototype. **For thousands of real wallets, make the ID longer in `pseudonymize.py`**, or two different wallets could get the same ID.

## 🤖 Discord bot (optional)

1. Create an application at <https://discord.com/developers/applications>, add a **Bot**, and copy its token.
2. On the Bot page, switch on **Message Content Intent**.
3. In **OAuth2 → URL Generator**, choose the scope `bot` and the permissions *Send Messages* and *Read Message History*, then open the link to invite the bot.
4. Run `START_DISCORD_BOT.bat` and paste the token when asked. On other systems, set `DISCORD_TOKEN` and run `python discord_bot.py`.

Send the bot a direct message, or mention it in a channel with the text you want to check. Never put the token in a file or share it.

| Setting | Default | Meaning |
|---|---|---|
| `DISCORD_TOKEN` | none | Bot token (required) |
| `DISCORD_RATE_LIMIT_COUNT` / `DISCORD_RATE_LIMIT_WINDOW` | `5` / `60` | Checks allowed per person, per number of seconds |
| `DISCORD_MIN_MSG_LEN` / `DISCORD_MAX_MSG_LEN` | `5` / `2000` | Accepted message length |
| `DISCORD_SUBMIT_PATH` | `data/submitted.jsonl` | Where reports are stored, with numbers already replaced |
| `DISCORD_LOG_LEVEL` | `INFO` | How much the bot writes to its log |

The bot reads text only. Usernames and user IDs are never saved. New reports appear on the map after the next pipeline run.

## 🧪 Tests and evaluation

```bash
python -m pytest -v          # 35 tests, no token or internet needed
python evaluate.py           # checks the result against the planted gangs
python scale.py 6000         # large synthetic test
python dataset_eval.py       # needs the two datasets, see datasets/README.md
```

## 📁 Project structure

```
BEHROOPIA/
├── START_BEHROOPIA.bat        # One-click start on Windows
├── START_DISCORD_BOT.bat
├── HOW_TO_RUN.txt
├── run_all.py                 # Runs the whole pipeline (--real-only for real data)
│
├── collector.py               # Collect: public advisories
├── import_sms.py              # Collect: scam messages from phone SMS backups
├── pseudonymize.py            # Protect: replaces numbers, CNICs and emails
├── ingest.py                  # Joins all sources into one file
├── extract.py                 # Finds wallets, phones, links, tricks (Urdu supported)
├── analyze.py                 # Grouping, fraud rings, evidence score, TTPs
├── stix_export.py             # STIX 2.1 bundles
├── report.py                  # Weekly report
│
├── app.py                     # Streamlit dashboard (15 pages)
├── graph_viz.py               # Interactive ring map
├── intel.py                   # PIRs, IOC table, intelligence reports, analyst feedback
├── wallet_intel.py            # Wallet Check and Block Priority
├── checker.py                 # Scam Check
├── scam_score.py              # Scam rules with weights and reasons
├── discord_bot.py             # Discord bot
├── simulate.py                # Wallet blocking vs phone blocking
│
├── generate_data.py           # Creates the synthetic reports and planted gangs
├── evaluate.py, scale.py, dataset_eval.py, checker_baseline.py
├── ttp_matrix.json            # Pakistan scam TTP matrix
├── neo4j_load.py, opencti_import.py          # Optional integrations
├── bot.py, ocr.py, voice.py                  # Optional Telegram, screenshot and voice modules
│
├── data/                      # Demo data (numbers replaced, links disabled)
├── datasets/                  # How to get the evaluation datasets
├── out/                       # Sample output: STIX bundles, reports, test results
├── tests/                     # 35 automated tests
└── docs/                      # Project report, demo video, screenshots, changelog
```

## ⚠️ Limitations

- The 12 rings in the demo are **planted, synthetic gangs**. They are not real people or real wallets.
- A ring is a **lead, not proof**. Only the wallet company or the authorities can confirm who owns a wallet.
- "No record found" does **not** mean a number is safe.
- Scam Check misses some job scams that mention a "salary", because that word also appears in real bank messages.
- Detection uses rules and text similarity, so new wording can be missed until the rules are updated.
- The Neo4j and OpenCTI scripts are included but were not tested against live servers.

## 🔮 Future work

- Work with a wallet company, telecom company or authority on real, consented reports
- Longer saved IDs and a database, for large amounts of real data
- A trained language model for Roman Urdu, next to the current rules
- Automatic pipeline runs when new reports arrive
- A WhatsApp channel, because most of these scams arrive there

## 🔐 Responsible use

This project is for education and defence. The repository contains no real phone or wallet numbers and no tokens. In the 43 real messages, numbers were replaced, names were removed and links were disabled. Please keep it that way if you contribute data.

## 👥 Team

- **Muhammad Talha** · [@talha-cybersec](https://github.com/talha-cybersec)
- **Haseeb Ahsan**
- **Muhammad Saim Chaudhry**
