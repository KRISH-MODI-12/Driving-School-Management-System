"""AI MCQ generation provider using existing AI_PROVIDER config with strict schema validation & fallback."""

import json
import logging
import time
from collections import defaultdict

import httpx
from fastapi import HTTPException, status
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.redis_client import get_redis_client, is_redis_strict
from app.schemas.learning import DifficultyLevel, GeneratedMCQBatch, GeneratedMCQItem

logger = logging.getLogger("drivex.ai.mcq")

# In-memory per-user hourly rate limit timestamps (development fallback only)
_AI_GEN_TIMESTAMPS: dict[int, list[float]] = defaultdict(list)

_AI_FIXED_WINDOW_LUA = """
local key = KEYS[1]
local ttl = tonumber(ARGV[1])
local count = redis.call('INCR', key)
if count == 1 then
  redis.call('EXPIRE', key, ttl)
end
return count
"""


def check_and_record_ai_rate_limit(user_id: int, max_per_hour: int) -> bool:
    """Return True if within hourly quota, False if rate-limited."""
    client = get_redis_client()
    if client is not None:
        settings = get_settings()
        rkey = f"{settings.REDIS_KEY_PREFIX}rl:ai_mcq:{user_id}"
        try:
            count = int(client.eval(_AI_FIXED_WINDOW_LUA, 1, rkey, 3600))
            return count <= max_per_hour
        except RedisError as exc:
            logger.error("Redis AI rate-limit check failed (%s).", type(exc).__name__)
            if is_redis_strict():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="AI rate-limit service is temporarily unavailable.",
                ) from exc

    now = time.time()
    cutoff = now - 3600.0
    recent = [ts for ts in _AI_GEN_TIMESTAMPS[user_id] if ts >= cutoff]
    if len(recent) >= max_per_hour:
        _AI_GEN_TIMESTAMPS[user_id] = recent
        return False
    recent.append(now)
    _AI_GEN_TIMESTAMPS[user_id] = recent
    return True


def _rule_based_fallback_mcqs(
    *,
    topic_title: str,
    key_rules: list[str],
    source_reference: str,
    difficulty: DifficultyLevel,
    question_count: int,
    include_explanation: bool,
) -> tuple[list[GeneratedMCQItem], str]:
    """Generate deterministic, factually grounded MCQs from curated topic rules."""
    items: list[GeneratedMCQItem] = []
    rules = key_rules or [f"Follow verified Indian road rules for {topic_title}."]
    distractors_pool = [
        "Ignore road markings and accelerate steadily",
        "Proceed without checking mirrors or blind spots",
        "Use hazard lights continuously in normal traffic",
        "Sound the horn and overtake from the left shoulder",
        "Rely on other drivers to stop regardless of priority",
    ]
    for idx in range(question_count):
        rule = rules[idx % len(rules)]
        d1 = distractors_pool[idx % len(distractors_pool)]
        d2 = distractors_pool[(idx + 1) % len(distractors_pool)]
        d3 = distractors_pool[(idx + 2) % len(distractors_pool)]
        # Rotate correct option position deterministically
        correct_idx = idx % 4
        options = [d1, d2, d3]
        options.insert(correct_idx, rule)
        explanation = (
            f"Verified rule for {topic_title}: {rule}"
            if include_explanation
            else f"Based on {source_reference}."
        )
        items.append(
            GeneratedMCQItem(
                question_text=(
                    f"[{difficulty.title()}] Regarding {topic_title}, which practice is correct "
                    f"under Indian driving standards (item {idx + 1})?"
                ),
                options=options,
                correct_option_index=correct_idx,
                explanation=explanation,
                source_reference=source_reference,
            )
        )
    return items, "rule_based_fallback"


def generate_mcqs_for_topic(
    *,
    topic_title: str,
    curated_summary: str,
    key_rules: list[str],
    source_reference: str,
    difficulty: DifficultyLevel,
    question_count: int,
    language: str,
    include_explanation: bool,
    ai_enabled: bool,
) -> tuple[list[GeneratedMCQItem], str, str | None]:
    """
    Generate MCQs using the configured AI provider (Gemini) when enabled and configured,
    with timeout/retry, strict Pydantic validation, and deterministic rule-based fallback.
    Returns (items, generation_source, warning_or_error).
    """
    settings = get_settings()
    if not ai_enabled or settings.AI_PROVIDER != "gemini" or not settings.AI_API_KEY:
        items, src = _rule_based_fallback_mcqs(
            topic_title=topic_title,
            key_rules=key_rules,
            source_reference=source_reference,
            difficulty=difficulty,
            question_count=question_count,
            include_explanation=include_explanation,
        )
        reason = (
            "AI generation disabled in settings; used curated rule-based fallback."
            if not ai_enabled
            else "Gemini API key or provider not configured; used curated rule-based fallback."
        )
        return items, src, reason

    prompt = (
        "You are an Indian driving school curriculum author. Generate educational multiple-choice questions "
        "STRICTLY grounded in the provided verified Indian road-rule summary and rules. Do NOT invent legal "
        "requirements or penalties not supported by the source.\n"
        f"Topic: {topic_title}\n"
        f"Difficulty: {difficulty}\n"
        f"Language: {language}\n"
        f"Count: {question_count}\n"
        f"Source Reference: {source_reference}\n"
        f"Curated Summary: {curated_summary}\n"
        f"Key Rules: {json.dumps(key_rules)}\n"
        "Return strict JSON matching: "
        '{"questions": [{"question_text": str, "options": [str, str, str, str], '
        '"correct_option_index": 0|1|2|3, "explanation": str, "source_reference": str}]}.'
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.AI_MODEL_NAME}:generateContent?key={settings.AI_API_KEY}"
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }

    last_err: str | None = None
    for attempt in range(2):  # initial attempt + 1 retry
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(url, json=body)
            if resp.status_code != 200:
                last_err = f"Gemini HTTP {resp.status_code}"
                logger.warning("Gemini MCQ generation failed (attempt %d): %s", attempt + 1, last_err)
                continue
            payload = resp.json()
            raw_text = payload["candidates"][0]["content"]["parts"][0]["text"]
            parsed = GeneratedMCQBatch.model_validate(json.loads(raw_text))
            logger.info(
                "Generated %d MCQs via Gemini (%s) for topic '%s'",
                len(parsed.questions),
                settings.AI_MODEL_NAME,
                topic_title,
            )
            return parsed.questions[:question_count], "ai_gemini", None
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            logger.warning("Gemini MCQ validation/network error (attempt %d): %s", attempt + 1, last_err)

    # Strict fallback when AI fails or returns malformed JSON
    items, src = _rule_based_fallback_mcqs(
        topic_title=topic_title,
        key_rules=key_rules,
        source_reference=source_reference,
        difficulty=difficulty,
        question_count=question_count,
        include_explanation=include_explanation,
    )
    return items, src, f"AI provider unavailable or returned invalid output ({last_err}); used rule-based fallback."
