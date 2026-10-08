# Final pre-submission checklist

- [ ] Run `python -m pytest backend\tests ml\tests -q`.
- [ ] Run `cd frontend; npm run build`.
- [ ] Generate and inspect `ml/artifacts/metrics.json`.
- [ ] Confirm all model artifacts and confusion matrices are present.
- [ ] Copy `.env.example` to `.env` and replace every placeholder.
- [ ] Confirm no real student data, passwords, tokens, or production secrets are committed.
- [ ] Run the Docker migration and seed procedure from the README.
- [ ] Test student consent, withdrawal, deletion, and safety message.
- [ ] Test counselor filters, SHAP factors, case note, review status, and audit event.
- [ ] Test admin users, aggregate statistics, and audit log.
- [ ] Verify the demo script on a clean browser session.
- [ ] Finalize the academic report PDF and check headings, tables, references, and appendices.
- [ ] Finalize the 12-slide presentation.
- [ ] Rehearse the ten-minute demonstration.
- [ ] Review the private GitHub repository permissions and `.gitignore`.
- [ ] Submit code, report, PPT, demo materials, GitHub repository link, and PDF report.
