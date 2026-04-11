import time
import random
import requests
import threading
from datetime import datetime
import google.generativeai as genai

from config import (
    GEMINI_API_KEY,
    FACEBOOK_PAGE_ID,
    FACEBOOK_ACCESS_TOKEN,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    PEAK_MIN, PEAK_MAX,
    OFFPEAK_MIN, OFFPEAK_MAX,
)
from topics import generate_topic
from prompts import PROMPTS
from blacklist import BLACKLIST

# ── Gemini setup ──────────────────────────────────────────────
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

# ── Manual topic queue — তুমি Telegram থেকে দিলে এখানে জমা হয়
manual_queue = []
last_update_id = 0  # Telegram polling tracker

# ─────────────────────────────────────────────────────────────
# TELEGRAM: Check for manual topic commands
# ─────────────────────────────────────────────────────────────
def check_telegram_commands():
    """Telegram এ তোমার message check করে manual topic নেয়"""
    global last_update_id
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        params = {"offset": last_update_id + 1, "timeout": 5}
        response = requests.get(url, params=params, timeout=10)
        data = response.json()

        if not data.get("ok"):
            return

        for update in data.get("result", []):
            last_update_id = update["update_id"]
            message = update.get("message", {})
            chat_id = str(message.get("chat", {}).get("id", ""))
            text = message.get("text", "").strip()

            # শুধু তোমার chat থেকে commands নেবে
            if chat_id != str(TELEGRAM_CHAT_ID):
                continue

            # /post <topic> — manual topic add
            if text.lower().startswith("/post "):
                topic_text = text[6:].strip()
                if topic_text:
                    manual_queue.append(topic_text)
                    send_telegram_message(f"✅ Queue তে add হয়েছে:\n*{topic_text}*\n\nQueue size: {len(manual_queue)}")

            # /post review:<topic> বা /post discussion:<topic> format
            elif text.lower().startswith("/queue"):
                if manual_queue:
                    queue_list = "\n".join([f"{i+1}. {t}" for i, t in enumerate(manual_queue)])
                    send_telegram_message(f"📋 *Current Queue:*\n{queue_list}")
                else:
                    send_telegram_message("📋 Queue empty — autopilot mode চলছে")

            # /skip — current topic skip করো
            elif text.lower() == "/skip":
                send_telegram_message("⏭️ Next post এ নতুন topic নেবে")

            # /status — bot status check
            elif text.lower() == "/status":
                send_telegram_message(
                    f"🤖 *Bot Status: Running*\n"
                    f"📋 Queue: {len(manual_queue)} topics\n"
                    f"🕐 Time: {datetime.now().strftime('%H:%M:%S')}"
                )

            # /help
            elif text.lower() == "/help":
                send_telegram_message(
                    "📖 *Commands:*\n\n"
                    "/post <topic> — manual topic দাও\n"
                    "Example: `/post Demon Slayer review`\n\n"
                    "/queue — queue দেখো\n"
                    "/status — bot status\n"
                    "/skip — এই topic skip করো\n\n"
                    "Topic না দিলে bot autopilot এ চলবে 🤖"
                )

    except Exception as e:
        pass  # Silently fail — bot চলতে থাকবে


def send_telegram_message(text):
    """Simple Telegram message sender"""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": "Markdown",
        }, timeout=10)
    except:
        pass


# ─────────────────────────────────────────────────────────────
# TOPIC SELECTOR: Manual queue first, then autopilot
# ─────────────────────────────────────────────────────────────
def get_next_topic():
    """Manual queue থাকলে সেটা নেয়, নাহলে Gemini autopilot"""
    if manual_queue:
        raw_topic = manual_queue.pop(0)
        print(f"  👤  Manual topic: {raw_topic}")

        # Type detect করো topic থেকে
        topic_lower = raw_topic.lower()
        if "vs " in topic_lower:
            post_type = "tournament"
        elif any(w in topic_lower for w in ["review", "watch", "recommend"]):
            post_type = "review"
        elif any(w in topic_lower for w in ["best", "worst", "top", "vote"]):
            post_type = "nomination"
        elif "?" in raw_topic:
            post_type = "discussion"
        else:
            post_type = random.choice(["review", "discussion"])

        return {"type": post_type, "topic": raw_topic, "source": "manual"}
    else:
        topic = generate_topic()
        topic["source"] = "auto"
        return topic


# ─────────────────────────────────────────────────────────────
# CONTENT SAFETY: Blacklist check
# ─────────────────────────────────────────────────────────────
def is_safe(content):
    content_lower = content.lower()
    for word in BLACKLIST:
        if word.lower() in content_lower:
            print(f"  🚫  Blacklisted: '{word}' — discarding")
            return False
    return True


