# Telegram Video/Audio Downloader Bot

yt-dlp ভিত্তিক বট — YouTube, Facebook, Instagram, TikTok, Twitter/X, Vimeo, SoundCloud সহ ৫০০+ সাইট থেকে ভিডিও/অডিও ডাউনলোড।

## সেটআপ
1. Python 3.10+ এবং **ffmpeg** ইনস্টল করুন (Ubuntu: `sudo apt install ffmpeg`)
2. প্রজেক্ট ফোল্ডারে:
   ```
   pip install -r requirements.txt
   cp .env.example .env      # তারপর .env এ BOT_TOKEN বসান
   python bot.py
   ```
3. টেলিগ্রামে বট খুলে `/start` দিন, লিংক পাঠান।

## Docker
```
docker build -t dlbot .
docker run -d --restart=always --env-file .env dlbot
```

## নোট
- সাধারণ Bot API তে সর্বোচ্চ ~50MB ফাইল পাঠানো যায়। বড় ফাইলের জন্য লোকাল Bot API সার্ভার চালিয়ে `.env` এ `LOCAL_API_URL` দিন।
- সাইট আপডেট হলে ডাউনলোড ফেল করতে পারে: `pip install -U yt-dlp`
- প্রাইভেট/DRM সুরক্ষিত ভিডিও ডাউনলোড হবে না। কপিরাইট আইন মেনে ব্যবহার করুন।

## Railway এ ডিপ্লয়
1. এই ফাইলগুলো একটি GitHub রিপোতে আপলোড করুন (`.env` নয়)।
2. Railway → New Project → Deploy from GitHub repo → রিপো সিলেক্ট করুন।
3. সার্ভিসের **Variables** ট্যাবে `BOT_TOKEN` যোগ করুন।
4. ডিপ্লয় শেষ হলে বট চালু। এটি পোর্ট/ডোমেইন ছাড়াই চলে (polling), তাই Generate Domain দরকার নেই।
