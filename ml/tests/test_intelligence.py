from ml.intelligence import analyze_wellbeing


def test_intelligence_reports_supported_changes_and_caveats() -> None:
    result = analyze_wellbeing(
        current_survey={"phq9_total": 10, "gad7_total": 8},
        previous_survey={"phq9_total": 4, "gad7_total": 3},
        current_lifestyle={"stress_level": 5, "sleep_hours": 5, "attendance_percentage": 80},
        previous_lifestyle={"stress_level": 3, "sleep_hours": 7, "attendance_percentage": 85},
        current_usage={"total_minutes": 240, "social_minutes": 150},
        previous_usage={"total_minutes": 180, "social_minutes": 90},
        focus_minutes_current=60,
        focus_minutes_previous=30,
        distractions_current=4,
        distractions_previous=1,
    )
    assert result["available"] is True
    assert any(item["name"] == "Sleep hours" and item["signal"] == "needs_attention" for item in result["trends"])
    assert any("caus" in item["caveat"] for item in result["patterns"])
    assert result["limitations"]