# ─────────────────────────────────────────────────────────────
# GEMINI: Generate post content
# ─────────────────────────────────────────────────────────────
def generate_post(topic_obj):
    post_type = topic_obj["type"]
    topic     = topic_obj["topic"]
    prompt    = PROMPTS[post_type].format(topic=topic)

    for attempt in range(1, 4):
        print(f"  ✍️  Generating... (attempt {attempt})")
        response = model.generate_content(prompt)
        content  = response.text.strip()
        if is_safe(content):
            return content
        print(f"  ⚠️  Unsafe on attempt {attempt}, retrying...")

    raise ValueError("Failed to generate safe content after 3 attempts")


# ─────────────────────────────────────────────────────────────
# FACEBOOK: Post content
# ─────────────────────────────────────────────────────────────
def post_to_facebook(content):
    url     = f"https://graph.facebook.com/v19.0/{FACEBOOK_PAGE_ID}/feed"
    payload = {"message": content, "access_token": FACEBOOK_ACCESS_TOKEN}
    response = requests.post(url, data=payload, timeout=30)
    response.raise_for_status()
    return response.json().get("id", "unknown")


# ─────────────────────────────────────────────────────────────
# TELEGRAM: Log report
# ─────────────────────────────────────────────────────────────
def send_log(topic_obj, post_content, post_id, status="success", error=None):
    now      = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    preview  = post_content[:220] + "..." if len(post_content) > 220 else post_content
    ptype    = topic_obj.get("type", "?").upper()
    topic    = topic_obj.get("topic", "?")
    source   = "👤 Manual" if topic_obj.get("source") == "manual" else "🤖 Auto"

    if status == "success":
        msg = (
            f"🚀 *New Post Created*\n\n"
            f"*📝 Type:* {ptype}\n"
            f"*🎯 Topic:* {topic}\n"
            f"*{source}*\n"
            f"*🕐 Time:* {now}\n"
            f"*📌 Post ID:* `{post_id}`\n\n"
            f"*📄 Preview:*\n{preview}"
        )
    else:
        msg = (
            f"❌ *Post Failed*\n\n"
            f"*📝 Type:* {ptype}\n"
            f"*🎯 Topic:* {topic}\n"
            f"*🕐 Time:* {now}\n"
            f"*⚠️ Error:* {error}"
        )
    send_telegram_message(msg)


# ─────────────────────────────────────────────────────────────
# SMART SLEEP: Peak vs off-peak (BD time = UTC+6)
# ─────────────────────────────────────────────────────────────
def smart_sleep():
    bd_hour = (datetime.utcnow().hour + 6) % 24  # Convert UTC to BD time

    if 1 <= bd_hour < 9:  # 1AM - 9AM BD = off peak
        wait = random.randint(OFFPEAK_MIN, OFFPEAK_MAX)
        label = "off-peak 🌙"
    else:
        wait = random.randint(PEAK_MIN, PEAK_MAX)
        label = "peak 🔥"

    print(f"  ⏳  [{label}] Next post in {wait} min (BD time: {bd_hour:02d}:xx)")
    time.sleep(wait * 60)


# ─────────────────────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────────────────────
def run():
    print("=" * 55)
    print("  🐸  WEEB CORNER BD — Auto Poster Started")
    print("  🤖  Autopilot ON — Gemini generates topics")
    print("  👤  Manual mode: /post <topic> in Telegram")
    print(f"  ⏱️   Peak: {PEAK_MIN}-{PEAK_MAX} min | Off-peak: {OFFPEAK_MIN}-{OFFPEAK_MAX} min")
    print("  Press Ctrl+C to stop")
    print("=" * 55)

    # Send startup message to Telegram
    send_telegram_message(
        "🟢 *Weeb Corner BD Bot Started!*\n\n"
        "🤖 Autopilot mode active\n"
        "Send /help to see commands"
    )

    while True:
        # Check for manual commands from Telegram
        check_telegram_commands()

        topic_obj = get_next_topic()
        source_label = "👤 MANUAL" if topic_obj.get("source") == "manual" else "🤖 AUTO"
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [{source_label}] [{topic_obj['type'].upper()}] {topic_obj['topic']}")

        try:
            content = generate_post(topic_obj)
            print("  📤  Posting to Facebook...")
            post_id = post_to_facebook(content)
            print(f"  ✅  Done! Post ID: {post_id}")
            send_log(topic_obj, content, post_id, status="success")

        except Exception as e:
            print(f"  ❌  Error: {e}")
            send_log(topic_obj, "", "", status="failed", error=str(e))

        smart_sleep()


if __name__ == "__main__":
    run()
