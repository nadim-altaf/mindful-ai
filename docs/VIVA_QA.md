# Viva questions and model answers

1. **Why explore machine learning?** To study model-building methods on synthetic data; the current artifacts are blocked from making student-specific claims.
2. **Why is the tool not a clinical service?** Synthetic, rule-derived labels are not clinical ground truth. The current legacy artifacts also have unknown provenance, so individualized outputs are disabled.
3. **Why Logistic Regression?** It is a transparent, strong tabular baseline.
4. **Why Random Forest?** It captures non-linear interactions and is robust on mixed features.
5. **Why XGBoost?** It is an effective gradient-boosted model for structured data.
6. **Why SVM?** It provides a useful margin-based comparison.
7. **Why SMOTE?** It reduces training bias when risk classes are uneven; it is applied only inside training.
8. **Why does recall matter?** Missing a student who may benefit from support can be more harmful than a review-worthy false alert.
9. **What is SHAP?** A feature-attribution method that explains each model output.
10. **Why synthetic data?** It enables development without exposing real student records.
11. **What is consent gating?** Survey and lifestyle records require active purpose-specific consent. Individual model outputs are additionally blocked unless provenance and governance approval are verified.
12. **What happens after withdrawal?** New storage is blocked and the student can delete stored data.
13. **How are identities protected?** Analytics use stable pseudonymous identifiers and identity reveal is audited.
14. **What is RBAC?** Permissions are enforced for student, counselor, and admin roles.
15. **How are false positives handled?** No student-specific model outputs are currently available. Any future approved output would require qualified human review; it must not drive an automated decision.
16. **How are false negatives handled?** The app is not a risk detector. Students can access support resources independently of model output.
17. **What triggers the supportive message?** The web check-in shows a support message from the user's own response; this is not a model prediction or diagnosis.
18. **Does the system contact students automatically?** No. There is no automatic model-based outreach or app blocking.
19. **Can a synthetic model generalize to another university?** No such claim is supported; synthetic metrics only describe fit to generated rules.
20. **How can it scale?** PostgreSQL, stateless API workers, queued model inference, and monitored model versions.
21. **What is the main model limitation?** The bundled artifacts have unknown training provenance and are disabled for individualized use.
22. **Why PostgreSQL?** It supports transactions, access controls, and institutional hosting.
23. **Why FastAPI?** It provides typed validation and documented HTTP endpoints.
24. **What future work is planned?** Longitudinal approved data, calibration, fairness monitoring, and multilingual access.
25. **What must be verified before deployment?** Ethics approval, retention policy, support contacts, security review, and real-world validation.
