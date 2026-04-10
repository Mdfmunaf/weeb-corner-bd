import time
import random
import requests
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
from topics import TOPICS
from prompts import PROMPTS
from blacklist import BLACKLIST

# ── Gemini setup ──────────────────────────────────────────────
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

# Track used topics so we don't repeat too soon
used_topics = []

# ─────────────────────────────────────────────────────────────
# HELPER: Get next topic (shuffle when all used)
# ─────────────────────────────────────────────────────────────
def get_next_topic():
    global used_topics
    remaining = [t for t in TOPICS if t not in used_topics]
    if not remaining:
        used_topics = []
        remaining = TOPICS[:]
        print("  🔄  All topics used — reshuffling...")
    topic = random.choice(remaining)
    used_topics.append(topic)
    return topic


# ─────────────────────────────────────────────────────────────
# HELPER: Check blacklist before posting
# ─────────────────────────────────────────────────────────────
def is_safe(content):
    content_lower = content.lower()
    for word in BLACKLIST:
        if word.lower() in content_lower:
            print(f"  🚫  Blacklisted word found: '{word}' — discarding post")
            return False
    return True


# ─────────────────────────────────────────────────────────────
# HELPER: Generate post with Gemini (retries up to 3 times)
# ─────────────────────────────────────────────────────────────
def generate_post(topic_obj):
    post_type = topic_obj["type"]
    topic     = topic_obj["topic"]
    prompt    = PROMPTS[post_type].format(topic=topic)

    for attempt in range(1, 4):  # max 3 attempts
        print(f"  ✍️  Generating... (attempt {attempt})")
        response = model.generate_content(prompt)
        content  = response.text.strip()

        if is_safe(content):
            return content
        else:
            print(f"  ⚠️  Unsafe content on attempt {attempt}, retrying...")

    raise ValueError("Failed to generate safe content after 3 attempts")


# ─────────────────────────────────────────────────────────────
# HELPER: Post to Facebook
# ─────────────────────────────────────────────────────────────
def post_to_facebook(content):
    url     = f"https://graph.facebook.com/v19.0/{FACEBOOK_PAGE_ID}/feed"
    payload = {
        "message":      content,
        "access_token": FACEBOOK_ACCESS_TOKEN,
    }
    response = requests.post(url, data=payload, timeout=30)
    response.raise_for_status()
    return response.json().get("id", "unknown")


# ─────────────────────────────────────────────────────────────
# HELPER: Send Telegram log
# ─────────────────────────────────────────────────────────────
def send_telegram_log(topic_obj, post_content, post_id, status="success", error=None):
    now       = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    preview   = post_content[:220] + "..." if len(post_content) > 220 else post_content
    post_type = topic_obj.get("type", "?").upper()
    topic     = topic_obj.get("topic", "?")

    if status == "success":
        message = (
            f"🚀 *New Post Created*\n\n"
            f"*📝 Type:* {post_type}\n"
            f"*🎯 Topic:* {topic}\n"
            f"*🕐 Time:* {now}\n"
            f"*📌 Post ID:* `{post_id}`\n\n"
            f"*📄 Preview:*\n{preview}"
        )
    else:
        message = (
            f"❌ *Post Failed*\n\n"
            f"*📝 Type:* {post_type}\n"
            f"*🎯 Topic:* {topic}\n"
            f"*🕐 Time:* {now}\n"
            f"*⚠️ Error:* {error}"
        )

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    requests.post(url, data={
        "chat_id":    TELEGRAM_CHAT_ID,
        "text":       message,
        "parse_mode": "Markdown",
    }, timeout=15)


# ─────────────────────────────────────────────────────────────
# HELPER: Smart sleep — peak vs off-peak hours (BD time)
# ─────────────────────────────────────────────────────────────
def smart_sleep():
    current_hour = datetime.now().hour  # Railway uses UTC, adjust if needed

    # Off-peak: 1AM - 8AM BD time (roughly UTC 7PM - 2AM)
    if 19 <= current_hour or current_hour < 2:
        wait = random.randint(OFFPEAK_MIN, OFFPEAK_MAX)
        label = "off-peak 🌙"
    else:
        wait = random.randint(PEAK_MIN, PEAK_MAX)
        label = "peak 🔥"

    print(f"  ⏳  [{label}] Next post in {wait} minutes...")
    time.sleep(wait * 60)


# ─────────────────────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────────────────────
def run():
    print("=" * 55)
    print("  🐸  WEEB CORNER BD — Auto Poster Started")
    print(f"  📦  Topics loaded: {len(TOPICS)}")
    print(f"  ⏱️   Peak interval: {PEAK_MIN}-{PEAK_MAX} mins")
    print(f"  🌙  Off-peak interval: {OFFPEAK_MIN}-{OFFPEAK_MAX} mins")
    print("  Press Ctrl+C to stop")
    print("=" * 55)

    while True:
        topic_obj = get_next_topic()
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [{topic_obj['type'].upper()}] {topic_obj['topic']}")

        try:
            # Generate content (with blacklist check + retry)
            content = generate_post(topic_obj)

            # Post to Facebook
            print("  📤  Posting to Facebook...")
            post_id = post_to_facebook(content)
            print(f"  ✅  Done! Post ID: {post_id}")

            # Log to Telegram
            send_telegram_log(topic_obj, content, post_id, status="success")

        except Exception as e:
            print(f"  ❌  Error: {e}")
            send_telegram_log(topic_obj, "", "", status="failed", error=str(e))

        # Smart sleep based on time of day
        smart_sleep()


if __name__ == "__main__":
    run()

