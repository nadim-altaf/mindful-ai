# Twelve-slide presentation outline

## Slide 1 — Title
- AI-Based Mental Health Risk / Wellbeing Analysis Among Students
- Central University of Kashmir, Department of Information Technology
- Student wellbeing decision-support platform

## Slide 2 — Problem
- Student stress, anxiety, and low wellbeing can remain unnoticed
- Support often begins after a concern becomes visible
- Privacy and human review are essential

## Slide 3 — Objectives
- Collect survey and lifestyle signals with informed consent
- Classify Low/Moderate/High risk indicators
- Give counselors explainable, human-reviewed insights

## Slide 4 — Architecture
- React/Tailwind frontend with role-based pages
- FastAPI, JWT, SQLAlchemy, PostgreSQL backend
- ML pipeline with SMOTE, model artifacts, and SHAP

## Slide 5 — Dataset
- Approximately 3,000 synthetic student records
- PHQ-9, GAD-7, lifestyle, academic-context features
- Labels are noisy development targets, not clinical ground truth

## Slide 6 — Models
- Logistic Regression baseline
- Random Forest and XGBoost comparison
- Imputation, scaling, one-hot encoding, and training-only SMOTE

## Slide 7 — Results
- Stress accuracy: 0.8767; macro F1: 0.8762
- Anxiety accuracy: 0.8450; macro F1: 0.8479
- Depression accuracy: 0.8450; macro F1: 0.8445

## Slide 8 — Student experience
- Consent page and multi-step survey
- Instant supportive safety message
- Personal risk-indicator summary and resources

## Slide 9 — Counselor and admin views
- Risk table, filters, trend and distribution charts
- SHAP factors, case notes, and reviewed status
- User management, audit log, and aggregate statistics

## Slide 10 — Privacy and ethics
- Consent gate, withdrawal, and data deletion
- Pseudonymous analytics and audit logging
- No automatic outreach; qualified human review required

## Slide 11 — Testing and limitations
- pytest for ML, auth, role restrictions, and consent
- Vite production build and API validation
- Synthetic data, bias, false positives/negatives, and external validation gaps

## Slide 12 — Future scope
- Institution-approved longitudinal data
- Calibration, fairness, monitoring, and accessibility
- Secure deployment with evaluated support workflows
