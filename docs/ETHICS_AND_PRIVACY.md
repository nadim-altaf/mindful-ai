# Ethics and privacy

This project is a decision-support prototype, not a clinical service. It uses synthetic development data only and requires institutional ethics approval before any real deployment.

- Consent is versioned, explicit, withdrawable, and required before survey, lifestyle, or prediction storage.
- Students can request hard deletion of their stored records.
- Analytics use pseudonymous identifiers; identity reveal requires a logged reason.
- Passwords are bcrypt-hashed, access is role-restricted, and individual views are audit logged.
- Safety rules display supportive campus/helpline information and create a counselor alert; they never contact a student automatically.
- Retention is disabled unless an institution configures a positive retention period.
- Fairness reports are descriptive synthetic-data checks, not evidence of equitable real-world performance.

## Student data deletion

The web privacy choices page links to the Privacy dashboard in Focus mode.
Android provides the same action in Profile under Privacy & Consent. Both ask
for confirmation before requesting deletion. This removes stored wellbeing and
planning records and consent records while retaining the login account and
basic identity. Deletion audit records and revoked counselor assignment history
may be retained for accountability. Optional consent is off after deletion.

The clients clear local session and relevant data after server confirmation.
A network interruption can leave the server outcome unknown. Retry when
connected and review any local cleanup warning on Android. Android system
Usage Access remains under the user's control in system settings.

The web questionnaire groups use native labeled radio controls with keyboard
navigation. Assessment-only consent permits saving the questionnaire without
submitting lifestyle details or requesting a prediction. Results distinguish
the saved questionnaire from any new model output.

## Voluntary support information

Students can open Human support in the web navigation or Android Profile. The English and Spanish text offers general options for contacting a trusted person or campus support directly. Opening it does not send a request, share check-ins, create a case, or contact a counselor. Students decide what to share. For immediate danger, the page advises contacting local emergency services.

Language selection applies to this support information only. The text is not a validated clinical translation or a substitute for locally reviewed support information. Verify translations, local resources, keyboard navigation and screen-reader behavior before deployment.
