"""Replaceable AI Driving Coach provider interface with strict Pydantic output validation."""

import json
from typing import Literal, Protocol

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings

ALLOWED_LESSON_CODES = {
    "basic_controls",
    "clutch_and_gears",
    "hill_start_basic",
    "parallel_parking",
    "reverse_parking",
    "traffic_signals",
    "lane_discipline",
    "roundabouts",
    "overtaking_and_lane_changing",
}

ALLOWED_EXPECTED_ACTIONS = {
    "brake_pressed",
    "gear_1",
    "gear_2",
    "gear_reverse",
    "clutch_bite_reached",
    "accelerate_smooth",
    "steer_left",
    "steer_right",
    "handbrake_release",
    "stop_at_line",
    "indicator_on",
    "park_aligned",
    "roundabout_exit",
    "gear_neutral",
    "gear_3",
    "mirror_check",
    "blind_spot_check",
    "overtake_right",
    "return_left",
}


class ValidatedLessonStep(BaseModel):
    instruction: str = Field(min_length=3, max_length=255)
    expected_action: str

    def model_post_init(self, __context) -> None:
        if self.expected_action not in ALLOWED_EXPECTED_ACTIONS:
            raise ValueError(f"Unsupported simulator action: {self.expected_action}")


class CoachChatOutput(BaseModel):
    answer: str = Field(min_length=5, max_length=1500)
    recommended_lesson_code: str | None = None
    difficulty: Literal["beginner", "intermediate"] = "beginner"
    steps: list[ValidatedLessonStep] = []
    disclaimer: str = (
        "Virtual coaching supports learning only and does not certify real-world driving competence."
    )

    def model_post_init(self, __context) -> None:
        if self.recommended_lesson_code and self.recommended_lesson_code not in ALLOWED_LESSON_CODES:
            self.recommended_lesson_code = None


class CoachFeedbackOutput(BaseModel):
    summary: str = Field(min_length=5, max_length=1500)
    strengths: list[str] = []
    areas_to_improve: list[str] = []
    recommended_lesson_code: str | None = None

    def model_post_init(self, __context) -> None:
        if self.recommended_lesson_code and self.recommended_lesson_code not in ALLOWED_LESSON_CODES:
            self.recommended_lesson_code = None


class AIProvider(Protocol):
    """Replaceable AI provider interface."""

    name: str

    def answer_question(
        self, *, question: str, difficulty: Literal["beginner", "intermediate"], context_summary: str
    ) -> CoachChatOutput: ...

    def generate_session_feedback(
        self,
        *,
        lesson_code: str,
        lesson_title: str,
        score: int,
        successful_actions: list[str],
        mistakes: list[dict],
        suggestions: list[str],
    ) -> CoachFeedbackOutput: ...


