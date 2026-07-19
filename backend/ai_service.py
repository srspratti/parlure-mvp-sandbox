"""AI service for course generation, exercises, and conversation partner."""
import os
import json
import re
from typing import AsyncGenerator, Optional
from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone

EMERGENT_LLM_KEY = os.environ["EMERGENT_LLM_KEY"]
DEFAULT_MODEL_PROVIDER = "anthropic"
DEFAULT_MODEL_NAME = "claude-sonnet-4-5-20250929"


def _extract_json(text: str) -> Optional[dict]:
    """Extract first JSON object/array from a text blob."""
    # Try to find ```json ... ``` block first
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    # Fallback: try to find outermost { ... }
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    return None


def _make_chat(session_id: str, system_message: str) -> LlmChat:
    return LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session_id,
        system_message=system_message,
    ).with_model(DEFAULT_MODEL_PROVIDER, DEFAULT_MODEL_NAME)


async def _run_non_stream(chat: LlmChat, prompt: str) -> str:
    """Collect full stream into a single string."""
    parts: list[str] = []
    async for ev in chat.stream_message(UserMessage(text=prompt)):
        if isinstance(ev, TextDelta):
            parts.append(ev.content)
        elif isinstance(ev, StreamDone):
            break
    return "".join(parts)


# ============ COURSE GENERATION ============
async def generate_course(
    title: str,
    description: str,
    dialect: str,
    level: str,
    topics: list[str],
    lessons_count: int = 5,
) -> dict:
    """Generate a full French course from teacher-provided seed info."""
    dialect_note = {
        "quebec": "Quebec French (français québécois). Use Quebec expressions like 'char' for car, 'blonde' for girlfriend. Reflect Canadian cultural context.",
        "european": "Metropolitan French (français métropolitain / français de France). Use standard European French with Parisian cultural context.",
        "both": "Standard French with notes on Quebec vs European differences where relevant.",
    }.get(dialect, "Standard French")

    system = (
        "You are an expert French language curriculum designer for adult second-language learners. "
        "You create rigorous, culturally rich, communicative courses. "
        f"Target dialect: {dialect_note}. "
        f"Target CEFR level: {level}. "
        "You MUST respond with ONLY valid JSON matching the requested schema — no prose, no markdown fences."
    )
    prompt = f"""Design a French course.

TITLE: {title}
DESCRIPTION: {description or "(no description provided)"}
TOPICS TO COVER: {", ".join(topics) if topics else "instructor's choice"}
NUMBER OF LESSONS: {lessons_count}
CEFR LEVEL: {level}

Return ONLY this JSON schema (no prose, no ``` fences):
{{
  "description": "engaging 2-sentence course description",
  "tags": ["3-5 relevant tags"],
  "lessons": [
    {{
      "title": "lesson title in English",
      "summary": "1-sentence what learner will achieve",
      "content_md": "150-300 word markdown lesson with headings, examples in French with English translations, cultural notes",
      "vocabulary": [
        {{"fr": "French word", "en": "English translation", "example": "example sentence in French"}}
      ],
      "exercises": [
        {{"kind": "mcq", "prompt": "question", "options": ["a","b","c","d"], "answer": "correct option text", "explanation": "why"}},
        {{"kind": "fill_blank", "prompt": "sentence with ___ blank", "answer": "correct word", "explanation": "grammar rule"}},
        {{"kind": "translate", "prompt": "translate: English sentence", "answer": "French translation", "explanation": "notes"}}
      ],
      "duration_min": 15
    }}
  ]
}}

Include 5-8 vocabulary items and 4-6 exercises per lesson. Mix exercise kinds."""

    chat = _make_chat(f"course-gen-{title[:20]}", system)
    raw = await _run_non_stream(chat, prompt)
    data = _extract_json(raw)
    if not data:
        # Fallback minimal structure
        data = {
            "description": description or f"AI-generated course on {title}",
            "tags": topics[:5] if topics else ["french"],
            "lessons": [],
        }
    return data


# ============ EXERCISE GENERATION ============
async def generate_exercises(topic: str, level: str, count: int = 5) -> list[dict]:
    """Generate practice exercises on a specific topic."""
    system = (
        "You are a French language exercise author. Generate diverse practice exercises. "
        "Respond with ONLY valid JSON — an array of exercise objects."
    )
    prompt = f"""Generate {count} French practice exercises on the topic: "{topic}" at CEFR level {level}.

Return ONLY a JSON array:
[
  {{"kind": "mcq", "prompt": "...", "options": ["a","b","c","d"], "answer": "correct option", "explanation": "..."}},
  {{"kind": "fill_blank", "prompt": "... ___ ...", "answer": "word", "explanation": "..."}},
  {{"kind": "translate", "prompt": "translate: English", "answer": "French", "explanation": "..."}}
]

Mix kinds. Include explanations."""
    chat = _make_chat(f"ex-gen-{topic[:20]}", system)
    raw = await _run_non_stream(chat, prompt)
    # Find JSON array
    start = raw.find("[")
    end = raw.rfind("]")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start:end + 1])
        except json.JSONDecodeError:
            pass
    return []


# ============ FLASHCARDS FROM COURSE ============
async def generate_flashcards_for_topic(topic: str, level: str, count: int = 10) -> list[dict]:
    system = (
        "You are a French vocabulary flashcard author. Create spaced-repetition-ready cards. "
        "Respond with ONLY a valid JSON array of {front, back, example} objects."
    )
    prompt = f"""Generate {count} French vocabulary flashcards on: "{topic}" at CEFR level {level}.

Return ONLY:
[
  {{"front": "French word or phrase", "back": "English translation", "example": "example sentence in French"}}
]
"""
    chat = _make_chat(f"fc-{topic[:20]}", system)
    raw = await _run_non_stream(chat, prompt)
    start = raw.find("[")
    end = raw.rfind("]")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start:end + 1])
        except json.JSONDecodeError:
            pass
    return []


# ============ AI CONVERSATION PARTNER (streaming) ============
async def conversation_partner_stream(
    session_id: str,
    user_text: str,
    dialect: str,
    level: str,
) -> AsyncGenerator[str, None]:
    """Stream tokens from the AI conversation partner."""
    dialect_note = {
        "quebec": "You use Quebec French (québécois). Use expressions like 'C'est le fun', 'char', 'chum/blonde'.",
        "european": "You use metropolitan Parisian French.",
        "both": "You use standard French but explain Quebec vs European differences if asked.",
    }.get(dialect, "Standard French")

    system = f"""You are Amélie, a warm, patient French conversation partner for a language learner at CEFR level {level}.

- {dialect_note}
- Reply MOSTLY in French, appropriately simple for {level}.
- After each of your French replies, add: [EN] followed by a brief English translation on a new line.
- If the learner writes broken French, gently correct with "→" and continue the conversation naturally.
- Ask engaging follow-up questions to keep the conversation going.
- Never lecture; be conversational and encouraging.
- Keep replies to 2-4 sentences."""

    chat = _make_chat(session_id, system)
    async for ev in chat.stream_message(UserMessage(text=user_text)):
        if isinstance(ev, TextDelta):
            yield ev.content
        elif isinstance(ev, StreamDone):
            break
