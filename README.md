# MINDFUL AI — Student Wellbeing and Digital Wellness

MINDFUL AI is a student wellbeing decision-support project with confidential self-reported check-ins and privacy controls. Questionnaire totals are screening scores, not diagnoses or ML predictions. Individualized outputs from the bundled models are disabled because their historical training-data provenance cannot be verified. Models trained on synthetic, rule-derived labels are research/demo-only and cannot generate real-student risk claims.

## Overview

Students can register, give informed consent, complete PHQ-9, GAD-7, and optional lifestyle forms, review their self-reported scores, use a private browser-based Focus mode, and access support guidance. Individual model indicators and counselor risk summaries remain hidden until artifact provenance and independent governance approval can be verified. Administrators can manage accounts, review audit events, and see aggregate statistics. No outreach is triggered automatically.

## Architecture

```mermaid
flowchart LR
    A[Student surveys and lifestyle data] --> B[FastAPI validation and consent gate]
    B --> C[(PostgreSQL)]
    B --> D[Model provenance and approval gate]
    D -->|unverified or synthetic| E[Prediction unavailable]
    D -->|approved only| F[Model inference and explanation]
    F --> G[React + Recharts dashboards]
    G --> H[Human review]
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
android/               Kotlin/Jetpack Compose Guardian companion
ml/artifacts/          Saved models, metrics, confusion matrices
```

## Android Smart App Guardian

The optional Android companion in [android/](D:/Project_mental_health/android/)
uses Android `UsageStatsManager` for real foreground-app duration and an
explicitly enabled `AccessibilityService` for reversible limit overlays. A
student must grant both permissions, select the apps, choose a mode, and enable
Strict mode. The app does not force-stop applications or read messages,
passwords, keystrokes, browsing contents, or communications. Only an aggregate
summary can be synced to the consent-protected API; see
[android/README.md](D:/Project_mental_health/android/README.md).

### Digital wellbeing guardian

Students can open **Focus mode** from the web navigation. It provides
25/45/60-minute or custom focus timers, pause/resume/finish actions, saved
focus history, configurable goals, private journal entries, and a weekly
report. The **Study planner** adds consented task management, deadlines,
priority sorting, deterministic daily plans, unscheduled-task explanations,
and a private distraction log. It is intentionally a reminder and timer only:
it does not monitor or block other applications.

The planner is available at `/student/planner`. Add tasks, save the available
study window, choose a date, and select **Generate**. The scheduler prioritizes
high priority tasks, then earlier deadlines, and inserts the configured break
between tasks. It never labels this deterministic output as AI-generated.
Completed focus time is separate from planned time, and missing data is shown
instead of inferred.

The web app cannot read Android Usage Access data directly and never fabricates
screen-time values. The Android companion supports optional native usage
tracking and Guardian permissions. PHQ-9/GAD-7 questionnaires, mood journaling,
and lifestyle check-ins are available on the web. Android identifies these
as web-only in its feature descriptions. See
[docs/DIGITAL_WELLBEING.md](docs/DIGITAL_WELLBEING.md) and
[android/README.md](android/README.md) for verification requirements.

The web privacy choices page links to data deletion in the Focus mode privacy
dashboard. Android offers deletion in Profile under Privacy & Consent. Both
require confirmation; deletion retains the login account and may retain
security audit records. Assessment-only consent allows a questionnaire to be
saved without lifestyle submission or a new prediction.

The authenticated `/api/me/intelligence` endpoint combines available
consented assessment, lifestyle, aggregate usage, focus, and distraction
records into explainable observed trends and reversible suggestions. It
reports limitations and does not diagnose, predict future illness, or trigger
restrictions.

## Setup

### Windows local backend quick start

From the project folder in PowerShell:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\run_backend.bat
```

For a local development run, keep `ENVIRONMENT=development` and the example
SQLite `DATABASE_URL`. The startup script checks the exact `.venv`
interpreter, imports, configuration, and trained artifacts, applies
`backend\alembic` migrations without deleting data, and starts Uvicorn on port
8080. It does not install packages, reset the database, or start the frontend.

If the virtual environment does not exist, install Python 3.14.3 and create
`.venv` before running the commands above. Do not use a global Python
installation for this project.

### Password reset email

Password reset requests use the SMTP settings in the root `.env` file:
`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_SENDER`,
and `SMTP_STARTTLS`. Keep the SMTP password only in the untracked local `.env`
or deployment secret store. When `PASSWORD_RESET_URL` is empty, the email
contains the one-time reset token for entry in the Android password reset
dialog; set that variable only when a deployed reset page accepts the same
`token` query parameter. Requests return a generic response whether or not an
account exists.

### Local ML preparation

From the repository root:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Replace every replace-with-* value in .env with local values.
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m ml.generate_synthetic_data --output ml\data\students.csv --rows 3000 --seed 42
.\.venv\Scripts\python.exe -m ml.train --data ml\data\students.csv --artifacts ml\artifacts
```

