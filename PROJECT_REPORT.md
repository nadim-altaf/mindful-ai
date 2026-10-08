# AI-Based Mental Health Risk / Wellbeing Analysis Among Students

## A B.Tech Final-Year Project Report

**Institution:** Central University of Kashmir  
**Department:** Information Technology  
**Programme:** B.Tech Computer Science and Engineering  
**Semester:** 7th Semester  
**Submitted by:** Nadim Altaf (2324CUKmr24) and Bilal Ahmad (2324CUKmr10)  
**Academic Year:** To be verified

---

## Certificate

This is to certify that the project report entitled **AI-Based Mental Health Risk / Wellbeing Analysis Among Students** has been prepared by **Nadim Altaf (2324CUKmr24)** and **Bilal Ahmad (2324CUKmr10)** of the Department of Information Technology, Central University of Kashmir, in partial fulfilment of the requirements of the 7th Semester of the B.Tech Computer Science and Engineering programme.

The work presented in this report is reported to have been carried out under appropriate academic supervision. The project is a decision-support and early-screening prototype. It is not intended to provide a psychiatric diagnosis, replace a qualified professional, or determine access to institutional services without human review.

**Project Supervisor:** ____________________  
**Head of Department:** ____________________  
**Date:** ____________________

---

## Declaration

We declare that this project report is our original academic work, except where ideas, instruments, software libraries, datasets, and publications have been acknowledged. No confidential student records are included in this report. Any future institutional dataset must be collected only after ethics approval, informed consent, data minimisation, and an approved data-management plan.

We further declare that the proposed system is a decision-support tool and not a clinical diagnosis system. Its predictions must be interpreted by qualified counsellors and never used as the sole basis for intervention.

### Originality and Plagiarism Statement

The report and implementation have been prepared for this project by the submitted authors. External ideas, datasets, instruments, software libraries, and publications are identified through citations or acknowledgements. The authors have not knowingly copied substantial text or code without attribution. Similarity checking and the final originality threshold shall be verified according to Central University of Kashmir requirements before submission.

**Nadim Altaf:** ____________________  
**Bilal Ahmad:** ____________________  
**Date:** ____________________

---

## Acknowledgement

The authors express their gratitude to the Central University of Kashmir and the Department of Information Technology for providing the academic environment in which this project could be developed. The authors thank the project supervisor, faculty members, counsellors, student volunteers, and peers whose guidance helped shape the problem definition, system design, machine-learning methodology, and privacy safeguards.

The authors also acknowledge the researchers whose published work informed the literature review, particularly the studies by Qasrawi et al., Daza et al., Lopez Steinmetz et al., and Zhai et al. All external resources and instruments must be verified against their original publications and institutional permissions before a production deployment.

---

## Abstract

Student mental-health difficulties may be associated with academic pressure, sleep disruption, social isolation, financial concerns, lifestyle changes, and other personal or environmental factors. The proposed project develops an artificial-intelligence and machine-learning decision-support system for early identification of wellbeing concerns among students. The system is designed to combine self-reported survey responses, academic indicators, sleep patterns, social interaction variables, and selected lifestyle features to estimate stress, anxiety, and depression-related risk levels.

The recommended implementation uses Python, Pandas, NumPy, scikit-learn, XGBoost, SHAP, FastAPI, React with Recharts, PostgreSQL, Docker, and Git/GitHub. Candidate models include Logistic Regression, Decision Tree, Random Forest, Support Vector Machine, XGBoost, and Multi-Layer Perceptron. Class imbalance is addressed using SMOTE within the training pipeline, with evaluation based on recall, precision, F1-score, ROC-AUC, and confusion matrices rather than accuracy alone. Explainability is treated as a core requirement: counsellors should be able to see which feature groups contributed to a flag, while students should receive supportive, non-stigmatising feedback.

The system is explicitly framed as a confidential, human-in-the-loop screening and wellbeing-support tool. It must not diagnose a mental disorder, make autonomous clinical decisions, or expose identifiable responses to unauthorised users. Consent, data minimisation, anonymisation or pseudonymisation, role-based access control, retention limits, audit logs, fairness audits, and ethics-board review are required before collecting real institutional data. The current prototype uses synthetic examples and therefore cannot establish clinical validity or generalisable performance. Such validity must be established through an approved study using an appropriately labelled dataset.

**Keywords:** student wellbeing, mental-health risk, machine learning, stress prediction, anxiety, depression, SHAP, explainable AI, privacy, FastAPI, PostgreSQL.

---

## Table of Contents

1. Introduction  
2. Literature Review  
3. Problem Statement  
4. Project Objectives  
5. Scope  
6. Project Guidelines from Start to End  
7. Requirement Analysis  
8. Feasibility Study  
9. Proposed System Architecture  
10. Dataset Description  
11. Methodology  
12. Machine Learning Models  
13. System Design and Workflow  
14. Recommended Technology Stack  
15. Team Roles and Responsibilities  
16. Ethical Considerations and Data Privacy  
17. Risk Analysis and Mitigation  
18. Implementation Plan / Timeline  
19. Cost Estimation and Budget  
20. Testing Strategy  
21. Expected Outcomes  
22. Evaluation Metrics  
23. Resources and Data Sources  
24. Limitations  
25. Future Scope  
26. Conclusion  
27. References  
Appendix A: Sample Survey Items  
Appendix B: Glossary  
Appendix C: Sample Python Code

