import asyncio
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path

import yt_dlp
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "49"))  # সাধারণ Bot API সীমা ~50MB
LOCAL_API_URL = os.getenv("LOCAL_API_URL", "").strip()  # ঐচ্ছিক: লোকাল Bot API (২GB পর্যন্ত)
MAX_PARALLEL = int(os.getenv("MAX_PARALLEL", "3"))

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
log = logging.getLogger("dlbot")

URL_RE = re.compile(r"https?://[^\s]+")
SEM = asyncio.Semaphore(MAX_PARALLEL)

WELCOME = (
    "👋 স্বাগতম!\n\n"
    "যেকোনো ভিডিও/অডিও লিংক পাঠান — আমি ডাউনলোড করে দেব।\n"
    "YouTube, Facebook, Instagram, TikTok, Twitter/X, Vimeo, Dailymotion, "
    "SoundCloud, Reddit সহ ৫০০+ ওয়েবসাইট সাপোর্ট করে।\n\n"
    "👉 লিংক পাঠান, তারপর Video বা Audio বেছে নিন।"
)


def build_opts(kind: str, quality: str, outdir: str) -> dict:
    limit = f"{MAX_FILE_MB}M"
    opts = {
        "outtmpl": os.path.join(outdir, "%(title).60s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_FILE_MB * 1024 * 1024,
        "restrictfilenames": False,
        "retries": 3,
        "socket_timeout": 30,
    }
    if kind == "audio":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
        ]
    else:
        h = int(quality)
        opts["format"] = (
            f"bv*[height<={h}][filesize<{limit}]+ba[filesize<{limit}]/"
            f"b[height<={h}][filesize<{limit}]/"
            f"bv*[height<={h}]+ba/b[height<={h}]/b"
        )
        opts["merge_output_format"] = "mp4"
    return opts


def download(url: str, kind: str, quality: str, outdir: str):
    with yt_dlp.YoutubeDL(build_opts(kind, quality, outdir)) as ydl:
        info = ydl.extract_info(url, download=True)
    files = sorted(Path(outdir).glob("*"), key=lambda p: p.stat().st_size, reverse=True)
    files = [f for f in files if f.suffix not in (".part", ".ytdl", ".json")]
    return (files[0] if files else None), info


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME)


async def on_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = URL_RE.search(update.message.text or "")
    if not m:
        await update.message.reply_text("❌ সঠিক লিংক পাঠান (http:// বা https:// দিয়ে শুরু)।")
        return
    context.user_data["url"] = m.group(0)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎬 720p", callback_data="video:720"),
                InlineKeyboardButton("🎬 480p", callback_data="video:480"),
                InlineKeyboardButton("🎬 360p", callback_data="video:360"),
            ],
            [InlineKeyboardButton("🎵 Audio (MP3)", callback_data="audio:0")],
        ]
    )
    await update.message.reply_text("কী ডাউনলোড করবেন?", reply_markup=kb)


async def on_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    url = context.user_data.get("url")
    if not url:
        await q.edit_message_text("⚠️ আবার লিংক পাঠান।")
        return
    kind, quality = q.data.split(":")
    await q.edit_message_text("⏳ ডাউনলোড হচ্ছে, একটু অপেক্ষা করুন...")

    tmp = tempfile.mkdtemp(prefix="dl_")
    try:
        async with SEM:
            loop = asyncio.get_running_loop()
            path, info = await loop.run_in_executor(None, download, url, kind, quality, tmp)

        if not path or not path.exists():
            await q.edit_message_text(
                f"❌ ফাইল পাওয়া যায়নি বা সাইজ {MAX_FILE_MB}MB এর বেশি। কম কোয়ালিটি বা Audio চেষ্টা করুন।"
            )
            return
        size_mb = path.stat().st_size / 1024 / 1024
        if size_mb > MAX_FILE_MB + 1:
            await q.edit_message_text(f"❌ ফাইল {size_mb:.1f}MB — টেলিগ্রাম সীমা ছাড়িয়ে গেছে।")
            return

        await q.edit_message_text("📤 আপলোড হচ্ছে...")
        title = (info or {}).get("title", "")[:200]
        chat = q.message.chat_id
        with open(path, "rb") as f:
            if kind == "audio":
                await context.bot.send_audio(chat, f, title=title, caption=title,
                                             read_timeout=600, write_timeout=600)
            else:
                try:
                    await context.bot.send_video(chat, f, caption=title, supports_streaming=True,
                                                 read_timeout=600, write_timeout=600)
                except Exception:
                    f.seek(0)
                    await context.bot.send_document(chat, f, caption=title,
                                                    read_timeout=600, write_timeout=600)
        await q.delete_message()
    except yt_dlp.utils.DownloadError as e:
        log.warning("download error: %s", e)
        await q.edit_message_text("❌ ডাউনলোড করা যায়নি। লিংকটি ঠিক আছে কিনা বা ভিডিওটি প্রাইভেট কিনা দেখুন।")
    except Exception:
        log.exception("unexpected")
        await q.edit_message_text("❌ কিছু সমস্যা হয়েছে। পরে আবার চেষ্টা করুন।")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN সেট করা নেই। .env ফাইল দেখুন।")
    builder = Application.builder().token(BOT_TOKEN).concurrent_updates(True)
    if LOCAL_API_URL:
        builder = builder.base_url(f"{LOCAL_API_URL}/bot").local_mode(True)
    app = builder.build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_link))
    app.add_handler(CallbackQueryHandler(on_choice))
    log.info("Bot started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
