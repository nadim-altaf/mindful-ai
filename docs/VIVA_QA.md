# Viva questions and model answers

1. **Why use machine learning?** To combine multiple behavioural and academic signals consistently for early support prioritisation.
2. **Why is the tool not a clinical service?** Training labels are synthetic and predictions require qualified human interpretation.
3. **Why Logistic Regression?** It is a transparent, strong tabular baseline.
4. **Why Random Forest?** It captures non-linear interactions and is robust on mixed features.
5. **Why XGBoost?** It is an effective gradient-boosted model for structured data.
6. **Why SVM?** It provides a useful margin-based comparison.
7. **Why SMOTE?** It reduces training bias when risk classes are uneven; it is applied only inside training.
8. **Why does recall matter?** Missing a student who may benefit from support can be more harmful than a review-worthy false alert.
9. **What is SHAP?** A feature-attribution method that explains each model output.
10. **Why synthetic data?** It enables development without exposing real student records.
11. **What is consent gating?** No survey, lifestyle, or prediction record is stored before active consent.
12. **What happens after withdrawal?** New storage is blocked and the student can delete stored data.
13. **How are identities protected?** Analytics use stable pseudonymous identifiers and identity reveal is audited.
14. **What is RBAC?** Permissions are enforced for student, counselor, and admin roles.
15. **How are false positives handled?** A counselor reviews the indicator before any support decision.
16. **How are false negatives handled?** The system is supplementary; students retain access to support resources.
17. **What triggers the safety message?** A positive PHQ-9 item 9 or a severe total.
18. **Does the system contact students automatically?** No; it only displays support information and creates a counselor alert.
19. **Can the model generalise to another university?** Not without approved data, calibration, fairness checks, and external validation.
20. **How can it scale?** PostgreSQL, stateless API workers, queued model inference, and monitored model versions.
21. **What is the main limitation?** Synthetic labels are not ground truth.
22. **Why PostgreSQL?** It supports transactions, access controls, and institutional hosting.
23. **Why FastAPI?** It provides typed validation and documented HTTP endpoints.
24. **What future work is planned?** Longitudinal approved data, calibration, fairness monitoring, and multilingual access.
25. **What must be verified before deployment?** Ethics approval, retention policy, support contacts, security review, and real-world validation.