---

## List of Tables

| Table | Caption |
|---|---|
| Table 1: | Comparison of related studies |
| Table 2: | Functional requirements |
| Table 3: | Non-functional requirements |
| Table 4: | Dataset feature categories |
| Table 5: | Candidate machine-learning models |
| Table 6: | System actors and responsibilities |
| Table 7: | Recommended technology stack |
| Table 8: | Project risks and mitigation |
| Table 9: | Eighteen-week implementation plan |
| Table 10: | Estimated project budget |
| Table 11: | Testing strategy |
| Table 12: | Evaluation metrics |

## List of Figures

| Figure | Caption |
|---|---|
| Figure 1: | Proposed four-layer system architecture |
| Figure 2: | Conceptual entity-relationship diagram |
| Figure 3: | End-to-end system workflow |
| Figure 4: | Use-case diagram |
| Figure 5: | Eighteen-week Gantt chart |

## List of Abbreviations

| Abbreviation | Meaning |
|---|---|
| AI | Artificial Intelligence |
| API | Application Programming Interface |
| AUC | Area Under the Curve |
| CORS | Cross-Origin Resource Sharing |
| ER | Entity Relationship |
| F1 | Harmonic mean of precision and recall |
| GAD-7 | Generalised Anxiety Disorder-7 instrument |
| GDPR | General Data Protection Regulation |
| HIPAA | Health Insurance Portability and Accountability Act |
| MLP | Multi-Layer Perceptron |
| PHQ-9 | Patient Health Questionnaire-9 instrument |
| PSS | Perceived Stress Scale |
| RBAC | Role-Based Access Control |
| ROC | Receiver Operating Characteristic |
| SHAP | SHapley Additive exPlanations |
| SVM | Support Vector Machine |
| UAT | User Acceptance Testing |

---

# 1. Introduction

## 1.1 Background

Student life combines academic requirements with social, financial, family, health, and career pressures. Stress can be temporary and adaptive, but persistent or severe symptoms may affect attendance, concentration, sleep, academic performance, relationships, and safety. The difficulty is not only the existence of these concerns but also their invisibility: a student may continue attending classes while experiencing substantial distress.

Institutions commonly depend on students voluntarily approaching a counsellor or on periodic surveys. These approaches are valuable but may be reactive and may not identify students who do not know how to seek help, fear stigma, or do not recognise that their symptoms warrant support. A confidential, carefully governed digital screening system could help identify patterns earlier and direct students towards human support.

## 1.2 Project Motivation

Machine learning can detect relationships across several structured variables. Academic performance, sleep regularity, social connectedness, perceived stress, anxiety responses, and wellbeing indicators may jointly provide a more useful picture than a single variable. However, the use of AI in mental health introduces serious risks, including false positives, false negatives, discrimination, privacy breaches, over-reliance on scores, and inappropriate automation.

Therefore, this project is designed as a **decision-support tool**, not a clinical diagnosis tool. It provides risk estimates and explainable signals to support qualified counsellors and encourages students to seek appropriate help. It does not label students, prescribe treatment, or make high-stakes decisions autonomously.

## 1.3 Problem Context

The system context includes:

1. self-reported responses from approved instruments such as PHQ-9, GAD-7, and PSS;
2. selected academic and attendance indicators;
3. sleep and lifestyle patterns;
4. social-interaction and support indicators;
5. a validated machine-learning model;
6. a confidential dashboard for authorised counsellors; and
7. student-facing feedback that is supportive and non-diagnostic.

Project-specific prevalence, accuracy, and population statistics are not asserted here because they require verification from an approved local dataset and original sources.

# 2. Literature Review

## 2.1 Existing Research

Research has examined whether machine learning can identify mental-health risk from survey, demographic, behavioural, and contextual variables. The studies below were supplied for this project and are used without adding unsupported citations.

Qasrawi et al. studied depression and anxiety risk among 3,984 schoolchildren in the West Bank [1]. The study reported that Support Vector Machine and Random Forest approaches performed best among the evaluated methods. Its setting demonstrates the value of comparing multiple classifiers and the importance of population-specific validation.

Daza et al. conducted a systematic review of machine-learning techniques for predicting anxiety and stress in college students [2]. The review is relevant because it frames the field as methodologically varied: datasets, labels, feature definitions, validation methods, and reporting quality can differ substantially. This project therefore specifies a reproducible preprocessing and evaluation protocol rather than relying on one headline metric.

Lopez Steinmetz et al. evaluated machine-learning models for predicting depression among 1,492 Argentinean college students during COVID-19 quarantine [3]. The study illustrates how context can influence mental-health signals and why temporal, cultural, and environmental changes must be recorded when interpreting a model.