The repository already contains trained synthetic-data artifacts. Retrain only
when replacing the artifacts or rebuilding them from the synthetic generator.

### Manual database initialization

The normal startup script runs the migration automatically. To run it
separately:

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location
```

If an older local SQLite database was created before Alembic was introduced,
the migration environment compares its tables, columns, indexes, and
constraints with the current application schema. It records the current
Alembic head only after that exact comparison succeeds; it never drops tables
or deletes rows. A partial or different schema stops with an explicit error
instead of attempting a destructive repair. The application no longer creates
tables during import, so Alembic is the single schema initialization path.

### Docker clean-clone procedure

1. Copy and edit environment variables:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

For local development, keep `ENVIRONMENT=development`; the application may
generate temporary signing values when `SECRET_KEY` and `PSEUDONYM_SALT` are
not supplied. Never use those defaults for a deployed service.

For production, see the [deployment and operations runbook](docs/DEPLOYMENT_RUNBOOK.md) for the migration, readiness and recovery sequence.

Set `ENVIRONMENT=production` and replace every
`replace-with-*` value. Production startup rejects missing, placeholder,
short, weak, or reused signing values and requires a PostgreSQL
`DATABASE_URL`. Generate separate values without printing them, for example:

```powershell
$env:SECRET_KEY = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
$env:PSEUDONYM_SALT = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
```

Use an approved secret manager or deployment secret store rather than
committing these values to `.env`, source control, logs, or documentation.

Individualized model outputs are disabled unless the provenance manifest has
an Ed25519 governance attestation verified with a trusted public key configured
outside `MODEL_DIR`. Set `MODEL_GOVERNANCE_PUBLIC_KEY_PATH` to the deployment
managed PEM public-key file. The key must not be stored beside model artifacts;
missing keys, unsigned manifests, invalid signatures, changed data/artifact
digests, or mismatched model versions keep predictions disabled. Keep the
corresponding private signing key offline with the governance authority and
never place it in the application, model bundle, or repository. Synthetic
training and demo seed data cannot be approved for individualized predictions.

2. Install local dependencies and create development model artifacts before building the image. The generated synthetic models remain research/demo-only and do not enable individualized output:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m ml.generate_synthetic_data --output ml\data\students.csv --rows 3000 --seed 42
.\.venv\Scripts\python.exe -m ml.train --data ml\data\students.csv --artifacts ml\artifacts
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
$env:DEMO_PASSWORD="your-local-demo-password"
docker compose run --rm mindful-campus-api python -m backend.scripts.seed_demo
```

6. Start the application:

```powershell
docker compose up
```

Open the API at `http://127.0.0.1:8080/docs`. For frontend development, run `cd frontend`, `npm.cmd install`, and `npm.cmd run dev`; the Vite proxy targets the API on port 8080.

## API

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | Public | Create a student account |
| POST | `/api/auth/login` | Public | Obtain a JWT |
| POST/DELETE | `/api/consent` | Authenticated student | Give or withdraw consent |
| POST | `/api/surveys` | Student + consent | Store PHQ-9/GAD-7 totals |
| POST | `/api/lifestyle` | Student + consent | Store lifestyle context |
| POST | `/api/predictions/run` | Student + assessment and lifestyle consent | Requires the `survey_id` and `lifestyle_id` returned for the same check-in; uses only those authenticated-user records. Runs only when provenance and governance are verified; otherwise returns `503` without storing a prediction |
| GET | `/api/me/summary` | Student + consent | View self-reported scores and, only when approved, model indicators |
| GET | `/api/me/history` | Student + consent | View own history |
| GET | `/api/me/resources` | Student | View support resources |
| DELETE | `/api/me/data` | Authenticated student | Delete personal stored data |
| GET | `/api/counselor/students` | Counselor | Filter only consented, provenance-approved model indicators |
| GET | `/api/counselor/students/{id}` | Counselor/admin | View an individual; creates an audit event |
| POST | `/api/counselor/students/{id}/notes` | Counselor/admin | Add a case note |
| POST | `/api/counselor/predictions/{id}/review` | Counselor/admin | Mark a record reviewed |
| GET/PATCH | `/api/admin/users...` | Admin | Manage accounts and roles |
| GET | `/api/admin/audit` | Admin | View audit events |
| GET | `/api/admin/stats` | Admin | View aggregate, pseudonymous statistics |
| POST | `/api/admin/models/register` | Admin | Register the configured bundle only after provenance and governance approval |

### Verified Swagger workflow

Open `http://127.0.0.1:8080/docs`, then follow these steps:

