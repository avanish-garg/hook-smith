import re
import json
import logging
from typing import Dict, Any
from app.core.config import settings

logger = logging.getLogger("app.classifier")

# Flags indicating whether LLM providers are initialized
gemini_initialized = False
groq_initialized = False

# Try initializing the Gemini API client
if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip() not in ("", "your_gemini_api_key_here"):
    try:
        import google.generativeai as genai
        genai.configure(api_key=settings.GEMINI_API_KEY)
        gemini_initialized = True
        logger.info("Gemini LLM client successfully configured.")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini LLM client: {e}.")
else:
    logger.info("Gemini API Key is not set or placeholder is used.")

# Check Groq API configuration
if settings.GROQ_API_KEY and settings.GROQ_API_KEY.strip() not in ("", "your_groq_api_key_here"):
    groq_initialized = True
    logger.info("Groq API successfully configured.")
else:
    logger.info("Groq API Key is not set or placeholder is used.")


async def classify_intent(message: str) -> Dict[str, Any]:
    """
    Classifies the user intent using Groq (preferred) or Gemini LLM if initialized.
    Falls back to a structured rules-based classifier if LLMs are unavailable or error out.
    """
    msg_cleaned = message.strip()
    if not msg_cleaned:
        return {"intent": "other", "confidence": 1.0}

    # 1. Attempt Groq classification
    if groq_initialized:
        try:
            intent_data = await _classify_with_groq(msg_cleaned)
            if intent_data:
                return intent_data
        except Exception as e:
            logger.error(f"Groq classification failed: {e}. Falling back to Gemini or rules engine.")

    # 2. Attempt Gemini classification
    if gemini_initialized:
        try:
            intent_data = await _classify_with_gemini(msg_cleaned)
            if intent_data:
                return intent_data
        except Exception as e:
            logger.error(f"Gemini classification failed: {e}. Falling back to rules engine.")
            
    # 3. Heuristics fallback classification
    return _classify_with_rules(msg_cleaned)


async def _classify_with_groq(message: str) -> Dict[str, Any]:
    """Helper that queries Groq API and parses the structured response."""
    import httpx
    
    # Using llama-3.3-70b-versatile as it is highly capable and fast
    model = "llama-3.3-70b-versatile"
    
    prompt = f"""
    You are an automated lead classification system for an enterprise software agency.
    Analyze the user's message and categorize it into exactly one of the following intents:
    - sales_enquiry: Message expresses interest in buying services, products, hiring, pricing, custom builds, or scheduling a sales demo.
    - partnership: Message discusses collaboration, integration partnership, reseller programs, or joint business opportunities.
    - support: Message reports bugs, technical issues, requests help, or asks for customer service.
    - spam: Message is advertising, unsolicited offers, marketing campaigns, crypto scams, or gibberish.
    - other: General messages, simple greetings (e.g. "hi", "hello"), job applications, or text without a clear request.

    Evaluate the message, assign a confidence score between 0.0 and 1.0, and return ONLY a valid JSON object matching the schema below.

    JSON Schema:
    {{
      "intent": "sales_enquiry" | "partnership" | "support" | "spam" | "other",
      "confidence": float
    }}

    User Message: "{message}"
    """
    
    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.0,
        "response_format": {"type": "json_object"}
    }
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            json=payload,
            headers=headers
        )
        response.raise_for_status()
        result = response.json()
        
    response_text = result["choices"][0]["message"]["content"].strip()
    data = json.loads(response_text)
    
    # Ensure correct structure
    if "intent" in data and "confidence" in data:
        valid_intents = {"sales_enquiry", "partnership", "support", "spam", "other"}
        if data["intent"] not in valid_intents:
            data["intent"] = "other"
        return {
            "intent": data["intent"],
            "confidence": float(data["confidence"])
        }
        
    raise ValueError("Invalid format received from Groq API")