Zhai et al. used machine learning on 61,619 students from the Healthy Minds Study in the United States [4]. The large sample demonstrates the potential of population-scale survey data, while also highlighting that a model trained in one country or survey system should not automatically be treated as valid for students at the Central University of Kashmir.

## 2.2 Comparison of Related Studies

**Table 1: Comparison of related studies**

| Study | Population and context | Main focus | Reported relevant finding | Relevance to proposed project |
|---|---|---|---|---|
| Qasrawi et al. (2022) | 3,984 schoolchildren, West Bank | Depression and anxiety risk | SVM and Random Forest performed best among evaluated models | Supports comparative modelling and local validation |
| Daza et al. (2023) | College-student literature | Systematic review of anxiety and stress prediction | Shows diversity in ML methods and study quality | Supports a documented, reproducible evaluation protocol |
| Lopez Steinmetz et al. (2024) | 1,492 Argentinean college students during quarantine | Depression prediction | Demonstrates the importance of contextual and temporal factors | Supports context-aware interpretation and external validation |
| Zhai et al. (2025) | 61,619 US college students, Healthy Minds Study | Student mental-health prediction | Demonstrates large-scale survey-based modelling | Supports scalable design but not automatic transferability |

## 2.3 Research Gap

The proposed project addresses an implementation-oriented gap: a privacy-aware, explainable, institution-oriented workflow connecting consented student data, model comparison, counsellor review, and supportive feedback. The system must be evaluated for fairness, calibration, missing data, and subgroup performance rather than only overall accuracy. Since the current project does not yet possess a verified institutional dataset, claims of clinical effectiveness remain future work.

# 3. Problem Statement

There is a need for a confidential and explainable machine-learning decision-support system that can analyse approved academic, behavioural, lifestyle, and self-reported survey features to identify students who may benefit from timely human support. The system must provide useful risk stratification while protecting privacy, limiting access, reducing bias, handling class imbalance, and avoiding the presentation of predictions as diagnoses.

# 4. Project Objectives

1. To design an AI/ML system analysing behavioural, academic, lifestyle, and survey data for early signals of mental-health risk.
2. To build and compare models for stress, anxiety, and depression-related risk levels.
3. To support timely, data-informed review by authorised counsellors.
4. To promote a proactive and confidential approach to student wellbeing.
5. To apply explainability, consent, data minimisation, access control, and human-in-the-loop review.
6. To establish a reproducible evaluation protocol using clinically or academically justified labels.

# 5. Scope

## 5.1 In Scope

- Student-facing confidential check-in interface.
- Consent-aware collection of approved data.
- Data validation, preprocessing, and missing-value handling.
- Feature engineering for academic, sleep, social, and survey variables.
- Comparison of Logistic Regression, Decision Tree, Random Forest, SVM, XGBoost, and MLP.
- SMOTE applied only inside training folds where appropriate.
- Explainability using feature contributions and SHAP for tree-based models.
- Counsellor-facing risk summaries with human review.
- FastAPI prediction service and React/Recharts dashboard.
- PostgreSQL persistence only after explicit consent.
- Docker-based reproducible deployment.
- Testing, documentation, and an ethics/privacy plan.

## 5.2 Out of Scope

- Psychiatric diagnosis or treatment recommendation.
- Emergency-response automation.
- Replacement of counsellors or clinical professionals.
- Unconsented monitoring of messages, cameras, microphones, or private devices.
- Automatic disciplinary, admission, scholarship, or grading decisions.
- Public release of identifiable student data.
- Claims of clinical validity before an approved validation study.

# 6. Project Guidelines from Start to End

## 6.1 Planning

The team shall define the problem, stakeholders, intended users, success criteria, data dictionary, ethics risks, and project boundaries. A requirements baseline shall be approved before implementation.

## 6.2 Data Collection

Only necessary data shall be collected. Instrument licences, permission requirements, ethics approval, consent wording, retention rules, and anonymisation procedures shall be documented before recruitment. Synthetic or public data may be used for development, but it shall not be described as local clinical evidence.

## 6.3 Development

The API contract, frontend components, model pipeline, database schema, logging policy, and access control design shall be version-controlled. Secrets shall be kept outside source code.

## 6.4 Model Testing

Data shall be divided using participant-level splits. Preprocessing and SMOTE shall be fitted only on training folds to avoid leakage. Performance shall be reported by class and, where ethically and statistically appropriate, by relevant subgroups.

## 6.5 Ethics and Legal Review

The project shall seek institutional ethics-board or equivalent approval before collecting identifiable or sensitive institutional data. The team shall document consent withdrawal, data deletion, breach response, access review, and escalation procedures.

## 6.6 Documentation and Submission

The final submission shall include the report, source code, requirements, data dictionary, model card, test results, privacy plan, user guide, deployment guide, and a statement distinguishing verified results from proposed future work.

# 7. Requirement Analysis

## 7.1 Functional Requirements

**Table 2: Functional requirements**

