# Backend Integration Test Report

Date: 2026-11-03

| Area | Evidence | Status |
|---|---|---|
| Authentication and role restrictions | Backend suite | AUTOMATED TESTED |
| Consent enforcement | Backend suite | AUTOMATED TESTED |
| Assessment and prediction workflow | Backend/ML suites | AUTOMATED TESTED |
| Intelligence endpoint | Focused and full regression tests | AUTOMATED TESTED |
| Device aggregate validation | API tests | AUTOMATED TESTED |
| Journal, planner, focus, goals | API tests | AUTOMATED TESTED |
| Crisis safety responses | Crisis phrase regression tests | AUTOMATED TESTED |
| Complete student data deletion | Deletion regression test | AUTOMATED TESTED |
| Raw journal/device privacy boundary | Contract/source tests | PARTIALLY VERIFIED |
| Backup/restore deletion guarantees | No backup harness available | NOT TESTED |

Latest executed backend/ML result: 39 passed. Re-run the complete backend
command after any backend change:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests ml\tests -q
```