1. Register a student with `POST /api/auth/register`, or use an existing
   student account.
2. Click **Authorize**. Enter the student email in the OAuth2 `username`
   field and the password in `password`. Click **Authorize**.
3. Execute `POST /api/consent`. It has no request body. Expected response:
   `{"consent_given": true}`.
4. Execute `POST /api/surveys` with:

   ```json
   {
     "phq9_total": 4,
     "gad7_total": 3,
     "phq9_item_9": 0
   }
   ```

5. Execute `POST /api/lifestyle` with:

   ```json
   {
     "sleep_hours": 7,
     "social_activity_per_week": 2,
     "attendance_percentage": 80,
     "gpa_trend": "stable",
     "stress_level": 3,
     "year_of_study": 2
   }
   ```

6. `POST /api/predictions/run` currently returns `503` because the checked-in
   model bundle has unknown historical training provenance. No individual
   prediction is generated or stored. The student summary distinguishes
   self-reported PHQ-9/GAD-7 questionnaire totals from ML predictions.

The survey, lifestyle, and prediction routes require active student consent.
Submitting survey data before consent returns `403`. Missing or invalid bearer
tokens return `401`. Invalid JSON or values outside the Pydantic field bounds
return `422`. Withdrawal is `DELETE /api/consent`; after withdrawal,
consent-protected storage routes return `403`.

### JSON login alternative

For clients that do not use Swagger OAuth2:

```http
POST /api/auth/login
Content-Type: application/json
```

```json
{
  "email": "student@example.com",
  "password": "your-password"
}
```

Use the returned `access_token` as:

```text
Authorization: Bearer <access_token>
```

## ML methodology

The generator creates approximately 5,000 clearly synthetic records. Features include PHQ-9 total, GAD-7 total, sleep, social activity, attendance, GPA trend, stress level, and year of study. Labels are noisy rule-derived development targets and are not clinical ground truth.

The training pipeline:

1. Uses stratified train/test splitting.
2. Imputes missing values, scales numerical features, and one-hot encodes categorical fields.
3. Applies SMOTE inside the training pipeline only.
4. Compares Logistic Regression, Random Forest, and XGBoost using stratified cross-validation.
5. Selects the candidate by macro recall, macro F1, and ROC-AUC ordering.
6. Saves Joblib models, JSON metrics, and confusion-matrix images.
7. Writes a provenance manifest beside the model files. Generated synthetic
   data is labeled `research_demo_only`; external CSV lineage defaults to
   unverified. Neither output can produce individualized student indicators.

## Evaluation results

These values are read from `ml/artifacts/metrics.json`, generated from the synthetic 5,000-row dataset. They are not claims about real students.

| Target | Selected model | Accuracy | Macro precision | Macro recall | Macro F1 | ROC-AUC |
|---|---|---:|---:|---:|---:|---:|
| Stress | Logistic Regression | 0.8750 | 0.8737 | 0.8781 | 0.8756 | 0.9672 |
| Anxiety | Logistic Regression | 0.8240 | 0.8180 | 0.8465 | 0.8282 | 0.9525 |
| Depression | Logistic Regression | 0.8600 | 0.8540 | 0.8753 | 0.8611 | 0.9700 |

The reported metrics describe fit to generated synthetic labels only. They are
not evidence of real-student performance, fairness, calibration, or clinical
validity. The checked-in legacy model bundle has unknown provenance and is
blocked from individual use.

## Ethics and limitations

- Consent is required before survey, lifestyle, or prediction storage.
- Consent withdrawal and personal data deletion are supported.
- Counselor and admin individual views are audit logged.
- Analytics return pseudonymous identifiers.
- Passwords are bcrypt-hashed and routes use JWT plus role checks.
- PHQ-9 item 9 or a severe total shows a supportive helpline message immediately.
- No automatic outreach occurs.
- Synthetic labels are rule-derived, not ground truth. Model-generated individual risk claims are disabled until provenance and independent governance approval are verified.
- Production deployment requires ethics review, institutional approval, secure secret management, retention policy, accessibility review, and verified local support contacts.

## Future scope

Future work includes institution-approved longitudinal data collection, calibration and fairness audits, richer time-series signals, model monitoring, multilingual accessibility, secure institutional deployment, and evaluated human-support workflows.

## Demo accounts

Run `.\.venv\Scripts\python.exe -m backend.scripts.seed_demo` only for local demonstrations. It creates one admin, two counselors, and twenty synthetic students. The password is generated unless `DEMO_PASSWORD` is supplied. Do not use demo accounts in production.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests ml\tests -q
cd frontend
npm.cmd install
npm.cmd run test
npm.cmd run build
```

Run the frontend separately from `frontend\`:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

The Vite development server is normally
`http://127.0.0.1:5173` and proxies `/api` to the backend on port 8080.
