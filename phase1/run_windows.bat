@echo off
if not exist .venv (
  py -3 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Add your OPENAI_API_KEY to .env, then press any key to start the app.
pause
uvicorn app:app --reload