| ID | Requirement |
|---|---|
| FR-01 | The student shall be able to complete an approved wellbeing check-in. |
| FR-02 | The system shall validate feature ranges and required fields. |
| FR-03 | The system shall generate risk estimates using the selected model. |
| FR-04 | The system shall show a non-diagnostic, supportive student message. |
| FR-05 | The system shall record data only when explicit consent is provided. |
| FR-06 | The counsellor shall view authorised, explainable risk summaries. |
| FR-07 | The counsellor shall record review status and follow-up action. |
| FR-08 | The administrator shall manage roles, retention policies, and audit access. |
| FR-09 | The system shall expose a documented FastAPI endpoint. |
| FR-10 | The system shall export de-identified evaluation results for research review. |

## 7.2 Non-Functional Requirements

**Table 3: Non-functional requirements**

| Category | Requirement |
|---|---|
| Privacy | Consent, minimisation, pseudonymisation, retention limits, and access logs |
| Security | TLS, secret management, password hashing, RBAC, secure headers, and backups |
| Reliability | Graceful API errors and no silent success when prediction fails |
| Usability | Mobile-friendly, accessible, plain-language feedback |
| Explainability | Feature-level explanations suitable for counsellor review |
| Performance | Response time target to be verified under the selected deployment load |
| Maintainability | Modular code, tests, documentation, and reproducible environments |
| Fairness | Subgroup evaluation and documented limitations |
| Auditability | Versioned datasets, model versions, and prediction metadata |

## 7.3 Hardware Requirements

Development may use a modern laptop with a multi-core CPU, 8 GB or more RAM, sufficient storage, and reliable network access. GPU hardware is not required for baseline models. Production sizing is to be verified using load testing and institutional requirements.

## 7.4 Software Requirements

Python 3.x, Pandas, NumPy, scikit-learn, XGBoost, SHAP, FastAPI, React, Recharts, PostgreSQL, Docker, Git, and a private GitHub repository are recommended. Exact package versions shall be pinned in deployment manifests.

# 8. Feasibility Study

## 8.1 Technical Feasibility

The system is technically feasible because the selected tools support tabular machine learning, API validation, dashboard development, relational persistence, containerisation, and explainability. The principal technical uncertainties are data quality, label validity, subgroup imbalance, missingness, calibration, and secure institutional integration.

## 8.2 Economic Feasibility

The recommended stack is predominantly open source. Costs are therefore concentrated in staff time, secure hosting, ethics review support, backups, domain or institutional infrastructure, and possible professional validation.

## 8.3 Operational Feasibility

The system can complement existing counselling workflows if counsellors are trained, escalation rules are documented, and the dashboard does not create unmanageable alert volumes. Student participation must be voluntary and must not affect academic standing.

## 8.4 Schedule Feasibility

An 18-week plan is feasible for a supervised academic prototype if requirements are stabilised early and model claims remain proportionate to available data.

# 9. Proposed System Architecture

## 9.1 Architecture Layers

1. **Data Collection Layer:** React forms, approved survey instruments, and consent controls.
2. **Processing Layer:** FastAPI validation, Pandas/NumPy transformations, missing-data handling, and feature engineering.
3. **Modelling Layer:** scikit-learn baselines, XGBoost, SMOTE training pipeline, calibration, and SHAP explanations.
4. **Presentation Layer:** student feedback, counsellor dashboard, Recharts trends, alerts requiring human review, and audit views.

**Figure 1: Proposed four-layer system architecture**

```mermaid
flowchart TB
  A[Student check-in and approved surveys] --> B[React + Recharts frontend]
  B --> C[FastAPI validation and consent gateway]
  C --> D[Pandas / NumPy preprocessing]
  D --> E[ML pipeline: LR, DT, RF, SVM, XGBoost, MLP]
  E --> F[SHAP and feature contributions]
  F --> G[Student feedback]
  F --> H[Counsellor dashboard and human review]
  C --> I[(PostgreSQL: consented records only)]
  H --> I
  I --> J[RBAC, audit, retention and de-identification]
```

## 9.2 Database Design

The conceptual database includes students or pseudonymous participants, consent records, check-ins, feature values, predictions, explanations, counsellor reviews, and audit events. A production system should separate identifying information from research features and use a controlled linkage mechanism.

**Figure 2: Conceptual entity-relationship diagram**

```mermaid
erDiagram
  PARTICIPANT ||--o{ CONSENT : grants
  PARTICIPANT ||--o{ CHECK_IN : submits
  CHECK_IN ||--|| PREDICTION : produces
  PREDICTION ||--o{ EXPLANATION : contains
  PREDICTION ||--o{ COUNSELLOR_REVIEW : receives
  USER ||--o{ COUNSELLOR_REVIEW : performs
  USER ||--o{ AUDIT_EVENT : creates
  PARTICIPANT {
    uuid participant_id PK
    string pseudonymous_key
    datetime created_at
  }
  CONSENT {
    uuid consent_id PK
    uuid participant_id FK
    string purpose
    datetime granted_at
    datetime withdrawn_at
  }
  CHECK_IN {
    uuid check_in_id PK
    uuid participant_id FK
    json feature_snapshot
    datetime created_at
  }
  PREDICTION {
    uuid prediction_id PK
    uuid check_in_id FK
    string model_version
    float risk_probability
    int wellbeing_score
  }
  EXPLANATION {
    uuid explanation_id PK
    uuid prediction_id FK
    string feature_name
    float contribution
  }
  COUNSELLOR_REVIEW {
    uuid review_id PK
    uuid prediction_id FK
    uuid reviewer_id FK
    string status
    text note
  }
```

