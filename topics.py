import random
import google.generativeai as genai
from config import GEMINI_API_KEY

genai.configure(api_key=GEMINI_API_KEY)
topic_model = genai.GenerativeModel("gemini-1.5-flash")

POST_TYPES = ["review", "discussion", "nomination", "tournament", "cringe"]

# Fallback list — শুধু Gemini fail করলে use হবে
FALLBACK_TOPICS = [
    {"type": "review", "topic": "Vinland Saga"},
    {"type": "discussion", "topic": "Isekai genre কি overrated?"},
    {"type": "nomination", "topic": "Best anime villain of all time"},
    {"type": "tournament", "topic": "Goku vs Saitama"},
    {"type": "cringe", "topic": "Anime দেখা মানুষ কি আলাদা হয়?"},
]

def generate_topic():
    """Gemini দিয়ে fresh topic generate করে — কখনো শেষ হবে না"""
    post_type = random.choice(POST_TYPES)

    type_instructions = {
        "review": "Name a single anime series or movie (any era, any genre) that would make an interesting review or recommendation post. Include both popular and obscure titles.",
        "discussion": "Create a spicy, debatable anime opinion or question that would make fans argue in comments. Can be about anime in general, specific shows, studios, or industry topics.",
        "nomination": "Suggest a fun anime award category or ranking topic that fans can vote on in comments.",
        "tournament": "Pick two anime characters from ANY anime for a versus battle. Make it interesting — could be from same or different shows.",
        "cringe": "Create a slightly cringe but relatable anime fan topic that would get reactions and shares on a Bangladeshi Facebook page.",
    }

    prompt = f"""You are generating topic ideas for a Bangladeshi anime Facebook page called "Weeb Corner BD".

Task: {type_instructions[post_type]}

Rules:
- Output ONLY the topic/title itself — no explanation, no extra text
- For tournament: format as "Character A vs Character B"  
- For review: just the anime name
- For others: one short sentence or phrase
- Be creative and vary between popular (AOT, JJK, Naruto) and hidden gems
- Sometimes suggest seasonal/recent anime too

Output the topic only:"""

    try:
        response = topic_model.generate_content(prompt)
        topic = response.text.strip().strip('"').strip("'")
        return {"type": post_type, "topic": topic}
    except Exception as e:
        print(f"  ⚠️  Topic generation failed: {e} — using fallback")
        return random.choice(FALLBACK_TOPICS)
