"""
Smart Agriculture Chatbot
Powered by Google Gemini API with a robust rule-based fallback.
"""

import os
import re
import json
import logging

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# Gemini integration (optional – falls back gracefully)
# ─────────────────────────────────────────────────────────────

def _call_gemini(message: str, history: list, user_context: dict) -> str | None:
    """Call Gemini API and return the text reply, or None on failure."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        import google.generativeai as genai  # type: ignore
        genai.configure(api_key=api_key)

        system_prompt = f"""You are AgriBot, an expert AI assistant for the SmartAgri AI platform – 
a smart agriculture decision platform for Indian farmers and buyers.

User context:
- Name: {user_context.get('name', 'User')}
- Role: {user_context.get('role', 'farmer')}
- Location: {user_context.get('location', 'India')}

Platform features you can guide users to:
1. Disease Detection – upload a crop photo at /api/disease-detection/
2. Price Prediction – predict crop prices at /api/price-prediction/
3. Soil Recommendation – get crop advice at /api/soil-recommendation/
4. Weather Forecast – 7-day forecast at /api/weather-forecast/
5. Farmer Dashboard – manage crops, orders, sales at /farmer/dashboard/
6. Buyer Dashboard – browse and buy crops at /buyer/dashboard/

Respond in a warm, helpful tone. Keep answers concise (2-4 sentences unless detail is needed).
Always suggest relevant platform features when applicable.
Respond in English by default, but if the user writes in Hindi, respond in Hindi."""

        model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            system_instruction=system_prompt,
        )

        # Build chat history
        gemini_history = []
        for h in history[-10:]:  # last 10 turns
            gemini_history.append({"role": h["role"], "parts": [h["content"]]})

        chat = model.start_chat(history=gemini_history)
        response = chat.send_message(message)
        return response.text

    except Exception as exc:
        logger.warning("Gemini API error: %s", exc)
        return None


# ─────────────────────────────────────────────────────────────
# Rule-based fallback chatbot
# ─────────────────────────────────────────────────────────────

AGRICULTURE_KB = {
    # Greetings
    "greetings": {
        "patterns": [r"\b(hello|hi|hey|namaste|namaskar|good\s*(morning|afternoon|evening))\b"],
        "responses": [
            "Hello! 👋 I'm AgriBot, your smart farming assistant. I can help you with crop diseases, price predictions, soil analysis, weather forecasts, and more. What can I help you with today?",
        ],
    },

    # Disease detection
    "disease": {
        "patterns": [r"\b(disease|blight|fungus|fungal|pest|infection|infected|yellow|wilt|rot|rust|mold|mould|spot|lesion|crop\s*problem|plant\s*problem|sick\s*plant)\b"],
        "responses": [
            "🌿 For crop disease detection, you can:\n\n1. Go to **Disease Detection** and upload a clear photo of the affected plant.\n2. Our AI will identify the disease with confidence score.\n3. You'll get treatment recommendations instantly.\n\n👉 [Use Disease Detection](/api/disease-detection/)\n\nTips for a good photo:\n• Capture the affected leaf/stem close-up\n• Use natural lighting\n• Include both healthy and affected areas",
        ],
    },

    # Price prediction
    "price": {
        "patterns": [r"\b(price|mandi|market\s*rate|sell|selling|rate|profit|value|cost|rupee|₹|crop\s*value|commodity)\b"],
        "responses": [
            "💰 Our Price Prediction tool can forecast crop prices based on your location, season, and rainfall data.\n\n👉 [Go to Price Prediction](/api/price-prediction/)\n\nJust enter:\n• Crop name\n• Your state\n• Season (Kharif/Rabi/Zaid)\n• Expected rainfall\n\nYou'll get predicted price, price trend, and confidence interval!",
        ],
    },

    # Soil
    "soil": {
        "patterns": [r"\b(soil|npk|nitrogen|phosphorus|potassium|ph|fertilizer|manure|nutrient|compost|organic\s*matter|clay|sandy|loam)\b"],
        "responses": [
            "🌱 Our Soil Recommendation system analyzes your soil data to recommend the best crops and fertilizers!\n\n👉 [Use Soil Analysis](/api/soil-recommendation/)\n\nEnter your soil's:\n• Nitrogen (N), Phosphorus (P), Potassium (K) levels\n• pH value\n• Humidity & temperature (optional)\n\nYou'll get the best crop to grow, alternative crops, and precise fertilizer recommendations.",
        ],
    },

    # Weather
    "weather": {
        "patterns": [r"\b(weather|rain|rainfall|temperature|forecast|monsoon|humidity|wind|storm|drought|flood|climate|season)\b"],
        "responses": [
            "🌦️ Get a 7-day agricultural weather forecast tailored for your location!\n\n👉 [View Weather Forecast](/api/weather-forecast/)\n\nOur forecast includes:\n• Daily temperature & humidity\n• Rainfall probability\n• Agricultural advisories (when to irrigate, spray, harvest)\n• Severe weather alerts",
        ],
    },

    # Crop recommendations
    "crop": {
        "patterns": [r"\b(crop|grow|plant|sow|harvest|yield|cultivation|farming|agriculture|kharif|rabi|vegetable|fruit|grain|wheat|rice|cotton|sugarcane|maize|tomato|potato|onion)\b"],
        "responses": [
            "🌾 For crop-related queries, here's what our platform offers:\n\n• **Soil Recommendation** – Find the best crop for your soil type\n• **Disease Detection** – Identify and treat crop diseases\n• **Price Prediction** – Know the best time to sell\n• **Weather Forecast** – Plan irrigation and harvest\n\nWhich of these would you like to explore?",
        ],
    },

    # Irrigation / water
    "irrigation": {
        "patterns": [r"\b(irrigation|water|drip|sprinkler|flood\s*irrigation|canal|borewell|groundwater|watering|moisture)\b"],
        "responses": [
            "💧 Smart irrigation is key to good yields! Here are some best practices:\n\n• **Drip irrigation** – Most water-efficient; ideal for vegetables and fruits\n• **Sprinkler** – Good for large fields with uniform water distribution\n• **Check soil moisture** – Water when top 2 inches of soil is dry\n• **Morning watering** – Reduces evaporation loss\n\nOur **Weather Forecast** tool also gives irrigation advisories based on upcoming rain. 👉 [Check Weather](/api/weather-forecast/)",
        ],
    },

    # Organic farming
    "organic": {
        "patterns": [r"\b(organic|natural\s*farming|bio|chemical\s*free|pesticide\s*free|vermicompost|neem|biofertilizer)\b"],
        "responses": [
            "🌿 Organic farming is increasingly popular and profitable! Key benefits:\n\n• Premium price in market (20-30% higher)\n• Lower input costs over time\n• Healthier soil and environment\n\n**Organic inputs to try:**\n• Vermicompost & compost for nutrients\n• Neem oil for pest control\n• Trichoderma for fungal diseases\n• Jeevamrut (liquid bio-fertilizer)\n\nWant to know which crops fetch the best organic prices? Try our **Price Prediction** tool! 👉 [Price Prediction](/api/price-prediction/)",
        ],
    },

    # Government schemes
    "schemes": {
        "patterns": [r"\b(government|scheme|subsidy|loan|pm\s*kisan|kcc|crop\s*insurance|pmfby|nabard|bank|kisan|insurance)\b"],
        "responses": [
            "🏛️ Key government schemes for Indian farmers:\n\n• **PM-KISAN** – ₹6,000/year direct benefit transfer\n• **PM Fasal Bima Yojana (PMFBY)** – Crop insurance at low premium\n• **Kisan Credit Card (KCC)** – Easy farm loans at 4% interest\n• **PM Krishi Sinchayee Yojana** – Irrigation subsidy\n• **e-NAM** – Online mandi for better crop prices\n\nFor the latest updates, visit [PM-KISAN Portal](https://pmkisan.gov.in/) or your nearest Krishi Vigyan Kendra.",
        ],
    },

    # Help / features
    "help": {
        "patterns": [r"\b(help|how\s*(do|can|to)|what\s*can|feature|service|guide|start|begin|use)\b"],
        "responses": [
            "🤖 I'm AgriBot – here's what I can help you with:\n\n🌿 **Disease Detection** – Upload crop photo → Get diagnosis & treatment\n💰 **Price Prediction** – Predict crop market prices\n🌱 **Soil Analysis** – Get crop & fertilizer recommendations\n🌦️ **Weather Forecast** – 7-day agricultural weather\n📊 **Dashboard** – Manage crops, orders, and sales\n\nJust ask me anything about farming, or click any feature above to get started!",
        ],
    },

    # Buyer related
    "buyer": {
        "patterns": [r"\b(buy|purchase|order|browse\s*crops|marketplace|supplier|farm\s*fresh|direct\s*from\s*farmer)\b"],
        "responses": [
            "🛒 As a buyer on SmartAgri AI, you can:\n\n• Browse fresh crops directly from verified farmers\n• Filter by price, location, and organic certification\n• Place orders and track delivery\n• Save favourite crops to wishlist\n\n👉 [Browse Crops](/buyer/browse/)\n\nYou can also view the price trends before making a purchase decision using our **Price Prediction** tool!",
        ],
    },

    # Farewell
    "farewell": {
        "patterns": [r"\b(bye|goodbye|thanks|thank\s*you|ok\s*bye|see\s*you|dhanyawad|shukriya)\b"],
        "responses": [
            "Happy farming! 🌾 Feel free to come back anytime you need help. Wishing you a great harvest! 🙏",
        ],
    },
}


def _rule_based_response(message: str, user_context: dict) -> str:
    """Return a rule-based response matching the message against the KB."""
    msg_lower = message.lower()

    for category, data in AGRICULTURE_KB.items():
        for pattern in data["patterns"]:
            if re.search(pattern, msg_lower, re.IGNORECASE):
                import random
                return random.choice(data["responses"])

    # Generic fallback
    name = user_context.get("name", "")
    greeting = f"Hi {name}! " if name else ""
    return (
        f"{greeting}I'm not sure I understood that, but I'm here to help with all things agriculture! 🌾\n\n"
        "You can ask me about:\n"
        "• 🌿 Crop diseases and treatment\n"
        "• 💰 Market prices and selling tips\n"
        "• 🌱 Soil health and fertilizers\n"
        "• 🌦️ Weather and irrigation\n"
        "• 🏛️ Government schemes for farmers\n\n"
        "What would you like to know?"
    )


# ─────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────

def get_chatbot_response(message: str, history: list, user_context: dict) -> str:
    """
    Return a chatbot response for the given message.
    Tries Gemini first; falls back to rule-based engine.

    Parameters
    ----------
    message      : latest user message string
    history      : list of {"role": "user"|"model", "content": "..."} dicts
    user_context : dict with keys: name, role, location
    """
    if not message or not message.strip():
        return "Please type a message so I can help you! 😊"

    # Sanitise
    message = message.strip()[:1000]

    # Try Gemini
    gemini_reply = _call_gemini(message, history, user_context)
    if gemini_reply:
        return gemini_reply

    # Fallback to rule-based
    return _rule_based_response(message, user_context)