# 10. Dataset Description

The final dataset must be defined by a data dictionary and approved collection protocol. The table below describes proposed categories, not verified observations or prevalence.

**Table 4: Dataset feature categories**

| Category | Example features | Type | Privacy and quality notes |
|---|---|---|---|
| Demographic context | Age band, programme, semester | Categorical | Avoid unnecessary identity fields |
| Academic | Attendance band, grade trend, workload perception | Numeric/categorical | Use bands where exact values are unnecessary |
| Sleep | Sleep duration band, regularity, sleep quality | Numeric/categorical | Self-report may be noisy |
| Social | Perceived support, isolation, interaction frequency | Ordinal | Avoid collecting private message content |
| Lifestyle | Physical activity, meal regularity, screen-time band | Ordinal/numeric | Collect only justified features |
| Surveys | PHQ-9, GAD-7, PSS responses | Ordinal | Instrument permissions and scoring must be verified |
| Outcome labels | Approved risk category or referral outcome | Categorical | Labels require professional and ethics review |
| Metadata | Timestamp, model version, consent status | Metadata | Needed for auditability and drift monitoring |

# 11. Methodology

## 11.1 Consent and Data Governance

The student shall see a clear explanation of what is collected, why it is collected, who can access it, how long it will be retained, and how consent can be withdrawn. Consent shall be separate from academic participation. Emergency guidance shall direct a student to local emergency services or qualified support; the model must not promise emergency monitoring.

## 11.2 Preprocessing

Preprocessing includes schema validation, duplicate detection, missing-value analysis, range checks, categorical encoding, scaling where required, and participant-level splitting. Any imputation or encoding fitted on training data must be applied unchanged to validation and test data.

## 11.3 Feature Engineering

Potential engineered features include sleep irregularity, academic workload bands, recent grade trend, support score, survey subscale totals, and interaction terms justified by domain knowledge. Feature engineering must avoid post-outcome leakage and must be documented in the data dictionary.

## 11.4 Training and Validation

The dataset shall be divided into training, validation, and held-out test partitions. Stratified cross-validation may be used for model selection. SMOTE shall be applied only to the training portion of each fold. A final untouched test set shall be used once for the principal estimate.

## 11.5 Interpretability

Logistic Regression coefficients and permutation or feature importance can provide baseline explanations. SHAP is recommended for XGBoost and other complex models. Explanations must be presented as model associations, not causes. Counsellors must be able to challenge an output and record a human decision.

# 12. Machine Learning Models

**Table 5: Candidate machine-learning models**

| Model | Strength | Limitation | Proposed use |
|---|---|---|---|
| Logistic Regression | Interpretable, strong baseline, probability output | Linear decision boundary | Baseline and calibration comparison |
| Decision Tree | Easy to visualise | Can overfit | Transparent benchmark |
| Random Forest | Robust non-linear ensemble | Less compact explanation | Strong tabular baseline |
| SVM | Effective in moderate-dimensional spaces | Probability calibration and scaling required | Comparative classifier |
| XGBoost | Strong tabular performance potential | More complex, needs careful tuning | High-accuracy candidate |
| MLP | Learns non-linear interactions | Needs careful tuning and more data | Experimental neural baseline |

The selected production model shall be based on more than the highest accuracy. Recall for risk classes, calibration, subgroup performance, explainability, operational burden, and reproducibility must be considered. SMOTE may be used for training imbalance, but its impact must be compared against class weights and threshold tuning.

# 13. System Design and Workflow

## 13.1 End-to-End Workflow

**Figure 3: End-to-end system workflow**

```mermaid
flowchart LR
  A[Student gives informed consent] --> B[Completes approved check-in]
  B --> C[API validates ranges and schema]
  C --> D[Preprocesses feature vector]
  D --> E[Loads versioned model]
  E --> F[Generates probability and explanation]
  F --> G[Student receives supportive feedback]
  F --> H[Authorised counsellor reviews flag]
  H --> I[Human follow-up or no action]
  I --> J[Audit and retention policy]
```

## 13.2 Actors

**Table 6: System actors and responsibilities**

| Actor | Responsibilities | Restrictions |
|---|---|---|
| Student | Complete check-in, review feedback, manage consent | Cannot view another students data |
| Counsellor | Review authorised flags, add follow-up notes, override model interpretation | Cannot export unrestricted identifiable data |
| Administrator | Manage users, roles, retention, model deployment metadata | Should not make clinical decisions |
| Researcher | Analyse approved de-identified data | Access requires ethics and governance approval |
| ML engineer | Train, test, document, and monitor models | No direct access to identifiers by default |

## 13.3 Use Cases

**Figure 4: Use-case diagram**