async def _classify_with_gemini(message: str) -> Dict[str, Any]:
    """Helper that queries Gemini and parses the structured response."""
    import google.generativeai as genai
    
    # Using gemini-2.5-flash as it is fast, cheap and highly capable
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    prompt = f"""
    You are an automated lead classification system for an enterprise software agency.
    Analyze the user's message and categorize it into exactly one of the following intents:
    - sales_enquiry: Message expresses interest in buying services, products, hiring, pricing, custom builds, or scheduling a sales demo.
    - partnership: Message discusses collaboration, integration partnership, reseller programs, or joint business opportunities.
    - support: Message reports bugs, technical issues, requests help, or asks for customer service.
    - spam: Message is advertising, unsolicited offers, marketing campaigns, crypto scams, or gibberish.
    - other: General messages, simple greetings (e.g. "hi", "hello"), job applications, or text without a clear request.

    Evaluate the message, assign a confidence score between 0.0 and 1.0, and return ONLY a valid JSON object matching the schema below. Do not wrap the output in markdown block tags, backticks or explanations. Output pure JSON only.

    JSON Schema:
    {{
      "intent": "sales_enquiry" | "partnership" | "support" | "spam" | "other",
      "confidence": float
    }}

    User Message: "{message}"
    """
    
    # We call standard synchronous client in executor to prevent blocking FastAPI async thread
    import asyncio
    loop = asyncio.get_running_loop()
    
    def generate():
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        return response.text

    response_text = await loop.run_in_executor(None, generate)
    
    # Clean output block if returned
    response_text = response_text.strip()
    if response_text.startswith("```"):
        # Strip code blocks
        lines = response_text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines[-1].strip() == "```":
            lines = lines[:-1]
        response_text = "\n".join(lines).strip()
        
    data = json.loads(response_text)
    
    # Ensure correct structure
    if "intent" in data and "confidence" in data:
        # validate intent type
        valid_intents = {"sales_enquiry", "partnership", "support", "spam", "other"}
        if data["intent"] not in valid_intents:
            data["intent"] = "other"
        return {
            "intent": data["intent"],
            "confidence": float(data["confidence"])
        }
    
    raise ValueError("Invalid format received from Gemini API")


def _classify_with_rules(message: str) -> Dict[str, Any]:
    """
    Heuristics rules classifier.
    Examines keywords and regex match ratios for low latency and local fallback.
    """
    msg = message.lower()
    
    # 1. Spam detection
    spam_patterns = [
        r"\b(crypto|bitcoin|forex|wealth|passive income|lottery|winner|casino|slots|viagra|weight loss|make money online|marketing agency SEO|seo services)\b",
        r"\b(guest post|link building|unsolicited advertising|lead list)\b"
    ]
    for pattern in spam_patterns:
        if re.search(pattern, msg):
            return {"intent": "spam", "confidence": 0.85}

    # 2. Support detection
    support_keywords = [
        "bug", "issue", "error", "failed", "broken", "login", "password reset",
        "cant sign in", "doesn't work", "crash", "help with my account", "support request",
        "ticket", "problem", "glitch", "down"
    ]
    support_matches = sum(1 for kw in support_keywords if kw in msg)
    if support_matches > 0:
        confidence = min(0.60 + (support_matches * 0.15), 0.95)
        return {"intent": "support", "confidence": confidence}

    # 3. Sales Enquiry detection
    sales_keywords = [
        "pricing", "quote", "cost", "demo", "sales", "hire", "interested in your services",
        "consultation", "rfp", "proposal", "custom build", "agency build", "need developers",
        "build an app", "development rates", "integrate", "features and pricing"
    ]
    sales_matches = sum(1 for kw in sales_keywords if kw in msg)
    if sales_matches > 0:
        confidence = min(0.65 + (sales_matches * 0.10), 0.98)
        return {"intent": "sales_enquiry", "confidence": confidence}

    # 4. Partnership detection
    partnership_keywords = [
        "partnership", "collaborate", "integration partner", "joint venture",
        "reseller", "affiliate program", "white label", "co-market", "strategic alliance"
    ]
    partnership_matches = sum(1 for kw in partnership_keywords if kw in msg)
    if partnership_matches > 0:
        confidence = min(0.60 + (partnership_matches * 0.15), 0.95)
        return {"intent": "partnership", "confidence": confidence}

    # 5. Default/Other
    # Standard greetings or short texts
    if len(msg.split()) < 4:
        return {"intent": "other", "confidence": 0.90}
        
    return {"intent": "other", "confidence": 0.50}