class RuleBasedAIProvider:
    """Deterministic, offline-safe AI Driving Coach using validated educational templates."""

    name = "rule_based_coach"

    def answer_question(
        self, *, question: str, difficulty: Literal["beginner", "intermediate"], context_summary: str
    ) -> CoachChatOutput:
        q = question.lower()
        if "hill" in q or "slope" in q or "rollback" in q:
            return CoachChatOutput(
                answer=(
                    "First, keep the vehicle stationary using the brake. Select first gear, "
                    "gradually release the clutch until you reach the biting point, then coordinate "
                    "the accelerator and release the handbrake/footbrake smoothly to prevent rollback."
                ),
                recommended_lesson_code="hill_start_basic",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Hold the vehicle stationary with the brake", expected_action="brake_pressed"),
                    ValidatedLessonStep(instruction="Select first gear", expected_action="gear_1"),
                    ValidatedLessonStep(instruction="Find the clutch biting point", expected_action="clutch_bite_reached"),
                    ValidatedLessonStep(instruction="Release brake and accelerate smoothly", expected_action="accelerate_smooth"),
                ],
            )
        if "parallel" in q:
            return CoachChatOutput(
                answer=(
                    "Pull alongside the target space, select reverse gear, steer smoothly toward the kerb, "
                    "and counter-steer once your rear wheels clear the space boundary."
                ),
                recommended_lesson_code="parallel_parking",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Select reverse gear", expected_action="gear_reverse"),
                    ValidatedLessonStep(instruction="Steer smoothly into the bay", expected_action="steer_right"),
                    ValidatedLessonStep(instruction="Align within the bay markers", expected_action="park_aligned"),
                ],
            )
        if "reverse" in q or "park" in q:
            return CoachChatOutput(
                answer=(
                    "Check mirrors first, select reverse gear, keep speed low using gentle throttle/brake "
                    "control, and make small steering corrections to stay inside the bay lines."
                ),
                recommended_lesson_code="reverse_parking",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Select reverse gear", expected_action="gear_reverse"),
                    ValidatedLessonStep(instruction="Align within the parking bay", expected_action="park_aligned"),
                ],
            )
        if "clutch" in q or "gear" in q or "stall" in q:
            return CoachChatOutput(
                answer=(
                    "Press the clutch fully before shifting gears. Release the clutch gradually—releasing "
                    "too abruptly without enough accelerator causes the engine to stall."
                ),
                recommended_lesson_code="clutch_and_gears",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Select first gear", expected_action="gear_1"),
                    ValidatedLessonStep(instruction="Reach the biting point smoothly", expected_action="clutch_bite_reached"),
                    ValidatedLessonStep(instruction="Accelerate smoothly and shift to second gear", expected_action="gear_2"),
                ],
            )
        if "signal" in q or "red" in q or "traffic" in q:
            return CoachChatOutput(
                answer=(
                    "Always scan traffic lights early. Stop smoothly before the white stop line on yellow "
                    "or red, and proceed only when the signal turns green and the intersection is clear."
                ),
                recommended_lesson_code="traffic_signals",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Stop before the stop line on red", expected_action="stop_at_line"),
                    ValidatedLessonStep(instruction="Proceed smoothly on green", expected_action="accelerate_smooth"),
                ],
            )
        if "roundabout" in q:
            return CoachChatOutput(
                answer=(
                    "Slow down on approach, yield to traffic already in the roundabout, keep a steady "
                    "lane position, and signal before exiting."
                ),
                recommended_lesson_code="roundabouts",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Slow down on approach", expected_action="brake_pressed"),
                    ValidatedLessonStep(instruction="Signal and exit smoothly", expected_action="roundabout_exit"),
                ],
            )
        if "lane" in q or "indicator" in q:
            return CoachChatOutput(
                answer=(
                    "Stay centred in your lane, check mirrors before any manoeuvre, activate your indicator "
                    "early, and steer gradually into the target lane."
                ),
                recommended_lesson_code="lane_discipline",
                difficulty=difficulty,
                steps=[
                    ValidatedLessonStep(instruction="Activate indicator before changing lanes", expected_action="indicator_on"),
                    ValidatedLessonStep(instruction="Steer smoothly into the lane", expected_action="steer_left"),
                ],
            )
        return CoachChatOutput(
            answer=(
                "Start with smooth steering, gentle acceleration, and early braking. Practice each control "
                "individually in Basic Vehicle Controls before moving to traffic scenarios."
            ),
            recommended_lesson_code="basic_controls",
            difficulty=difficulty,
            steps=[
                ValidatedLessonStep(instruction="Select first gear", expected_action="gear_1"),
                ValidatedLessonStep(instruction="Accelerate smoothly", expected_action="accelerate_smooth"),
                ValidatedLessonStep(instruction="Brake smoothly to a stop", expected_action="brake_pressed"),
            ],
        )

    def generate_session_feedback(
        self,
        *,
        lesson_code: str,
        lesson_title: str,
        score: int,
        successful_actions: list[str],
        mistakes: list[dict],
        suggestions: list[str],
    ) -> CoachFeedbackOutput:
        strengths = (
            [f"Completed {len(successful_actions)} required control action(s) in {lesson_title}."]
            if successful_actions
            else ["Attempted the practice scenario."]
        )
        if not mistakes:
            summary = (
                f"Great work on {lesson_title} (score {score}/100) with zero recorded mistakes. "
                "Remember that simulator scores help build familiarity and do not replace on-road training."
            )
            return CoachFeedbackOutput(
                summary=summary,
                strengths=strengths,
                areas_to_improve=["Continue practicing smooth control transitions."],
                recommended_lesson_code=lesson_code if score < 85 else None,
            )

        mistake_summary = "; ".join(m["description"] for m in mistakes[:3])
        summary = (
            f"You scored {score}/100 in {lesson_title}. Recorded observations: {mistake_summary}. "
            f"{suggestions[0] if suggestions else 'Approach slowly and make smaller control inputs.'}"
        )
        return CoachFeedbackOutput(
            summary=summary,
            strengths=strengths,
            areas_to_improve=suggestions or [m["description"] for m in mistakes[:3]],
            recommended_lesson_code=lesson_code,
        )


