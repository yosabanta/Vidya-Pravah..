# VidyaPravah FastAPI Backend (In-Memory Repository Stage)

Complete Python **FastAPI** backend implementing VidyaPravah's 8-role RBAC authentication, core institutional workflows, and frontend integration using an **isolated temporary in-memory repository layer**.

> [!IMPORTANT]
> **In-Memory Stage Only (No Database Connected)**
> - All institutional data starts **100% empty** on startup (no demo users, no dummy complaints, no hardcoded credentials).
> - Data exists only in process memory and resets when the server restarts.
> - Repositories under `app/repositories/` abstract document operations behind `AbstractCollectionRepository` (`app/repositories/base.py`) so MongoDB / PyMongo can replace `InMemoryCollectionRepository` in a future database phase without rewriting routers or service business logic.

---

## Folder Structure

```text
backend/
├── app/
│   ├── main.py                  # FastAPI entrypoint, CORS, /api/v1/health, /docs
│   ├── config.py                # Pydantic settings (.env)
│   ├── dependencies.py          # Bearer JWT extraction, blacklist check, require_roles
│   ├── core/                    # bcrypt, PyJWT, 8-role permissions, validators, rate limiting, errors
│   ├── repositories/            # Abstract contracts + thread-safe in-memory store
│   ├── models/                  # Domain document definitions
│   ├── schemas/                 # Pydantic v2 request/response schemas (no password/OTP hash leaks)
│   ├── services/                # Business logic and object-level isolation
│   └── routers/                 # /api/v1/* endpoints
├── tests/                       # Pytest + FastAPI TestClient suite
├── .env.example
└── requirements.txt
```

---

## Setup & Run (Windows PowerShell)

From the `backend/` folder:

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
Copy-Item .env.example .env
# Edit .env to set a strong custom JWT_SECRET

# 4. Run the FastAPI server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Swagger UI:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/api/v1/health
- **Integrated Frontend (if opened via FastAPI):** http://127.0.0.1:8000/ui/index.html
  *(Or serve `../frontend` via VS Code Live Server on `http://127.0.0.1:5500`; CORS is enabled.)*

---

## Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## First-Time Usage Notes

1. **No Demo Accounts:** When the server starts, `users` is empty (`GET /api/v1/auth/status` returns `{"admin_exists": false}`).
2. **Initial Admin Bootstrap:** On `pages/auth/login.html`, click **"First-Time Institutional Admin Setup"** (or call `POST /api/v1/auth/bootstrap-admin`) to create the first `ADMIN`. Once created, that bootstrap endpoint locks permanently (`403 Forbidden`).
3. **Provisioning Other Roles:** Sign in as `ADMIN` and create `WARDEN`, `HOSTEL_FACULTY`, `TEACHER`, `LAB_ASSISTANT`, `STAFF`, `GUARD`, or additional `ADMIN` accounts in **Admin > User Management** (`POST /api/v1/users/`).
4. **Student Registration:** Public signup (`POST /api/v1/auth/register`) creates `STUDENT` accounts only.
5. **External Services:** Attendance face recognition metadata assumes browser-side processing (no raw camera images or biometric vectors are sent to or stored in the backend). Help-a-Friend uses `MockOTPProvider` (`EXPOSE_MOCK_OTP=true` only in development).
