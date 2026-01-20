import subprocess
import sys
import asyncio
import sqlite3
from datetime import datetime, timedelta

# --- 1. تثبيت المكاتب ---
required = ["pyrogram", "tgcrypto", "feedparser", "nest_asyncio", "deep-translator"]
for lib in required:
    try:
        __import__(lib.replace("-", "_"))
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", lib])

from pyrogram import Client, filters, idle
import feedparser
import nest_asyncio
from deep_translator import GoogleTranslator

nest_asyncio.apply()

# --- 2. الإعدادات ---
API_ID = 32921024
API_HASH = "ae92f9122a825b04879b54550dc23d0a"
BOT_TOKEN = "8331367642:AAE8BXUd8GB7HzVlCRdEeGL4PA-gkTUtOig"
ADMINS = [1721855808]

app = Client("news_bot_final", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

# --- 3. قاعدة البيانات ---
db = sqlite3.connect("news_bot.db", check_same_thread=False)
cur = db.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY)")
cur.execute("CREATE TABLE IF NOT EXISTS sources (url TEXT PRIMARY KEY, last_title TEXT)")
db.commit()

# --- 4. استخراج الصورة ---
def get_image(entry):
    if hasattr(entry, 'media_content'): return entry.media_content[0]['url']
    if hasattr(entry, 'enclosures') and entry.enclosures: return entry.enclosures[0]['href']
    if 'image' in entry: return entry.image.href
    return None

# --- 5. ميزة "شنو الاخبار" (نص + صورة بدون روابط) ---
@app.on_message(filters.text & filters.regex(r"^شنو الاخبار$"))
async def manual_news(_, msg):
    cur.execute("INSERT OR IGNORE INTO chats VALUES (?)", (msg.chat.id,))
    db.commit()
    
    status = await msg.reply("جاري جلب أخبار الساعة الأخيرة... 🔎")
    cur.execute("SELECT url FROM sources")
    sources = cur.fetchall()
    
    found = False
    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
    translator = GoogleTranslator(source='auto', target='ar')

    for (url,) in sources:
        feed = feedparser.parse(url)
        for entry in feed.entries:
            try:
                pub_time = datetime(*entry.published_parsed[:6])
                if pub_time > one_hour_ago:
                    found = True
                    title_ar = translator.translate(entry.title)
                    img = get_image(entry)
                    
                    caption_text = f"🆕 **خبر جديد:**\n\n{title_ar}\n\n✍️ بواسطة: Mohammed | NEWS"
                    
                    if img: await msg.reply_photo(photo=img, caption=caption_text)
                    else: await msg.reply(caption_text)
                    await asyncio.sleep(0.5)
            except: continue

    if not found: await status.edit("ماكو أخبار جديدة بآخر ساعة. ✨")
    else: await status.delete()

# --- 6. النشر التلقائي (نص + صورة) ---
async def auto_check_loop():
    while True:
        cur.execute("SELECT url, last_title FROM sources")
        for url, last_title in cur.fetchall():
            feed = feedparser.parse(url)
            if feed.entries:
                entry = feed.entries[0]
                if entry.title != last_title:
                    translator = GoogleTranslator(source='auto', target='ar')
                    title_ar = translator.translate(entry.title)
                    img = get_image(entry)
                    caption_text = f"📢 **خبر عاجل:**\n\n{title_ar}\n\n✍️ بواسطة: Mohammed | NEWS"
                    
                    cur.execute("SELECT id FROM chats")
                    for (chat_id,) in cur.fetchall():
                        try:
                            if img: await app.send_photo(chat_id, photo=img, caption=caption_text)
                            else: await app.send_message(chat_id, caption_text)
                            await asyncio.sleep(0.3)
                        except: pass
                    
                    cur.execute("UPDATE sources SET last_title=? WHERE url=?", (entry.title, url))
                    db.commit()
        await asyncio.sleep(300)

# --- 7. الأوامر ---
@app.on_message(filters.command("start"))
async def start(_, msg):
    cur.execute("INSERT OR IGNORE INTO chats VALUES (?)", (msg.chat.id,))
    db.commit()
    await msg.reply("أهلاً  البوت مفعل. أرسل 'شنو الاخبار' للحصول على آخر التحديثات بصورها. 📸")

@app.on_message(filters.command("addrss") & filters.user(ADMINS))
async def add_rss(_, msg):
    if len(msg.command) > 1:
        cur.execute("INSERT OR IGNORE INTO sources VALUES (?, ?)", (msg.command[1], ""))
        db.commit()
        await msg.reply("تمت إضافة المصدر. ✅")

# --- 8. التشغيل ---
async def main():
    await app.start()
    asyncio.create_task(auto_check_loop())
    print("البوت يعمل بنجاح...")
    await idle()

if __name__ == "__main__":
    asyncio.run(main())
