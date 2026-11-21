@echo off
setlocal

set "ROOT=%~dp0"
set "PYTHON=%ROOT%.venv\Scripts\python.exe"

echo Mindful Campus backend startup
echo Project: %ROOT%

if not exist "%PYTHON%" (
    echo ERROR: Python environment not found at "%PYTHON%".
    echo Create the environment with Python 3.14.3, then install:
    echo "%PYTHON%" -m pip install -r "%ROOT%backend\requirements.txt"
    exit /b 1
)

if not exist "%ROOT%.env" (
    echo WARNING: .env was not found. Development defaults will be used.
    echo For explicit configuration, copy .env.example to .env.
)

echo Checking Python dependencies and configuration...
"%PYTHON%" -c "from backend.app.config import get_settings; get_settings(); import fastapi, sqlalchemy, ml.predict; print('Configuration and imports: OK')"
if errorlevel 1 (
    echo ERROR: Configuration or dependency check failed.
    echo Check .env values and install backend\requirements.txt with the exact Python executable above.
    exit /b 1
)

if not exist "%ROOT%ml\artifacts\stress_risk.joblib" (
    echo ERROR: Trained ML artifacts are missing.
    echo Run:
    echo "%PYTHON%" -m ml.generate_synthetic_data --output "%ROOT%ml\data\students.csv" --rows 3000 --seed 42
    echo "%PYTHON%" -m ml.train --data "%ROOT%ml\data\students.csv" --artifacts "%ROOT%ml\artifacts"
    exit /b 1
)
if not exist "%ROOT%ml\artifacts\anxiety_risk.joblib" (
    echo ERROR: Trained ML artifacts are incomplete: anxiety_risk.joblib is missing.
    exit /b 1
)
if not exist "%ROOT%ml\artifacts\depression_risk.joblib" (
    echo ERROR: Trained ML artifacts are incomplete: depression_risk.joblib is missing.
    exit /b 1
)

echo Applying Alembic migrations without resetting existing data...
pushd "%ROOT%"
"%PYTHON%" -m alembic -c backend\alembic.ini upgrade head
if errorlevel 1 (
    popd
    echo ERROR: Database migration failed. No data was deleted or reset.
    echo Inspect the database configuration and migration history before retrying.
    exit /b 1
)
popd

echo Starting FastAPI at http://0.0.0.0:8080
echo Swagger UI: http://192.168.31.87:8080/docs
pushd "%ROOT%"
"%PYTHON%" -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8080
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
