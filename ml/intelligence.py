"""Transparent, non-clinical wellbeing pattern analysis.

This module describes observed changes in voluntarily supplied records. It
does not estimate diagnoses, causation, or future mental-health outcomes.
"""

from __future__ import annotations

from typing import Any


def _trend(name: str, current: float, previous: float, higher_is_concerning: bool) -> dict[str, Any]:
    delta = round(current - previous, 2)
    direction = "increased" if delta > 0 else "decreased" if delta < 0 else "unchanged"
    concerning = (delta > 0 if higher_is_concerning else delta < 0)
    return {
        "name": name,
        "current": current,
        "previous": previous,
        "delta": delta,
        "direction": direction,
        "signal": "needs_attention" if concerning else "improving" if delta else "stable",
        "basis": "two most recent comparable records",
    }


def analyze_wellbeing(
    *,
    current_survey: dict[str, Any] | None,
    previous_survey: dict[str, Any] | None,
    current_lifestyle: dict[str, Any] | None,
    previous_lifestyle: dict[str, Any] | None,
    current_usage: dict[str, Any] | None,
    previous_usage: dict[str, Any] | None,
    focus_minutes_current: int,
    focus_minutes_previous: int,
    distractions_current: int,
    distractions_previous: int,
) -> dict[str, Any]:
    """Return evidence-backed trends, patterns, and reversible suggestions."""
    trends: list[dict[str, Any]] = []
    if current_survey and previous_survey:
        trends.extend(
            [
                _trend("PHQ-9 symptom score", current_survey["phq9_total"], previous_survey["phq9_total"], True),
                _trend("GAD-7 anxiety score", current_survey["gad7_total"], previous_survey["gad7_total"], True),
            ]
        )
    if current_lifestyle and previous_lifestyle:
        trends.extend(
            [
                _trend("Self-reported stress", current_lifestyle["stress_level"], previous_lifestyle["stress_level"], True),
                _trend("Sleep hours", current_lifestyle["sleep_hours"], previous_lifestyle["sleep_hours"], False),
                _trend("Attendance percentage", current_lifestyle["attendance_percentage"], previous_lifestyle["attendance_percentage"], False),
            ]
        )
    if current_usage and previous_usage:
        trends.extend(
            [
                _trend("Total screen time (minutes)", current_usage["total_minutes"], previous_usage["total_minutes"], True),
                _trend("Social-app time (minutes)", current_usage["social_minutes"], previous_usage["social_minutes"], True),
            ]
        )

    patterns: list[dict[str, Any]] = []
    suggestions: list[dict[str, Any]] = []
    stress_rising = any(item["name"] in {"PHQ-9 symptom score", "GAD-7 anxiety score", "Self-reported stress"} and item["signal"] == "needs_attention" for item in trends)
    sleep_worsening = any(item["name"] == "Sleep hours" and item["signal"] == "needs_attention" for item in trends)
    screen_rising = any(item["name"] in {"Total screen time (minutes)", "Social-app time (minutes)"} and item["signal"] == "needs_attention" for item in trends)
    if stress_rising and sleep_worsening:
        patterns.append({"title": "Stress and sleep changed together", "detail": "Recent records show higher stress-related scores alongside fewer reported sleep hours.", "evidence": ["assessment trends", "lifestyle trends"], "caveat": "This is an observed combination, not proof that one caused the other."})
        suggestions.append({"type": "routine", "title": "Protect a consistent wind-down", "message": "Try a repeatable bedtime and a short phone-free wind-down, then review how it feels at your next check-in."})
    if screen_rising:
        patterns.append({"title": "Digital use increased", "detail": "Recorded total or social-app minutes are higher than the previous comparable record.", "evidence": ["consented device usage summaries"], "caveat": "Only uploaded aggregate usage is included."})
        suggestions.append({"type": "digital_wellbeing", "title": "Try a reversible phone-free block", "message": "Consider a user-approved limit or Focus Mode block during one study or sleep window."})
    if distractions_current > distractions_previous:
        patterns.append({"title": "Study interruptions increased", "detail": f"You logged {distractions_current} interruptions in the current period versus {distractions_previous} previously.", "evidence": ["your distraction log"], "caveat": "Logged events may not represent every interruption."})
        suggestions.append({"type": "focus", "title": "Adjust focus sessions", "message": "Try a shorter session or a planned break around the time interruptions are most common."})
    if focus_minutes_current > focus_minutes_previous:
        suggestions.append({"type": "focus", "title": "Keep the improvement", "message": f"Your completed focus time increased from {focus_minutes_previous} to {focus_minutes_current} minutes in the compared periods."})
    if stress_rising:
        suggestions.append({"type": "support", "title": "Consider human support", "message": "If these changes feel difficult or persist, consider contacting a campus counselor or someone you trust. This tool cannot assess or diagnose a mental-health condition."})

    return {
        "available": bool(
            trends
            or current_survey
            or current_lifestyle
            or current_usage
            or focus_minutes_current
            or distractions_current
        ),
        "trends": trends,
        "patterns": patterns,
        "suggestions": suggestions,
        "limitations": [
            "This is descriptive decision support, not a diagnosis or prediction of future illness.",
            "Associations and changes do not establish causation.",
            "Missing or self-reported data can make patterns incomplete.",
        ],
    }
