# AI-Based Mental Health Risk / Wellbeing Analysis Among Students

Mindful Campus is a B.Tech project decision-support platform for confidential student wellbeing screening. It combines PHQ-9, GAD-7, academic/lifestyle context, explainable ML, counselor review, and privacy controls. It is not a clinical assessment service; every risk indicator requires human interpretation.

## Overview

Students can register, give informed consent, complete PHQ-9, GAD-7, and lifestyle forms, view their own summary, and access support guidance. Counselors can review consented records, risk filters, charts, SHAP factors, and case notes. Administrators can manage accounts, review audit events, and see aggregate statistics. No outreach is triggered automatically.

## Architecture

```mermaid
flowchart LR
    A[Student surveys and lifestyle data] --> B[FastAPI validation and consent gate]
    B --> C[(PostgreSQL)]
    B --> D[ML prediction service]
    D --> E[Scikit-learn / XGBoost models]
    D --> F[SHAP explanations]
    E --> G[Risk indicators and confidence]
    F --> G
    G --> H[React + Recharts dashboards]
    H --> I[Human counselor review]
    H --> J[Admin audit and aggregate statistics]
```

## Technology stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Authentication | JWT, Passlib/bcrypt |
| ML | Pandas, NumPy, scikit-learn, XGBoost |
| Imbalance handling | imbalanced-learn SMOTE |
| Explainability | SHAP |
| Frontend | React, Vite, Tailwind CSS, React Router |
| Visualisation | Recharts |
| HTTP client | Axios |
| Deployment | Docker and Docker Compose |
| Testing | pytest |

## Repository structure

```text
ml/                    Synthetic data, training, prediction, SHAP, ML tests
backend/app/           API, models, schemas, authentication, configuration
backend/alembic/       Database migration
backend/scripts/       Synthetic demonstration data seeding
backend/tests/         API/auth/consent tests
frontend/src/          React pages, routes, API client, Tailwind styles
ml/artifacts/          Saved models, metrics, confusion matrices
```

## Setup

### Local ML preparation

From the repository root:

```powershell
Copy-Item .env.example .env
# Replace every replace-with-* value in .env with local values.
python -m pip install -r backend\requirements.txt
python -m ml.generate_synthetic_data --output ml\data\students.csv --rows 3000 --seed 42
python -m ml.train --data ml\data\students.csv --artifacts ml\artifacts
```

### Docker clean-clone procedure

1. Copy and edit environment variables:

```powershell
Copy-Item .env.example .env
```

2. Install local dependencies and create the model artifacts before building the image:

```powershell
python -m pip install -r backend\requirements.txt
python -m ml.generate_synthetic_data --output ml\data\students.csv --rows 3000 --seed 42
python -m ml.train --data ml\data\students.csv --artifacts ml\artifacts
```

3. Build the services:

```powershell
docker compose build
```

4. Apply the Alembic migration:

```powershell
docker compose run --rm -w /app/backend mindful-campus-api alembic upgrade head
```

5. Seed only synthetic demo accounts and records. The command prints the generated demo password; set `DEMO_PASSWORD` first if a repeatable local password is required:

```powershell
$env:DEMO_PASSWORD="DemoOnly-ChangeMe-2026!"
docker compose run --rm mindful-campus-api python -m backend.scripts.seed_demo
```

6. Start the application:

```powershell
docker compose up
```

Open the API at `http://127.0.0.1:8080/docs`. For frontend development, run `cd frontend`, `npm install`, and `npm run dev`; the Vite proxy targets the API on port 8080.

## API

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | Public | Create a student account |
| POST | `/api/auth/login` | Public | Obtain a JWT |
| POST/DELETE | `/api/consent` | Authenticated student | Give or withdraw consent |
| POST | `/api/surveys` | Student + consent | Store PHQ-9/GAD-7 totals |
| POST | `/api/lifestyle` | Student + consent | Store lifestyle context |
| POST | `/api/predictions/run` | Student + consent | Run ML models and store indicators |
| GET | `/api/me/summary` | Student + consent | View own latest summary |
| GET | `/api/me/history` | Student + consent | View own history |
| GET | `/api/me/resources` | Student | View support resources |
| DELETE | `/api/me/data` | Authenticated student | Delete personal stored data |
| GET | `/api/counselor/students` | Counselor/admin | Filter consented student indicators |
| GET | `/api/counselor/students/{id}` | Counselor/admin | View an individual; creates an audit event |
| POST | `/api/counselor/students/{id}/notes` | Counselor/admin | Add a case note |
| POST | `/api/counselor/predictions/{id}/review` | Counselor/admin | Mark a record reviewed |
| GET/PATCH | `/api/admin/users...` | Admin | Manage accounts and roles |
| GET | `/api/admin/audit` | Admin | View audit events |
| GET | `/api/admin/stats` | Admin | View aggregate, pseudonymous statistics |

## ML methodology

The generator creates approximately 5,000 clearly synthetic records. Features include PHQ-9 total, GAD-7 total, sleep, social activity, attendance, GPA trend, stress level, and year of study. Labels are noisy rule-derived development targets and are not clinical ground truth.

The training pipeline:

1. Uses stratified train/test splitting.
2. Imputes missing values, scales numerical features, and one-hot encodes categorical fields.
3. Applies SMOTE inside the training pipeline only.
4. Compares Logistic Regression, Random Forest, and XGBoost using stratified cross-validation.
5. Selects the candidate by macro recall, macro F1, and ROC-AUC ordering.
6. Saves Joblib models, JSON metrics, and confusion-matrix images.
7. Returns Low, Moderate, or High indicators with confidence and five SHAP factors.

## Evaluation results

These values are read from `ml/artifacts/metrics.json`, generated from the synthetic 5,000-row dataset. They are not claims about real students.

| Target | Selected model | Accuracy | Macro precision | Macro recall | Macro F1 | ROC-AUC |
|---|---|---:|---:|---:|---:|---:|
| Stress | Logistic Regression | 0.8750 | 0.8737 | 0.8781 | 0.8756 | 0.9672 |
| Anxiety | Logistic Regression | 0.8240 | 0.8180 | 0.8465 | 0.8282 | 0.9525 |
| Depression | Logistic Regression | 0.8600 | 0.8540 | 0.8753 | 0.8611 | 0.9700 |

External validation, calibration, fairness analysis, and clinical validation remain to be verified.

## Ethics and limitations

- Consent is required before survey, lifestyle, or prediction storage.
- Consent withdrawal and personal data deletion are supported.
- Counselor and admin individual views are audit logged.
- Analytics return pseudonymous identifiers.
- Passwords are bcrypt-hashed and routes use JWT plus role checks.
- PHQ-9 item 9 or a severe total shows a supportive helpline message immediately.
- No automatic outreach occurs.
- Synthetic labels, limited sample realism, possible bias, false positives, false negatives, and absence of external validation limit interpretation.
- Production deployment requires ethics review, institutional approval, secure secret management, retention policy, accessibility review, and verified local support contacts.

## Future scope

Future work includes institution-approved longitudinal data collection, calibration and fairness audits, richer time-series signals, model monitoring, multilingual accessibility, secure institutional deployment, and evaluated human-support workflows.

## Demo accounts

Run `python -m backend.scripts.seed_demo` only for local demonstrations. It creates one admin, two counselors, and twenty synthetic students. The password is generated unless `DEMO_PASSWORD` is supplied. Do not use demo accounts in production.

## Testing

```powershell
python -m pytest backend\tests ml\tests -q
cd frontend
npm install
npm run build
```
