# Mindful Campus Architecture

Mindful Campus is a privacy-first, human-reviewed decision-support platform for student wellbeing. It uses synthetic data during development and must never be treated as a clinical assessment service.

## System architecture

```mermaid
flowchart LR
    Student[Student browser] --> Web[React TypeScript frontend]
    Web --> API[FastAPI API]
    API --> Auth[JWT access and refresh auth]
    API --> Consent[Consent and privacy gate]
    API --> DB[(PostgreSQL)]
    API --> ML[Versioned ML service]
    ML --> Models[Scikit-learn and XGBoost artifacts]
    ML --> SHAP[SHAP factors]
    API --> Counselor[Counselor dashboard]
    API --> Admin[Admin dashboard]
    Counselor --> Review[Human review and case notes]
    API --> Audit[Audit log and request ID logging]
```

## Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ ROLES : assigned
    USERS ||--o| CONSENTS : gives
    USERS ||--o{ SURVEY_RESPONSES : submits
    USERS ||--o{ PREDICTIONS : receives
    USERS ||--o{ CASE_NOTES : writes
    USERS ||--o{ AUDIT_LOGS : creates
    PREDICTIONS ||--o| REVIEW_STATUS : has
    PREDICTIONS ||--o{ ALERTS : creates
    MODEL_REGISTRY ||--o{ PREDICTIONS : produces
    USERS {
        uuid id PK
        string email UK
        string password_hash
        string full_name
        boolean is_active
    }
    ROLES {
        uuid user_id FK
        string role
    }
    CONSENTS {
        uuid id PK
        uuid user_id FK
        string version
        boolean is_active
        datetime given_at
        datetime withdrawn_at
    }
    SURVEY_RESPONSES {
        uuid id PK
        uuid user_id FK
        json phq9_items
        integer phq9_total
        json gad7_items
        integer gad7_total
        json lifestyle
        datetime submitted_at
    }
    PREDICTIONS {
        uuid id PK
        uuid user_id FK
        string stress_level
        string anxiety_level
        string depression_level
        json confidence
        json shap_factors
        string model_version
    }
    REVIEW_STATUS {
        uuid prediction_id FK
        boolean reviewed
        uuid reviewer_id FK
        datetime reviewed_at
    }
    ALERTS {
        uuid id PK
        uuid prediction_id FK
        string priority
        string reason
        boolean resolved
    }
    CASE_NOTES {
        uuid id PK
        uuid student_id FK
        uuid counselor_id FK
        text note
    }
    AUDIT_LOGS {
        uuid id PK
        uuid actor_id FK
        string action
        uuid target_id
        string reason
        datetime created_at
    }
    MODEL_REGISTRY {
        string version PK
        boolean active
        json metrics
    }
```

## Use cases

```mermaid
flowchart LR
    S[Student] --> C[Give or withdraw consent]
    S --> Q[Submit survey and lifestyle data]
    S --> V[View personal summary and resources]
    Cn[Counselor] --> L[List consented pseudonymous students]
    Cn --> R[Review alert and SHAP factors]
    Cn --> N[Write note and mark reviewed]
    A[Administrator] --> U[Manage users and models]
    A --> Au[View audit log and aggregate statistics]
```

## Prediction and review sequence

```mermaid
sequenceDiagram
    actor Student
    participant UI as React UI
    participant API as FastAPI
    participant DB as PostgreSQL
    participant ML as ML service
    actor Counselor

    Student->>UI: Complete consent and survey
    UI->>API: Submit validated responses
    API->>DB: Store only with active consent
    API->>ML: Request active model prediction
    ML-->>API: Levels, confidence, SHAP factors
    API->>DB: Store prediction and possible alert
    API-->>UI: Summary and immediate safety message
    Counselor->>UI: Open consented alert
    UI->>API: Request individual record with reason
    API->>DB: Write audit event
    API-->>UI: Pseudonymous record and factors
    Counselor->>API: Add note and mark reviewed
    API->>DB: Store human review
```