```mermaid
flowchart LR
  S[Student] --> U1((Complete check-in))
  S --> U2((View supportive feedback))
  S --> U3((Grant or withdraw consent))
  C[Counsellor] --> U4((Review risk summary))
  C --> U5((Record follow-up))
  A[Administrator] --> U6((Manage RBAC and retention))
  R[Researcher] --> U7((Analyse de-identified data))
  ML[ML Engineer] --> U8((Train and monitor model))
```

# 14. Recommended Technology Stack

**Table 7: Recommended technology stack**

| Layer | Best-fit technology | Justification |
|---|---|---|
| Programming language | Python 3.x | Dominant data-science ecosystem and academic tooling |
| Data handling | Pandas + NumPy | Standard tabular manipulation and numerical operations |
| Core ML | scikit-learn | Consistent estimators, pipelines, validation, and metrics |
| High-accuracy modelling | XGBoost | Strong candidate for structured tabular data |
| Explainability | SHAP | Standard local and global explanations for complex models |
| Backend/API | FastAPI | Typed validation, high performance, and automatic API documentation |
| Frontend/dashboard | React + Recharts | Component-based dashboard and maintainable visualisation |
| Database | PostgreSQL | ACID transactions, roles, mature ecosystem, and relational integrity |
| Deployment | Docker + institutional/private cloud | Reproducibility and institutional control of sensitive data |
| Version control | Git + private GitHub | Collaboration, auditability, and controlled source access |

# 15. Team Roles and Responsibilities

Nadim Altaf may lead backend architecture, data governance documentation, API integration, database design, and deployment automation. Bilal Ahmad may lead dataset documentation, preprocessing, model comparison, explainability analysis, and dashboard evaluation. Both members shall jointly perform requirements analysis, ethics documentation, testing, report writing, presentation preparation, and code review. The final allocation shall be confirmed with the supervisor.

# 16. Ethical Considerations and Data Privacy

## 16.1 Consent

Consent must be informed, voluntary, specific, revocable, and separate from academic evaluation. Students must be able to receive ordinary educational services without participating.

## 16.2 Data Minimisation and Anonymisation

The system should collect only variables necessary for the stated purpose. Direct identifiers should be separated from model features. Pseudonymisation is not the same as anonymity; linkage keys require stronger protection.

## 16.3 Access Control

RBAC shall restrict access by role. Counsellors may access only assigned or authorised cases. Researchers should receive de-identified extracts. Administrators should not automatically receive clinical notes.

## 16.4 Human-in-the-Loop

Every flag requires qualified human interpretation. A high score must not trigger an automatic diagnosis or punitive action. A counsellor should be able to document disagreement with the model.

## 16.5 Fairness Audits

Performance, calibration, false-negative rates, and false-positive rates should be examined across relevant groups where sample sizes and ethics approval permit. The team must report groups for which evaluation is statistically unreliable.

## 16.6 Ethics Board and Legal Review

Institutional ethics approval, data-protection review, instrument permissions, retention schedules, breach response, and applicable national or institutional regulations must be confirmed before deployment. Legal compliance is to be verified for the institution and deployment jurisdiction.

# 17. Risk Analysis and Mitigation

**Table 8: Project risks and mitigation**

| Risk | Likelihood | Impact | Mitigation |
|---|---:|---:|---|
| False negative misses a student needing help | Medium | High | Prioritise recall, provide universal support links, human review |
| False positive creates anxiety or stigma | Medium | High | Non-diagnostic language, counsellor review, calibrated thresholds |
| Privacy breach | Medium | High | Encryption, RBAC, minimisation, audits, secure deployment |
| Biased performance across groups | Medium | High | Subgroup evaluation, fairness audit, threshold review |
| Invalid or noisy labels | High | High | Professional label protocol and verified instruments |
| Class imbalance | High | Medium | SMOTE in training folds, class weights, recall and PR-AUC |
| Data leakage | Medium | High | Participant-level splits and pipeline isolation |
| Model drift | Medium | Medium | Monitoring, periodic revalidation, versioned models |
| Alert fatigue | Medium | Medium | Threshold governance and counsellor workflow testing |
| Unauthorised secondary use | Low/Medium | High | Purpose limitation, consent and retention controls |
| Dependency or deployment failure | Medium | Medium | Pinned versions, Docker, backups, health checks |

# 18. Implementation Plan / Timeline

**Table 9: Eighteen-week implementation plan**

| Phase | Weeks | Major activities | Deliverable |
|---|---|---|---|
| Phase 1: Planning | 13 | Requirements, stakeholders, ethics questions, literature | Approved requirements and protocol |
| Phase 2: Data | 46 | Data dictionary, instruments, consent, cleaning plan | Dataset specification |
| Phase 3: Baseline ML | 79 | Preprocessing, baselines, imbalance handling | Baseline evaluation |
| Phase 4: Advanced ML | 1012 | XGBoost, MLP comparison, SHAP, calibration | Model card and selected candidate |
| Phase 5: System build | 1316 | FastAPI, React dashboard, PostgreSQL, Docker | Integrated prototype |
| Phase 6: Validation and submission | 1718 | Testing, UAT, documentation, presentation | Final report and demonstration |

