# Likely viva questions and model answers

1. **Why use Logistic Regression?** It is an interpretable baseline for multiclass tabular data and provides calibrated probability-like outputs for comparison.
2. **Why Random Forest?** It captures nonlinear feature interactions and is robust on mixed tabular features.
3. **Why XGBoost?** It is a strong gradient-boosted-tree baseline for structured data, although the saved comparison selected Logistic Regression for these synthetic runs.
4. **Why SMOTE?** It creates minority training examples so macro recall is not dominated by the largest class; it is applied only inside training folds.
5. **Why does recall matter?** Missing a student who may benefit from support can be more harmful than sending a case for additional human review.
6. **What is SHAP?** SHAP attributes a prediction to input features, giving counselors a ranked explanation rather than an unexplained label.
7. **Why synthetic data?** It allows pipeline development without exposing real student information; it cannot establish real-world validity.
8. **What is consent used for?** No survey, lifestyle, or prediction record is stored until the student actively consents.
9. **What happens after withdrawal?** New storage is blocked, and the student can use the deletion endpoint to remove stored personal records.
10. **How are IDs protected?** Analytics expose deterministic pseudonyms derived from a server-side salt, not database identifiers.
11. **How are false positives handled?** They are routed to counselor review and are never treated as an automatic intervention decision.
12. **How are false negatives handled?** The UI provides support messaging and the project treats recall and human review as safeguards, but no model can eliminate missed cases.
13. **Why is this not a clinical tool?** The data and labels are synthetic, the model is not clinically validated, and only qualified professionals can interpret student wellbeing.
14. **How is password security implemented?** Passwords are bcrypt-hashed and never stored in plaintext.
15. **How does JWT expiry work?** Tokens contain an expiration timestamp controlled by `ACCESS_TOKEN_EXPIRE_MINUTES`.
16. **How are roles enforced?** FastAPI dependencies verify the authenticated database user role for counselor and admin routes.
17. **What is audited?** Every counselor/admin individual-record view writes actor, action, target, and timestamp.
18. **Can the system scale?** PostgreSQL, stateless JWT requests, container deployment, and separated ML artifacts provide a starting point; load testing remains to be verified.
19. **What are the main limitations?** Synthetic labels, no external validation, possible sampling and measurement bias, and limited longitudinal context.
20. **What is the next research step?** Obtain ethics approval, collect minimized institution-approved data, assess calibration/fairness, and validate with counselors.
