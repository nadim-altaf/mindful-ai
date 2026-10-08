"""Seed synthetic demo accounts and consented records for a local demonstration."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.database import Base, SessionLocal, engine
from backend.app.models import Consent, LifestyleLog, RiskPrediction, SurveyResponse, User
from backend.app.security import hash_password
from ml.generate_synthetic_data import generate_dataset
from ml.predict import predict_student


def get_or_create_user(db, email: str, name: str, role: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, full_name=name, role=role, password_hash=hash_password(password))
        db.add(user)
        db.flush()
    return user


def seed() -> dict[str, str]:
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    password = os.getenv("DEMO_PASSWORD") or secrets.token_urlsafe(12)
    db = SessionLocal()
    try:
        admin = get_or_create_user(db, "demo.admin@mindful.local", "Demo Administrator", "admin", password)
        counselors = [
            get_or_create_user(db, "demo.counselor1@mindful.local", "Demo Counselor One", "counselor", password),
            get_or_create_user(db, "demo.counselor2@mindful.local", "Demo Counselor Two", "counselor", password),
        ]
        dataset = generate_dataset(30, seed=2026).head(20)
        for index, row in dataset.iterrows():
            student = get_or_create_user(
                db,
                f"demo.student{index + 1:02d}@mindful.local",
                f"Demo Student {index + 1:02d}",
                "student",
                password,
            )
            if db.scalar(select(Consent).where(Consent.user_id == student.id)) is None:
                db.add(Consent(user_id=student.id, is_active=True))
                db.add(SurveyResponse(user_id=student.id, phq9_total=int(row.phq9_total), gad7_total=int(row.gad7_total), phq9_item_9=1 if row.depression_risk == "High" else 0))
                db.add(LifestyleLog(user_id=student.id, sleep_hours=float(row.sleep_hours), social_activity_per_week=int(row.social_activity_per_week), attendance_percentage=float(row.attendance_percentage), gpa_trend=str(row.gpa_trend), stress_level=int(row.stress_level), year_of_study=int(row.year_of_study)))
                inputs = row.to_dict()
                result = predict_student(inputs, model_dir=Path(settings.model_dir))
                db.add(RiskPrediction(
                    user_id=student.id,
                    stress_risk=result["stress_risk"]["risk_level"],
                    anxiety_risk=result["anxiety_risk"]["risk_level"],
                    depression_risk=result["depression_risk"]["risk_level"],
                    confidence={key: value["confidence"] for key, value in result.items()},
                    top_factors={key: value["top_factors"] for key, value in result.items()},
                ))
        db.commit()
        return {"admin": admin.email, "counselors": str(len(counselors)), "students": "20", "password": password}
    finally:
        db.close()


if __name__ == "__main__":
    print(seed())