**Figure 5: Eighteen-week Gantt chart**

```text
Activity                         01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17 18
Planning and requirements          
Ethics and consent design                
Data dictionary and preparation            
Baseline preprocessing                                
Model comparison and SMOTE                                
XGBoost, MLP and SHAP                                        
FastAPI and database design                                        
React and Recharts dashboard                                         
Integration and Docker                                                    
Testing and UAT                                                               
Report and presentation                                                          
```

# 19. Cost Estimation and Budget

The following is an indicative academic prototype budget. Actual institutional prices, cloud policies, and hardware availability are to be verified.

**Table 10: Estimated project budget**

| Item | Estimated cost (INR) | Notes |
|---|---:|---|
| Open-source software | 0 | Python, libraries, React, PostgreSQL, Docker |
| Development workstation | 080,000 | Existing lab or personal machine; to be verified |
| Institutional/private hosting | 030,000 | Depends on university infrastructure |
| Secure backup storage | 010,000 | Depends on retention and provider |
| Printing and binding | 2,0005,000 | To be verified locally |
| Ethics/data-governance support | To be verified | Institutional requirement |
| Professional validation/counselling consultation | To be verified | Essential for production claims |
| **Indicative academic total** | **2,000125,000** | Excludes unpriced institutional services |

# 20. Testing Strategy

**Table 11: Testing strategy**

| Test type | Scope | Example evidence |
|---|---|---|
| Unit testing | Validators, feature transforms, scoring, permissions | Automated test cases |
| Integration testing | React-FastAPI-database flow | Consent and prediction API tests |
| Model validation | Cross-validation, held-out test, calibration | Metrics and confidence intervals |
| Security testing | RBAC, injection, secrets, headers, access logs | Security test report |
| Privacy testing | Consent withdrawal, deletion, minimisation | Data-flow and deletion evidence |
| Usability testing | Student and counsellor workflows | Task completion and feedback |
| Accessibility testing | Keyboard, contrast, labels, responsive layout | Accessibility checklist |
| UAT | Supervisor and approved user scenarios | Signed acceptance record |

# 21. Expected Outcomes

1. A modular, documented prototype for confidential wellbeing screening.
2. A reproducible comparison of classical and advanced tabular models.
3. A validated API contract for prediction and consent.
4. A React dashboard with trend visualisation and supportive messaging.
5. Explainable outputs that counsellors can review.
6. A privacy, ethics, and risk-management plan.
7. A model card clearly separating verified performance from future validation.

# 22. Evaluation Metrics

**Table 12: Evaluation metrics**

| Metric | Meaning | Project interpretation |
|---|---|---|
| Accuracy | Correct predictions overall | Report but do not use alone under imbalance |
| Precision | Proportion of flagged cases that are positive | Important for counsellor workload |
| Recall/sensitivity | Proportion of positive cases detected | Prioritise recall for serious risk classes |
| F1-score | Harmonic mean of precision and recall | Useful balance for imbalanced classes |
| ROC-AUC | Ranking discrimination across thresholds | Compare models, with calibration separately |
| PR-AUC | Precision-recall performance | Particularly informative for rare positive classes |
| Confusion matrix | Class-level error breakdown | Shows false negatives and false positives |
| Calibration | Agreement between probabilities and outcomes | Needed before interpreting risk probabilities |

Stress recall should receive explicit attention because missing a student with substantial stress may be more harmful than generating an additional review case. Threshold selection must nevertheless consider alert fatigue and student wellbeing. Confidence intervals, repeated splits, and subgroup performance should be reported where sample size permits.

# 23. Resources and Data Sources

Potential resources include Kaggle student mental-health datasets, the UCI repository, the StudentLife dataset, PHQ-9, GAD-7, and PSS instruments, official library documentation, IEEE Xplore, and Google Scholar. Public datasets must be checked for licence, provenance, consent scope, label definitions, missingness, and suitability for the intended population. Dataset access and instrument use must be verified before inclusion.

The four supplied related studies are the only external studies cited in this report. No project-specific performance statistic is claimed without a verified experiment.

# 24. Limitations

The current prototype uses synthetic examples and cannot demonstrate clinical accuracy. Self-reported data may contain recall bias, social-desirability bias, or missing values. A model trained in one student population may not generalise to Central University of Kashmir. Mental-health risk is dynamic and contextual; a structured feature vector cannot represent a students full experience. Explainability methods describe model behaviour and do not establish causation. Privacy protections reduce risk but cannot guarantee zero risk. A production system also requires professional validation, institutional governance, cybersecurity review, and longitudinal monitoring.

# 25. Future Scope

Future work may include an approved local longitudinal dataset, clinician-reviewed labels, calibrated XGBoost models, SHAP dashboards, fairness and drift monitoring, secure institutional single sign-on, multilingual support, accessibility improvements, counsellor workload analytics, federated learning where appropriate, and research on intervention outcomes. Any extension must preserve consent, human oversight, and the non-diagnostic scope.

# 26. Conclusion

