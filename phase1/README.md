# RVITM Campus Intelligence Assistant

A student/faculty-facing campus facilities portal and AI chatbot for RV Institute of Technology and Management (RVITM). Built for the BCS515B customized-domain chatbot project.

## Features

- Python FastAPI backend; HTML/CSS/JavaScript frontend.
- Gemini API integration with a dedicated persona, domain knowledge, scope control and honesty/safety rules.
- Editable `knowledge.md` loaded at runtime (not hard-coded into application code).
- Multi-turn conversation memory per browser session, plus SQLite chat logs and latency.
- Facility directory and admin CRUD for classrooms, laboratories, seminar halls, conference rooms, auditorium and other facilities.
- Admin CSV/XLSX import and CSV export.
- Facility status management: Available, Occupied, Maintenance.
- Booking requests with unique Booking IDs, overlap checks, admin approval/rejection and user booking history.
- In-app notifications and optional institutional email notifications.
- `.env` configuration; API key is never sent to the browser.
- Test script and sample test set.

## Important: demo data is not verified campus data

The seeded facilities are clearly marked `DEMO`. Replace them with verified RVITM information before presenting the system as a source of real room capacities, room names, equipment or availability. No actual RVITM room numbers, capacities, schedules or contact details have been assumed.

## Requirements

- Python 3.10 or later
- A Google AI Studio API key for Gemini chat (the rest of the portal works without it)
- Optional SMTP credentials for institutional email delivery

## Windows setup (VS Code)

1. Extract the ZIP and open the `RVITM_Campus_Intelligence_Assistant` folder in VS Code.
2. Open Terminal > New Terminal.
3. Create and activate a virtual environment:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again.

4. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env` and add a Google AI Studio API key to `GEMINI_API_KEY`. Keep this key private. The default model is `gemini-2.5-flash`; change `GEMINI_MODEL` only to a model enabled for your API key.

   ```powershell
   Copy-Item .env.example .env
   ```

   If `.env` already exists, edit it instead of copying over it, so your API key and other settings are preserved.

6. Start the app:

   ```powershell
   uvicorn app:app --reload
   ```

7. Open http://127.0.0.1:8000 and confirm the backend reports Gemini as configured at http://127.0.0.1:8000/api/health.

8. Sign in and send a short test message in the campus assistant. If the server reports an authentication error, create/copy a Gemini API key from Google AI Studio and replace only the `GEMINI_API_KEY` value in `.env`. If it reports a model-not-found error, select a model available to that key in `GEMINI_MODEL`.

## Demo accounts

These accounts are created on first run for local evaluation. Change passwords and replace demo emails before any real deployment.

| Role | Username | Password | Email |
|---|---|---|---|
| Admin | `admin` | `Admin@12345` | `admin@example.invalid` |
| Faculty | `faculty` | `Faculty@12345` | `faculty@example.invalid` |
| Student | `student` | `Student@12345` | `student@example.invalid` |

The `.invalid` email domain is intentionally non-deliverable. Email notifications are recorded in-app; actual email delivery requires valid institutional SMTP settings and valid institutional email addresses in the `users` table.

## Admin workflow

- Sign in as `admin`.
- Open Admin panel to add/edit/delete facilities.
- Import facilities from `.xlsx` or `.csv`. Required columns: `name`, `category`. Optional columns: `building`, `room`, `capacity`, `equipment`, `status`, `description`.
- Export facility records to CSV.
- Review pending bookings and approve/reject them.