class GeminiAIProvider:
    """Optional Google Gemini REST provider with strict Pydantic validation & offline fallback."""

    name = "gemini"

    def __init__(self, api_key: str, model_name: str) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self._fallback = RuleBasedAIProvider()

    def _call_gemini_json(self, prompt: str) -> dict | None:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent?key={self.api_key}"
        )
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(url, json=body)
                if resp.status_code != 200:
                    return None
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
        except Exception:
            return None

    def answer_question(
        self, *, question: str, difficulty: Literal["beginner", "intermediate"], context_summary: str
    ) -> CoachChatOutput:
        prompt = (
            "You are a patient driving school coach. Answer without PII. Return JSON matching "
            "{answer, recommended_lesson_code, difficulty, steps:[{instruction, expected_action}]}. "
            f"Allowed lesson codes: {sorted(ALLOWED_LESSON_CODES)}. "
            f"Allowed expected_action values: {sorted(ALLOWED_EXPECTED_ACTIONS)}. "
            f"Learner level: {difficulty}. Context: {context_summary}. Question: {question}"
        )
        raw = self._call_gemini_json(prompt)
        if raw:
            try:
                return CoachChatOutput.model_validate(raw)
            except Exception:
                pass
        return self._fallback.answer_question(
            question=question, difficulty=difficulty, context_summary=context_summary
        )

    def generate_session_feedback(
        self,
        *,
        lesson_code: str,
        lesson_title: str,
        score: int,
        successful_actions: list[str],
        mistakes: list[dict],
        suggestions: list[str],
    ) -> CoachFeedbackOutput:
        prompt = (
            "You are a driving coach. Ground feedback strictly in these recorded simulator results; "
            "do not invent events or scores. Return JSON {summary, strengths, areas_to_improve, recommended_lesson_code}. "
            f"Lesson: {lesson_title} ({lesson_code}), Score: {score}/100, "
            f"Successful actions: {successful_actions}, Mistakes: {mistakes}, Suggestions: {suggestions}."
        )
        raw = self._call_gemini_json(prompt)
        if raw:
            try:
                return CoachFeedbackOutput.model_validate(raw)
            except Exception:
                pass
        return self._fallback.generate_session_feedback(
            lesson_code=lesson_code,
            lesson_title=lesson_title,
            score=score,
            successful_actions=successful_actions,
            mistakes=mistakes,
            suggestions=suggestions,
        )


def get_ai_provider() -> AIProvider:
    """Return configured AI provider (defaults to lightweight offline RuleBasedAIProvider)."""
    settings = get_settings()
    if settings.AI_PROVIDER == "gemini" and settings.AI_API_KEY:
        return GeminiAIProvider(api_key=settings.AI_API_KEY, model_name=settings.AI_MODEL_NAME)
    return RuleBasedAIProvider()
