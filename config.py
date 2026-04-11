# =============================================
#        WEEB CORNER BD — CONFIG
#        এখানে তোমার credentials বসাও
# =============================================

GEMINI_API_KEY      = "YOUR_GEMINI_API_KEY"

FACEBOOK_PAGE_ID    = "61552089196980"
FACEBOOK_ACCESS_TOKEN = "YOUR_PERMANENT_PAGE_TOKEN"

TELEGRAM_BOT_TOKEN  = "YOUR_TELEGRAM_BOT_TOKEN"
TELEGRAM_CHAT_ID    = "YOUR_TELEGRAM_CHAT_ID"

# ── Posting interval (minutes) ──────────────
# Bot নিজেই randomize করবে, এগুলো শুধু range
PEAK_MIN    = 45   # 10AM-11PM এর মধ্যে minimum wait
PEAK_MAX    = 90   # 10AM-11PM এর মধ্যে maximum wait
OFFPEAK_MIN = 180  # 1AM-8AM এর মধ্যে minimum wait
OFFPEAK_MAX = 300  # 1AM-8AM এর মধ্যে maximum wait
