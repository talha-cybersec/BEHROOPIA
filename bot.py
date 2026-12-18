"""Telegram bot: text, screenshot (OCR) aur voice note (Whisper) teeno leta hai.
1) @BotFather se token  2) PowerShell: $env:TELEGRAM_TOKEN="token"  3) python bot.py"""
import os, json, datetime, tempfile
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes
import checker

def save(text, source):
    with open("data/submitted.jsonl", "a", encoding="utf-8") as f:   # sirf text save, user ka naam/ID nahi
        f.write(json.dumps({"text": text, "date": str(datetime.date.today()), "source": source}, ensure_ascii=False) + "\n")

async def reply_for(update, text, source):
    if not text.strip():
        await update.message.reply_text("Text samajh nahi aaya. Saaf screenshot ya text bhejein."); return
    r = checker.check(text); save(text, source)
    await update.message.reply_text(r["reply"])

async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await reply_for(update, update.message.text, "telegram-text")

async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    import ocr
    f = await update.message.photo[-1].get_file()
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "shot.jpg"); await f.download_to_drive(p)
        text = ocr.image_to_text(p)
    await reply_for(update, text, "telegram-ocr")

async def on_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    import voice
    await update.message.reply_text("Voice sun raha hoon, thora intezar...")
    f = await (update.message.voice or update.message.audio).get_file()
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "note.ogg"); await f.download_to_drive(p)
        text = voice.audio_to_text(p)
    await reply_for(update, text, "telegram-voice")

app = ApplicationBuilder().token(os.environ["TELEGRAM_TOKEN"]).build()
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
app.add_handler(MessageHandler(filters.PHOTO, on_photo))
app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_voice))
print("Bot chal raha hai... (band karne ke liye Ctrl+C)"); app.run_polling()
