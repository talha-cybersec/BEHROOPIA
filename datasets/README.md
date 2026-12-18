# Evaluation datasets

These two datasets were used only to **measure** the Scam Check. They never enter the pipeline or the fraud-ring graph.
The files are not included here because their licence or original source could not be confirmed, and one of them contains full phone numbers.

| File expected in this folder | What it is | Where to get it |
|---|---|---|
| `sms_rafiyz.csv` | 5,000+ mostly English SMS labelled fraud / Promotional / Normal (4,894 used after removing duplicates) | [`rafiyz/Spam-SMS`](https://github.com/rafiyz/Spam-SMS): download `sms.csv` and rename it. Please credit the author. |
| `phishing_dataset_1000.xlsx` | 1,000 Roman Urdu messages (405 scam, 595 genuine). Columns: `ID, Raw_text, Labels, Source_Type, Normalized_text` | Original source not recorded. Any file with the same columns works. |

Run the evaluation again with:

```bash
python dataset_eval.py
```

The script skips a file that is missing. Saved results are in [`out/dataset_eval.json`](../out/dataset_eval.json) and on the dashboard's **Evaluation** page.