This project proposes a complete AI/ML architecture for early wellbeing and mental-health risk screening among students. It addresses the problem of concerns remaining unnoticed by applying machine learning to approved survey responses, academic indicators, lifestyle patterns, sleep information, and social-support features. The system combines comparative models, explainability, a secure API, a React dashboard, and consented PostgreSQL persistence. The central design principle is that technology should support human care rather than replace it.

The proposed system can improve the visibility of wellbeing concerns and help counsellors prioritise timely, confidential support, but it must not be presented as a diagnostic authority. Its expected benefit is earlier human review and more actionable support while preserving consent, data minimisation, anonymisation or pseudonymisation, role-based access control, fairness auditing, retention limits, and human oversight. The reliability of the project depends more on ethical data governance, sound labels, calibrated evaluation, and responsible use than on model complexity alone. Before institutional deployment, the system must undergo ethics approval, professional review, security testing, and validation using an appropriate and lawfully obtained dataset.

# 27. References

[1] Qasrawi et al., Machine Learning for Depression and Anxiety Risk Prediction in Schoolchildren in the West Bank, *JMIR Formative Research*, vol. 6, no. 8, article e32736, 2022. Details should be checked against the publisher record before final submission.

[2] Daza et al., Machine Learning Techniques to Predict Anxiety and Stress in College Students: A Systematic Review, *Informatics in Medicine Unlocked*, vol. 43, article 101391, 2023. Details should be checked against the publisher record before final submission.

[3] Lopez Steinmetz et al., Machine Learning Models Predicting Depression in Argentinean College Students During COVID-19 Quarantine, *Frontiers in Psychiatry*, 2024. Volume, issue, article number, and DOI should be verified from the publisher record.

[4] Zhai et al., Machine Learning on Healthy Minds Study Data for College Student Mental-Health Prediction, *Journal of Counseling & Development*, vol. 103, no. 1, pp. 110-125, 2025. Full title and DOI should be verified from the publisher record.

---

# Appendix A: Sample Survey Items

The following are illustrative item categories only. Official wording, scoring, licensing, translation, and administration instructions must be verified from the authorised PHQ-9, GAD-7, and PSS sources before use.

1. During the selected recall period, how often did the student experience reduced interest or pleasure?
2. How often did the student feel nervous, anxious, or unable to stop worrying?
3. How often did the student feel unable to control important things in life?
4. How often did the student experience sleep difficulty?
5. How often did the student feel supported by friends, family, or campus services?
6. How often did academic workload feel overwhelming?
7. How regular was sleep during the previous week?
8. How comfortable would the student be contacting a counsellor?

The instruments original response options and scoring rules must not be altered without appropriate validation.

# Appendix B: Glossary

**Calibration:** Agreement between predicted probabilities and observed outcomes.  
**Class imbalance:** A situation in which one outcome class has substantially more observations than another.  
**Data leakage:** Unintended use of information from validation/test data during training.  
**Decision-support tool:** Software that informs a qualified human decision-maker without replacing that decision-maker.  
**Feature:** An input variable used by a model.  
**Human-in-the-loop:** A workflow in which a qualified person reviews and acts on model output.  
**Model drift:** Change in data or relationships that reduces model reliability over time.  
**Pseudonymisation:** Replacing identifiers with codes while retaining a controlled possibility of linkage.  
**SMOTE:** Synthetic Minority Over-sampling Technique for training-data imbalance.  
**SHAP:** A method for attributing a prediction to feature contributions based on Shapley-value ideas.

# Appendix C: Sample Python Code for Preprocessing and Model Training

The following illustrative code is intended for a controlled research notebook. It is not a clinical deployment script. Labels, feature names, validation design, and thresholds must be approved and verified.

```python
from pathlib import Path

import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DATA_PATH = Path("approved_deidentified_data.csv")
TARGET = "risk_label"

df = pd.read_csv(DATA_PATH)
features = ["mood_score", "sleep_hours", "stress_score", "support_score"]
X = df[features]
y = df[TARGET]

numeric_features = features
numeric_pipeline = Pipeline(
    [
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]
)
preprocessor = ColumnTransformer(
    [("numeric", numeric_pipeline, numeric_features)],
    remainder="drop",
)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42
)

# In a rigorous project, SMOTE should be inside each training fold.
X_train_processed = preprocessor.fit_transform(X_train)
X_test_processed = preprocessor.transform(X_test)
X_train_balanced, y_train_balanced = SMOTE(random_state=42).fit_resample(
    X_train_processed, y_train
)

model = LogisticRegression(
    class_weight="balanced",
    max_iter=1000,
    random_state=42,
)
model.fit(X_train_balanced, y_train_balanced)

predictions = model.predict(X_test_processed)
probabilities = model.predict_proba(X_test_processed)[:, 1]

print(classification_report(y_test, predictions))
print(confusion_matrix(y_test, predictions))
print("ROC-AUC:", roc_auc_score(y_test, probabilities))
```

For final submission, the code should be extended with participant-level splitting, nested or repeated cross-validation where justified, an untouched test set, calibration analysis, subgroup evaluation, model versioning, and a model card. The `imblearn` dependency and its version must be added to the deployment manifest if this sample is executed.
