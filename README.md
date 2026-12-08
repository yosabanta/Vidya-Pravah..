# VidyaPravah

**Centralized Campus Operations, Hostel Gatepass Verification, Biometric Attendance, and Placement Readiness Platform**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MongoDB Atlas](https://img.shields.io/badge/MongoDB-Atlas-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/atlas)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Frontend](https://img.shields.io/badge/Frontend-HTML5%20%7C%20CSS3%20%7C%20Vanilla%20JS-F7DF1E?logo=javascript&logoColor=black)](frontend/index.html)
[![QR](https://img.shields.io/badge/QR-Segno%20%2B%20jsQR-11111F)](backend/app/core/qr.py)
[![Biometrics](https://img.shields.io/badge/Biometrics-face--api.js%20%2B%20AES--256--GCM-FF2E97)](frontend/js/biometric.js)

VidyaPravah unifies daily institutional operations across **eight strictly enforced user roles** into a single full-stack web platform backed by **FastAPI** and **MongoDB Atlas**. Built with zero external frontend UI frameworks and a cleanly layered repository architecture, it handles hostel gatepasses with atomic single-use Segno QR verification, classroom attendance with rotating QRs and client-side face/blink verification, SLA-tracked complaints, campus notices, external study material links, Help-a-Friend peer OTP workflows, and deterministic placement readiness scoring.

---

## Table of Contents

- [About the Project](#about-the-project)
- [Key Features](#key-features)
- [Eight User Roles](#eight-user-roles)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Directory Structure](#project-directory-structure)
- [Database Design](#database-design)
- [Installation and Local Setup](#installation-and-local-setup)
- [Development Dummy Data](#development-dummy-data)
- [API Documentation](#api-documentation)
- [Security and Privacy](#security-and-privacy)
- [Testing and Verification](#testing-and-verification)
- [Deployment](#deployment)
- [Known Limitations and Future Improvements](#known-limitations-and-future-improvements)
- [Contribution Guidelines](#contribution-guidelines)
- [License](#license)
- [Author](#author)

---

## About the Project

### What VidyaPravah Is
VidyaPravah is an institutional campus operations and student readiness web application pairing an **80-screen responsive frontend** (`frontend/`) with a **FastAPI REST API** (`backend/`) persisted on **MongoDB Atlas**.

### Problem It Addresses
Campus workflows are frequently fragmented across paper hostel registers, manual attendance sheets, disconnected complaint emails, static spreadsheets for placement tracking, and ad-hoc messaging channels for notices. That fragmentation introduces:
- Reusable or forged paper/static hostel gatepasses.
- Proxy classroom attendance check-ins.
- Lack of SLA visibility and accountability for hostel and campus maintenance issues.
- Inconsistent student visibility into skill gaps relative to target job roles.

### Why a Centralized Role-Based Platform Helps
- **Single Source of Truth:** Users, hostel assignments (`H1`/`H2`), attendance records, gatepass scan audits, notices, and placement catalogs share one schema-validated MongoDB Atlas backend.
- **Object-Level Access Control:** Every endpoint enforces both role authorization (`require_roles(...)`) and resource/hostel ownership checks (e.g., Wardens see only their assigned hostel; Students see only their own gatepasses, complaints, and biometric status).
- **Zero-Seed Production Safety:** The production database (`vidyapravah`) initializes completely empty (`0` documents), using a one-time `POST /api/v1/auth/bootstrap-admin` flow before an Admin provisions institutional staff accounts.

---

## Key Features

### 1. Authentication & Role-Based Access Control
- **Implemented:** Public student self-registration (`STUDENT` role locked; role injection rejected with `422`), one-time institutional `ADMIN` bootstrap (`/api/v1/auth/bootstrap-admin`), multi-identifier login (email, roll number, registration number, or employee ID), JWT (`HS256`) authentication with unique `jti` claims, immediate token revocation on logout (`token_blacklist` TTL collection), and server-side RBAC across **eight roles**.

### 2. Student Management
- **Implemented:** Student profile viewing and self-editing (`POST`/`PATCH /api/v1/users/me` with mass-assignment protection so role/status cannot be altered), Hostel (`H1` / `H2`) vs. Day Scholar classification, academic metadata (department, semester, CGPA, skills, completed courses), and Admin account management (`active` / `inactive` status, role updates).

### 3. Admin Dashboard & Institutional Management
- **Implemented:** Control tower KPIs (`total_users`, `overdue_complaints`, `pending_gate_passes`, `active_placement_roles`, `active_attendance_sessions`), 8-role directory management, complaint assignment to Staff/Lab Assistant/Hostel Faculty, SLA policy configuration, placement catalog CRUD, notices/materials publishing, and a **sanitized cohort biometric status overview** (never exposing ciphertexts or vectors).

### 4. Hostel Management
- **Implemented:** Strict `H1` / `H2` hostel isolation enforced across `WARDEN` and `HOSTEL_FACULTY` accounts for both hostel-scoped complaints and gatepass reviews. Day Scholars are blocked from submitting hostel gatepasses.
- **Scope Note:** Real-time room occupancy inventory and bed-swapping workflows are intentionally excluded per [prd.md](prd.md).

### 5. Gatepass Management
- **Implemented:** Students submit gatepasses (`Day Out`, `Weekend`, `Medical`, `Home Leave`, `Emergency`) with departure/return timestamps and destination details. Hostel-matched `WARDEN` / `HOSTEL_FACULTY` or `ADMIN` can approve, reject, or immediately revoke passes.

### 6. QR-Based Gatepass Verification
- **Implemented:** Approved passes mint unpredictable opaque tokens stored only as a SHA-256 `token_hash`, truncated `token_preview`, and AES-256-GCM `token_ciphertext` in `qr_tokens`. Server-side **Segno** (`backend/app/core/qr.py`) renders crisp SVG/data-URI QRs. Guards scan via [qr-scanner.html](frontend/pages/guard/qr-scanner.html) (`jsQR` rear camera + `isVerifying` concurrency guard + manual fallback), backed by atomic `find_one_and_update_atomic` verification returning `VALID`, `USED`, `EXPIRED`, `REVOKED`, `NOT_APPROVED`, or `INVALID` alongside `guard_logs` audit records.
- **Verification Note:** End-to-end camera UI and atomic single-use redemption passed automated concurrency tests and headless browser manual-fallback tests; real optical camera scanning awaits physical webcam/mobile testing.

### 7. Attendance Management
- **Implemented:** `TEACHER`, `LAB_ASSISTANT`, and `ADMIN` create classroom/lab attendance sessions (`BIOMETRIC_AND_QR` or `QR_ONLY`, `allow_qr_fallback`, optional `assigned_to` Lab Assistant delegation), monitor check-ins live, mark authorized manual fallback attendance (`POST /api/v1/attendance/sessions/{session_id}/manual-mark`), close sessions, and download RFC-4180 CSV reports (`GET .../export.csv`) with spreadsheet formula sanitization (`_csv_safe`). Duplicate check-ins are blocked by unique index `uq_att_records_session_student`.

### 8. Rotating Attendance QR Codes
- **Implemented:** Active sessions generate short-lived rotating tokens (configurable `10–300` seconds TTL, default `30s`) rendered via Segno SVG (`GET /api/v1/attendance/sessions/{session_id}/qr`) and refreshed automatically or manually (`POST .../rotate-token`), invalidating prior tokens immediately. Students scan via [attendance-qr-scanner.html](frontend/pages/student/attendance-qr-scanner.html) or use manual token fallback.

### 9. Face Recognition-Based Attendance
- **Implemented:** Client-side `@vladmandic/face-api@1.7.14` ([biometric.js](frontend/js/biometric.js)) extracts 128-dimensional face descriptors locally using local `/ui/models/` weights (`tiny_face_detector`, `face_landmark_68_tiny`, `face_recognition`) with `webgl` -> `cpu` TensorFlow.js backend fallback. The server decrypts the student's enrolled AES-256-GCM centroid and validates Euclidean distance (`<= 0.55` default) before issuing a short-lived `VerifiedReceipt` (`vrf_...`) required for `BIOMETRIC_AND_QR` check-in.

### 10. Biometric Enrollment & Consent
- **Implemented:** Explicit informed consent (`POST /api/v1/attendance/biometric/consent`) is required prior to enrollment and can be withdrawn at any time. Enrollment (`POST /biometric/enroll`, `POST /biometric/re-enroll`) validates 3–10 (UI captures 3) single-face 128-D descriptors within consistent intra-sample distance (`<= 0.65`) and stores only an AES-256-GCM encrypted centroid bound via `student_id` AAD. Students can permanently purge their template via `DELETE /api/v1/attendance/biometric`. Raw photos and embeddings are never written to `localStorage`/`sessionStorage` or stored unencrypted.

### 11. Blink-Based Liveness Verification
- **Implemented:** Before face matching, the client requests a short-lived server challenge (`POST /api/v1/attendance/liveness/challenge`, 45s TTL). As landmarks are tracked, 68-point Eye Aspect Ratio (`EAR`) sequences are submitted to `POST /api/v1/attendance/liveness/verify`, which server-side validates chronological open -> blink (`<= 0.23`) -> reopen frames and atomically consumes challenges to block replay.
- **Verification & Security Limitation:** Verified via API tests and synthetic camera UI tests; physical human webcam blink detection requires real-camera hardware testing. As explicitly disclosed in the UI and API, landmark EAR detection is a lightweight liveness signal only and does **not** defeat replay attacks or hardware spoofing.

### 12. Complaints & Grievance Management
- **Implemented:** Students submit `Campus` or `Hostel` complaints across `Maintenance`, `Cleanliness`, `IT`, `Academic`, `Food`, and `General` categories with priority levels (`Low`, `Medium`, `High`, `Urgent`). Includes dynamic SLA overdue computation (`sla_policies`), role/hostel-scoped visibility, assignment to valid handlers (`ADMIN`, `WARDEN`, `HOSTEL_FACULTY`, `TEACHER`, `LAB_ASSISTANT`, `STAFF`), timeline history, status updates (`Assigned`, `In Progress`, `Resolved`, `Closed`), and student reopen workflow.

### 13. Notice Management
- **Implemented:** Authorized staff publish categorized notices (`Academic`, `Hostel`, `Placement`, `Events`, `Urgent`) with optional pinning, `target_roles` audience targeting, and optional `H1`/`H2` hostel filtering. Students and staff see only notices matching their role and hostel scope.

### 14. Study Materials & Resources
- **Implemented:** `TEACHER`, `LAB_ASSISTANT`, and `ADMIN` share external learning resource URLs (`http://`/`https://` validated; no binary file uploads) organized by `subject`, `semester`, `department`, and `resource_type` (`PDF`, `Slides`, `Notes`, `Video`, `Link`).

### 15. Help-a-Friend Proxy Request System
- **Implemented:** Students create peer assistance requests (`Parcel`, `Gate Pass Assistance`, `Books`, `Medical`, `Other`) backed by `MockOTPProvider` (`backend/app/services/help_service.py`) storing SHA-256 `otp_hash`, 10-minute expiration, and 3-attempt lockout.
- **Prototype Constraint:** Simulated OTP only (`EXPOSE_MOCK_OTP` reveals preview solely in `development`); no external SMS gateway is integrated.

### 16. Placement Management
- **Implemented:** `ADMIN` manages the `skills` taxonomy, recommended learning `courses` (with external URLs), and target `placement_roles` with weighted required skills and `min_cgpa`. Students update self-reported skills, completed courses, and CGPA, and compute deterministic readiness via `(matched_weight / total_weight) * 100` (CGPA evaluated separately as an eligibility flag).
- **Scope Note:** Application submission tracking (`placement_applications`) is not part of the implemented data model; the module focuses on skill-gap and readiness analysis.

### 17. Notifications & Activity Logs
- **Implemented:** Event-driven in-app notifications (`gate_passes`, `complaints`, `attendance`) and personal audit trails (`GET /api/v1/dashboards/notifications`, `POST .../notifications/read-all`, `GET /api/v1/dashboards/activity`).

---

## Eight User Roles

VidyaPravah enforces **exact 8-role RBAC** in [`backend/app/core/permissions.py`](backend/app/core/permissions.py) with no additional roles:

| Role | Responsibilities & Implemented Permissions |
|---|---|
| `STUDENT` | Registers publicly, submits hostel gatepasses (Hostelers only) and displays Segno QRs, checks into attendance (QR + optional consented face/blink verification), files/reopens complaints, creates/verifies Help-a-Friend mock OTP requests, views targeted notices & study materials, manages biometric consent/deletion, and tracks placement readiness. |
| `ADMIN` | One-time institutional bootstrap, provisions & updates accounts across all 8 roles, views global complaints and configures category SLA hours, manages placement roles/skills/courses, views sanitized cohort biometric status overview, accesses all dashboards, and performs fallback gatepass/attendance operations. |
| `WARDEN` | Strictly scoped to assigned hostel (`H1` or `H2`); reviews/approves/rejects/revokes student gatepasses in their hostel, views hostel complaints and guard logs for their hostel, and publishes notices. |
| `HOSTEL_FACULTY` | Strictly scoped to assigned hostel (`H1` or `H2`); handles assigned hostel complaints/requests, reviews/decides hostel gatepasses, inspects hostel guard logs, and publishes notices. |
| `TEACHER` | Creates and closes classroom attendance sessions (`BIOMETRIC_AND_QR` or `QR_ONLY`), displays/rotates Segno session QRs, optionally delegates sessions to a `LAB_ASSISTANT`, marks manual attendance fallbacks, exports CSV attendance reports, publishes notices and external study materials, and updates assigned complaints. |
| `LAB_ASSISTANT` | Views and runs assigned/created laboratory attendance sessions (including rotating QR display, live monitoring, manual marking, and CSV export), handles assigned academic/lab complaints, and publishes notices and study materials. |
| `STAFF` | Views and updates operational/maintenance/IT complaints assigned to them (transitioning statuses and recording resolution notes) and publishes notices. |
| `GUARD` | Operates the gatepass QR scanner (`jsQR` + manual token fallback), verifies gatepass tokens atomically via `POST /api/v1/gatepasses/verify`, and inspects verification audit logs (`guard_logs`). Cannot browse student gatepass lists or complaints. |

---

## Technology Stack

### Frontend
- **HTML5 & CSS3:** 80 static HTML pages with 5 modular stylesheets (`tokens.css`, `global.css`, `layout.css`, `components.css`, `responsive.css`) implementing the **Midnight Current** theme (`Inter` + `JetBrains Mono`, Google Material Symbols Outlined).
- **Vanilla JavaScript:** 13 client modules handling API calls, routing, role shell navigation, UI components, and domain state without frontend build steps or third-party UI frameworks.
- **`@vladmandic/face-api` (`1.7.14`):** Client-side neural face detection (`TinyFaceDetector`), 68-point facial landmarks (`FaceLandmark68TinyNet`), and 128-D face recognition embeddings (`FaceRecognitionNet`).
- **`jsQR` (`1.4.0`) & `qrcode-generator` (`1.4.4` fallback):** Client-side camera QR decoding (`getUserMedia` + canvas) with SVG QR fallback rendering.

### Backend
- **Python (`3.11+`):** Tested on Python `3.14.0` in `backend/.venv`.
- **FastAPI (`>=0.115.0`) & Uvicorn (`>=0.32.0`):** Async ASGI REST API (`/api/v1/*`), Swagger/OpenAPI (`/docs`, `/redoc`), and static `/ui` mounting.
- **Pydantic v2 (`>=2.9.0`) & `pydantic-settings` (`>=2.6.0`):** Strict request validation (`extra="forbid"`), email validation, and environment configuration.
- **PyMongo (`>=4.10.0`), `dnspython` (`>=2.7.0`), `certifi`:** Official MongoDB Atlas SRV/TLS synchronous driver and atomic updates.
- **PyJWT (`>=2.9.0`), `bcrypt` (`>=4.2.0`), `cryptography` (`>=43.0.0`):** Signed `HS256` JWTs, salted password hashing (`rounds=12`), and AES-256-GCM authenticated encryption.
- **Segno (`>=1.6.1`):** Pure-Python server-side SVG and data-URI QR code generation.
- **Pytest (`>=8.3.0`) & `httpx` (`>=0.27.0`):** Automated integration and security test suite.

### Database
- **MongoDB Atlas:** Cloud-hosted document store with strict isolation between `vidyapravah` (production) and `vidyapravah_dev` (development).

---

## System Architecture

### High-Level Architecture

```mermaid
flowchart TB
    Browser["Browser Client (80 HTML Screens, Vanilla JS, face-api.js, jsQR)"]
    Camera["Browser MediaDevices Camera Stream (In-Memory Frames Only)"]
    Models["Static Face Models (/ui/models + CDN Fallback)"]
    FastAPI["FastAPI Backend (/api/v1/* + /ui StaticFiles + /docs)"]
    Security["Security Layer (PyJWT + bcrypt + AES-256-GCM + Sliding Rate Limiter)"]
    QR["Segno QR SVG Engine"]
    Repos["RepositoryRegistry (MongoCollectionRepository + TokenBlacklist)"]
    Atlas[("MongoDB Atlas (vidyapravah / vidyapravah_dev)")]

    Camera -->|Video Frames| Browser
    Models -->|TF.js Weights| Browser
    Browser <-->|HTTPS / REST JSON + Bearer JWT| FastAPI
    FastAPI --> Security
    FastAPI --> QR
    FastAPI --> Repos
    Repos <-->|PyMongo TLS + Atomic Ops| Atlas
```

### Flow 1: Gatepass Request, Warden Approval, Segno QR & Guard Verification

```mermaid
sequenceDiagram
    actor Student
    actor Warden
    actor Guard
    participant API as FastAPI Backend
    participant DB as MongoDB Atlas

    Student->>API: POST /api/v1/gatepasses/ (Bearer JWT)
    API->>DB: Insert gate_passes (status="Pending", hostel="H1/H2")
    API-->>Student: 201 Created GatePassResponse

    Warden->>API: POST /api/v1/gatepasses/{id}/decide (decision="Approved")
    API->>API: Enforce Warden hostel == GatePass hostel
    API->>API: Generate opaque token + SHA-256 hash + AES-256-GCM ciphertext
    API->>DB: Insert qr_tokens (status="Active") & update gate_passes
    API-->>Warden: Approved GatePassResponse

    Student->>API: GET /api/v1/gatepasses/{id}/qr
    API->>API: Decrypt token ciphertext & render SVG via Segno
    API-->>Student: Segno qr_svg & qr_data_uri

    Guard->>API: POST /api/v1/gatepasses/verify (token)
    API->>API: Compute SHA-256(token) & rate-limit check
    API->>DB: Atomic find_one_and_update (status="Active" -> "Used")
    API->>DB: Insert guard_logs audit record
    API-->>Guard: VALID (first scan) / USED / EXPIRED / REVOKED / INVALID
```

### Flow 2: Attendance Session, Rotating QR & Student Check-In

```mermaid
sequenceDiagram
    actor Teacher
    actor Student
    participant API as FastAPI Backend
    participant DB as MongoDB Atlas

    Teacher->>API: POST /api/v1/attendance/sessions
    API->>DB: Insert attendance_sessions (Active) + short-lived attendance_tokens
    Teacher->>API: GET /api/v1/attendance/sessions/{id}/qr
    API-->>Teacher: Segno SVG + token + TTL countdown (rotates via rotate-token)

    Student->>API: POST /api/v1/attendance/validate-token (scanned token)
    API->>DB: Lookup hashed active token & session mode
    API-->>Student: session_id, attendance_mode, allow_qr_fallback

    alt Mode is QR_ONLY or fallback permitted without consent
        Student->>API: POST /api/v1/attendance/check-in (token)
    else Mode is BIOMETRIC_AND_QR & student enrolled
        Note over Student,API: Completes blink liveness + face match for verification_receipt_id
        Student->>API: POST /api/v1/attendance/check-in (token + receipt)
    end
    API->>DB: Insert attendance_records (unique session_id + student_id)
    API-->>Student: 201 AttendanceRecordResponse (Present)
```

### Flow 3: Biometric Enrollment, Blink Liveness & Face Verification

```mermaid
sequenceDiagram
    actor Student
    participant Browser as Browser (face-api.js)
    participant API as FastAPI Backend
    participant DB as MongoDB Atlas

    Student->>API: POST /api/v1/attendance/biometric/consent (consent_given=true)
    API->>DB: Save consent version & timestamp in biometric_enrollments
    Student->>Browser: Capture 3 clear single-face frames (raw images stay in RAM)
    Browser->>API: POST /api/v1/attendance/biometric/enroll (3 x 128-D vectors)
    API->>API: Validate dimensions/intra-distance -> average centroid -> AES-256-GCM(AAD=student_id)
    API->>DB: Store encrypted_embedding ciphertext only

    Student->>API: POST /api/v1/attendance/liveness/challenge
    API->>DB: Insert short-lived challenge (Pending, 45s TTL)
    Browser->>API: POST /api/v1/attendance/liveness/verify (challenge_id + EAR sequence)
    API->>API: Validate open -> blink(<=0.23) -> reopen -> atomic LivenessPassed
    Browser->>API: POST /api/v1/attendance/biometric/verify (challenge_id + 128-D live vector)
    API->>API: Consume LivenessPassed -> decrypt template -> Euclidean distance <= 0.55
    API->>DB: Mint VerifiedReceipt (vrf_..., 60s TTL)
    API-->>Browser: verified=true + verification_receipt_id
```

---

## Project Directory Structure

```text
PromptWar/
├── .gitignore                                   # Excludes .env, DEV_CREDENTIALS.md, .venv/, frontend/models/, caches, logs
├── prd.md                                       # Product Requirements Document
├── README.md                                    # Project documentation
├── Design Preference/                           # Design specification assets
├── backend/
│   ├── .env.example                             # Environment template (placeholders only)
│   ├── README.md                                # Backend overview & architecture notes
│   ├── requirements.txt                         # Pinned Python minimum dependencies
│   ├── app/
│   │   ├── main.py                              # FastAPI app factory, CORS, /api/v1/health, /docs, /ui mount, / redirect
│   │   ├── config.py                            # Settings loader + separate BIOMETRIC_ENCRYPTION_KEY validator
│   │   ├── dependencies.py                      # Bearer JWT guard, blacklist check, require_roles()
│   │   ├── core/
│   │   │   ├── biometrics.py                    # AES-256-GCM encryption, L2 distance, centroid, EAR blink check
│   │   │   ├── exceptions.py                    # AppError hierarchy & JSON handlers
│   │   │   ├── permissions.py                   # Exact 8-role enum & capability sets
│   │   │   ├── qr.py                            # Segno SVG & data-URI QR generator
│   │   │   ├── rate_limit.py                    # Thread-safe in-memory sliding-window rate limiter
│   │   │   ├── security.py                      # bcrypt hashing, PyJWT HS256, SHA-256 token digests
│   │   │   └── validators.py                    # Input & HTTP(S) URL validators
│   │   ├── db/
│   │   │   ├── mongo.py                         # Thread-safe MongoConnectionManager + startup ping
│   │   │   └── indexes.py                       # Idempotent unique, compound, partial, and TTL indexes
│   │   ├── models/                              # TypedDict domain schemas (8 modules)
│   │   ├── repositories/                        # Abstract contracts, MongoCollectionRepository, Registry
│   │   ├── routers/                             # FastAPI routers (auth, users, complaints, gatepasses, placement, attendance, notices, materials, help_a_friend, dashboards)
│   │   ├── schemas/                             # Pydantic v2 request/response schemas (9 modules)
│   │   └── services/                            # Business rules & object-level RBAC services (12 modules)
│   ├── scripts/
│   │   ├── download_face_models.py              # Downloads minimal face-api.js weights into frontend/models/
│   │   ├── seed_dev_data.py                     # Safe, idempotent dev seeder (vidyapravah_dev only)
│   │   └── clear_dev_data.py                    # Safe cleanup script for seeded dev records
│   └── tests/
│       ├── conftest.py                          # Isolated pytest DB (vidyapravah_pytest_isolated) + teardown drop
│       ├── test_attendance.py                   # Biometric encryption, liveness, QR & fallback tests
│       ├── test_auth.py                         # Bootstrap, registration lock, JWT revocation, DB failure tests
│       ├── test_complaints.py                   # Complaint lifecycle, hostel isolation, SLA policy tests
│       ├── test_gatepasses.py                   # Segno QR, revocation, expiry & 4-thread concurrent redemption
│       ├── test_help.py                         # Mock OTP validation & max-attempt lockout tests
│       ├── test_notices.py                      # Role/hostel audience filtering & external URL checks
│       ├── test_placement.py                    # Weighted readiness & CGPA separation tests
│       └── test_users.py                        # 8-role provisioning & mass-assignment protection tests
└── frontend/
    ├── index.html                               # Public landing screen
    ├── css/                                     # tokens.css, global.css, layout.css, components.css, responsive.css
    ├── js/
    │   ├── api.js                               # Fetch client, auto-origin resolution, Bearer token, 401 handling
    │   ├── app.js                               # App initialization helpers
    │   ├── auth.js                              # Session & 8-role routing helpers
    │   ├── biometric.js                         # face-api.js local/CDN loader, TF backend init, EAR & vector helpers
    │   ├── components.js                        # Shared UI widgets, renderServerQR(), status badges, modals
    │   ├── navigation.js                        # Sidebar & responsive mobile drawer across authenticated screens
    │   ├── router.js                            # Client-side path/query utilities
    │   ├── storage.js                           # Transient session state (purges legacy biometric keys)
    │   └── modules/                             # attendance.js, campus.js, complaints.js, gatepasses.js, placement.js
    ├── models/                                  # Gitignored @vladmandic/face-api weights (6 files, ~6.43 MB)
    └── pages/                                   # 79 role-specific & auth HTML screens (admin, auth, guard, hostel-faculty, lab-assistant, staff, student, teacher, warden)
```

---

## Database Design

VidyaPravah persists all application state in **MongoDB Atlas** via PyMongo (`MongoConnectionManager` in `backend/app/db/mongo.py`).

### Environment Separation
- **`vidyapravah`:** Production database (starts completely empty; protected against development seeders and test fixtures).
- **`vidyapravah_dev`:** Isolated development database populated strictly by `backend/scripts/seed_dev_data.py --confirm`.
- **`vidyapravah_pytest_isolated`:** Ephemeral test database created and dropped automatically by `backend/tests/conftest.py`.

### Collections, Key Relationships & Indexes (`backend/app/db/indexes.py`)

| Collection | Purpose & Key Relationships | Critical Indexes |
|---|---|---|
| `users` | All 8 roles; student `skills`, `completed_courses`, `hostel`, `cgpa` | `uq_users_id`, `uq_users_email`, `uq_users_roll_number_partial` (partial filter on string), `idx_users_role`, `idx_users_hostel`, `idx_users_status` |
| `gate_passes` | Student pass requests (`student_id` -> `users.id`, `decided_by` -> `users.id`, `qr_token_id`) | `uq_gate_passes_id`, `idx_gate_passes_student_id`, `idx_gate_passes_hostel`, `idx_gate_passes_status`, `idx_gate_passes_created_at` |
| `qr_tokens` | Single-use hashed gatepass tokens (`gate_pass_id`, `student_id`) + AES-256-GCM display ciphertext | `uq_qr_tokens_id`, `uq_qr_tokens_token_hash`, `idx_qr_tokens_gate_pass_id`, `idx_qr_tokens_status` |
| `guard_logs` | Gate verification scan history (`gate_pass_id`, `guard_id`, `hostel`) | `uq_guard_logs_id`, `idx_guard_logs_gate_pass_id`, `idx_guard_logs_hostel`, `idx_guard_logs_timestamp` |
| `attendance_sessions` | Classroom/lab sessions (`created_by`, optional `assigned_to` Lab Assistant) | `uq_att_sessions_id`, `idx_att_sessions_created_by`, `idx_att_sessions_assigned_to`, `idx_att_sessions_status` |
| `attendance_tokens` | Short-lived hashed & encrypted session tokens (`session_id`, `active`) | `uq_att_tokens_id`, `uq_att_tokens_token_hash`, `idx_att_tokens_session_active` |
| `attendance_records` | Student check-in entries (`session_id` + `student_id`) | `uq_att_records_id`, **`uq_att_records_session_student`** (unique compound preventing duplicate check-ins), `idx_att_records_student_id` |
| `biometric_enrollments` | Consent metadata & AES-256-GCM encrypted centroid (`student_id`) — never plaintext vectors | `uq_biometric_id`, **`uq_biometric_student_id`**, `idx_biometric_status` |
| `liveness_challenges` | Short-lived blink challenges & `VerifiedReceipt` records (`student_id`) | `uq_liveness_id`, `idx_liveness_student_status`, **`ttl_liveness_expires_at`** (`expireAfterSeconds=0`) |
| `complaints` | Student tickets (`created_by`, `assigned_to`, `hostel`, SLA deadline) | `uq_complaints_id`, `idx_complaints_created_by`, `idx_complaints_assigned_to`, `idx_complaints_scope_hostel`, `idx_complaints_status`, `idx_complaints_created_at` |
| `sla_policies` | Admin-configured SLA resolution hours by category | `uq_sla_category` |
| `notices` | Audience-filtered institutional notices (`created_by`, `hostel`) | `uq_notices_id`, `idx_notices_created_by`, `idx_notices_hostel`, `idx_notices_created_at` |
| `materials` | Subject/semester external study links (`created_by`) | `uq_materials_id`, `idx_materials_subject`, `idx_materials_semester`, `idx_materials_department` |
| `help_requests` | Peer assistance records with hashed mock OTP (`requester_id`) | `uq_help_requests_id`, `idx_help_requests_requester_id` |
| `skills`, `courses`, `placement_roles` | Placement taxonomy, learning catalog, target roles (`skill_ids`, `created_by`) | `uq_skills_id`, `uq_skills_name`, `uq_courses_id`, `uq_placement_roles_id`, `idx_placement_roles_status` |
| `notifications`, `activity_logs` | Per-user notifications & personal audit actions (`user_id`) | `uq_notifications_id`, `idx_notifications_user_read_created`, `uq_activity_logs_id`, `idx_activity_logs_user_timestamp` |
| `token_blacklist` | Revoked JWT IDs (`jti`) purged automatically on expiration | `uq_blacklist_jti`, **`ttl_blacklist_expires_at`** (`expireAfterSeconds=0`) |

---

## Installation and Local Setup

### 1. Prerequisites
- **Python 3.11+** (verified on Python 3.14 on Windows 10/11)
- **Git**
- **MongoDB Atlas** cluster (M0 free tier or higher) with your IP allowlisted and a database user created
- Modern browser (**Microsoft Edge** or **Google Chrome**)

### 2. Clone Repository & Create Virtual Environment (Windows PowerShell)

```powershell
git clone https://github.com/yosabanta/Vidya-Pravah.git
cd Vidya-Pravah

python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

*(Note: Because `frontend/models/` is gitignored, download the 3 minimal `@vladmandic/face-api` model sets locally (~6.43 MB) for offline/fast local serving with CDN fallback:)*

```powershell
python backend\scripts\download_face_models.py
```

### 3. Configure Environment Variables

Copy the example template without committing secrets:

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` with your own secure values (placeholders shown below):

```dotenv
APP_NAME=VidyaPravah API
APP_ENV=development
JWT_SECRET=replace-with-a-secure-random-secret
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
CORS_ORIGINS=http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8080,http://localhost:8080,http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:8001,http://localhost:8001
EXPOSE_MOCK_OTP=false
RATE_LIMIT_ENABLED=true

# MongoDB Atlas Configuration
MONGODB_URI=your_mongodb_atlas_connection_string
MONGODB_DB_NAME=vidyapravah_dev

# Dedicated 32-byte AES-256-GCM key (MUST differ strictly from JWT_SECRET)
BIOMETRIC_ENCRYPTION_KEY=replace-with-a-separate-secure-encryption-key
BIOMETRIC_DISTANCE_THRESHOLD=0.55
```

> **Configuration Precedence:** Process environment variables (`$env:MONGODB_DB_NAME`) override `backend/.env` (`load_dotenv(..., override=False)`). Setting `APP_ENV=development` alone does **not** override `MONGODB_DB_NAME`.

### 4. Start the FastAPI Application

From `backend/` (or setting `MONGODB_DB_NAME=vidyapravah_dev` explicitly in your shell if `backend/.env` targets `vidyapravah`):

```powershell
$env:APP_ENV = "development"
$env:MONGODB_DB_NAME = "vidyapravah_dev"
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001
```

### 5. Access the Application & Docs
- **Frontend Portal:** http://127.0.0.1:8001/ui/index.html (bare `/` redirects to `/ui/index.html`)
- **Swagger UI (OpenAPI):** http://127.0.0.1:8001/docs
- **Health Check:** http://127.0.0.1:8001/api/v1/health

---

## Development Dummy Data

VidyaPravah provides safety-gated seeding and cleanup scripts so developers can populate `vidyapravah_dev` without risking production data in `vidyapravah`.

### Key Scripts & Reference
- [`backend/scripts/seed_dev_data.py`](backend/scripts/seed_dev_data.py) — Seeds 76 interconnected records across users (all 8 roles), complaints, gatepasses, historical non-active QR logs, attendance sessions & records, notices, external study materials, Help-a-Friend stubs, placement catalogs, notifications, and activity logs (plus 6 SLA policies).
- [`backend/scripts/clear_dev_data.py`](backend/scripts/clear_dev_data.py) — Deletes only seeded development records (`dev_seeded: true` / `dev_*`) inside `vidyapravah_dev`.
- `backend/DEV_CREDENTIALS.md` *(local gitignored file)* — Lists the 16 **DEVELOPMENT ONLY** test logins (intentionally excluded from Git and this README).

### Built-In Safety Protections
- **Production Database Refusal:** Both scripts inspect `APP_ENV` and target DB, and immediately exit with status `2` if `vidyapravah` is targeted or if `APP_ENV` is not in `{"development", "dev", "test", "testing", "local"}`.
- **Explicit Confirmation:** Writes and deletions require `--confirm`; running without flags exits cleanly without touching the database.
- **Idempotency:** Running `seed_dev_data.py --confirm` repeatedly skips existing IDs and unique constraints (`inserted=0, skipped=76, failed=0`).
- **Zero Fake Credentials/Biometrics:** Seeds `0` biometric templates, `0` liveness challenges, `0` active QR tokens, and `0` live OTPs.

### Commands

```powershell
# Preview planned insertions without modifying MongoDB
.\backend\.venv\Scripts\python.exe backend\scripts\seed_dev_data.py --dry-run

# Seed vidyapravah_dev (idempotent; supply your chosen dev password via VP_DEV_SEED_PASSWORD)
$env:VP_DEV_SEED_PASSWORD = "replace-with-local-dev-password"
.\backend\.venv\Scripts\python.exe backend\scripts\seed_dev_data.py --confirm

# Preview or remove seeded development records from vidyapravah_dev
.\backend\.venv\Scripts\python.exe backend\scripts\clear_dev_data.py --dry-run
.\backend\.venv\Scripts\python.exe backend\scripts\clear_dev_data.py --confirm
```

> **Important:** Seeded records are strictly for local development and evaluation in `vidyapravah_dev`. Never seed dummy accounts or passwords into production `vidyapravah`.

---

## API Documentation

- **Base URL:** `/api/v1`
- **Interactive Docs:** Swagger UI at `/docs` and ReDoc at `/redoc`
- **Authentication:** `Authorization: Bearer <jwt_access_token>`

### Endpoint Reference (Verified Against `backend/app/routers/`)

| Module | Method & Path | Role Access | Summary |
|---|---|---|---|
| **Health** | `GET /api/v1/health` | Public | Returns service status and live Atlas ping check |
| **Auth** | `GET /api/v1/auth/status` | Public | Checks whether initial Admin bootstrap has completed |
| | `POST /api/v1/auth/bootstrap-admin` | Public (1st Admin only) | Creates initial `ADMIN` when zero admins exist |
| | `POST /api/v1/auth/register` | Public (`STUDENT` only) | Registers a Student account |
| | `POST /api/v1/auth/login` | Public | Authenticates any of the 8 roles and returns JWT |
| | `POST /api/v1/auth/logout` | Authenticated | Blacklists current token `jti` until expiry |
| | `GET /api/v1/auth/me` | Authenticated | Returns caller's `UserPublic` profile |
| **Users** | `GET /api/v1/users/` · `GET /api/v1/users/{user_id}` | Scoped Authenticated | Role/hostel-filtered user directory |
| | `GET /api/v1/users/handlers` | Authenticated | Lists valid complaint handlers |
| | `POST /api/v1/users/` · `PATCH /api/v1/users/{user_id}` | `ADMIN` | Provisions/updates users across all 8 roles |
| | `PATCH /api/v1/users/me` | Authenticated | Safe self-profile updates |
| **Complaints** | `GET /api/v1/complaints/sla-policies` · `PUT /sla-policies` | Auth / `ADMIN` (`PUT`) | Reads or configures category SLA hours |
| | `GET /api/v1/complaints/` · `GET /{complaint_id}` | Scoped Authenticated | Lists or inspects complaints within scope |
| | `POST /api/v1/complaints/` · `POST /{complaint_id}/reopen` | `STUDENT` | Files or reopens own complaint |
| | `POST /api/v1/complaints/{complaint_id}/assign` | `ADMIN`, `WARDEN`, `HOSTEL_FACULTY` | Assigns ticket to authorized personnel |
| | `PATCH /api/v1/complaints/{complaint_id}/status` | Handler / `ADMIN` / Hostel Scope | Transitions status (`Assigned`, `In Progress`, `Resolved`, `Closed`) |
| **Gate Passes** | `GET /api/v1/gatepasses/` · `GET /{pass_id}` | `STUDENT`, `WARDEN`, `HOSTEL_FACULTY`, `ADMIN` | Scoped gatepass queries |
| | `POST /api/v1/gatepasses/` | `STUDENT` (Hosteler) | Submits hostel gatepass request |
| | `POST /api/v1/gatepasses/{pass_id}/decide` | `WARDEN`, `HOSTEL_FACULTY`, `ADMIN` | Approves (issues token) or rejects request |
| | `GET /api/v1/gatepasses/{pass_id}/qr` | Owner / Hostel Scope / `ADMIN` | Returns Segno SVG / data URI QR (`json` or `svg`) |
| | `POST /api/v1/gatepasses/{pass_id}/revoke` | `WARDEN`, `HOSTEL_FACULTY`, `ADMIN` | Immediately revokes active pass & QR token |
| | `POST /api/v1/gatepasses/verify` | `GUARD`, `ADMIN` | Atomic single-use QR token verification |
| | `GET /api/v1/gatepasses/logs` | `GUARD`, `WARDEN`, `HOSTEL_FACULTY`, `ADMIN` | Scoped guard scan logs |
| **Attendance & Biometrics** | `GET /api/v1/attendance/sessions` · `POST /sessions` | `TEACHER`, `LAB_ASSISTANT`, `ADMIN` (+ `STUDENT` `GET`) | Lists or creates attendance sessions |
| | `GET /api/v1/attendance/sessions/{id}/qr` · `POST .../rotate-token` | Session Conductor / `ADMIN` | Renders rotating Segno QR & rotates token |
| | `POST /api/v1/attendance/sessions/{id}/close` · `GET .../records` · `GET .../export.csv` | Session Conductor / `ADMIN` | Closes session, fetches records, exports CSV |
| | `POST /api/v1/attendance/sessions/{id}/manual-mark` | Session Conductor / `ADMIN` | Authorized fallback marking |
| | `POST /api/v1/attendance/validate-token` · `POST /check-in` · `GET /my-records` | `STUDENT` | Validates token, checks in, lists own records |
| | `GET /api/v1/attendance/biometric/status` | Authenticated | Returns sanitized biometric status |
| | `GET /api/v1/attendance/biometric/admin-overview` | `ADMIN` | Sanitized cohort consent/enrollment overview |
| | `POST /api/v1/attendance/biometric/consent` · `POST /enroll` · `POST /re-enroll` · `DELETE /biometric` | `STUDENT` | Manages explicit consent, 3-sample enrollment, and template erasure |
| | `POST /api/v1/attendance/liveness/challenge` · `POST /liveness/verify` · `POST /biometric/verify` | `STUDENT` | Server blink challenge, EAR sequence verification, and receipt-bound face match |
| **Placement** | `GET/POST/PUT/DELETE /api/v1/placement/roles` · `GET/POST/DELETE /skills` · `/courses` | Authenticated (`GET`), `ADMIN` (write) | Manages placement roles, skills, and courses |
| | `PUT /api/v1/placement/student-skills` · `GET /api/v1/placement/readiness` | `STUDENT` (`GET` also `ADMIN`) | Updates skills/CGPA & computes weighted readiness |
| **Notices & Materials** | `GET/POST/DELETE /api/v1/notices/` | Auth (`GET`), Staff/Faculty/Admin (`POST`), Author/`ADMIN` (`DELETE`) | Role/hostel-filtered notice board |
| | `GET/POST/DELETE /api/v1/materials/` | Auth (`GET`), `TEACHER`/`LAB_ASSISTANT`/`ADMIN` (`POST`) | External academic URL sharing |
| **Help-a-Friend** | `GET /api/v1/help-a-friend/` · `POST /` · `POST /{id}/verify` | `STUDENT` (`GET` also `ADMIN`) | Peer assistance & mock OTP verification |
| **Dashboards** | `GET /api/v1/dashboards/summary` · `GET /notifications` · `POST /notifications/read-all` · `GET /activity` | Authenticated | Live role KPIs, notifications, and audit history |

### Representative Request & Response Example

**Gatepass Verification Request (`POST /api/v1/gatepasses/verify`):**

```json
{
  "token": "<opaque-gatepass-qr-token>"
}
```

**Response (`200 OK`):**

```json
{
  "result": "VALID",
  "valid": true,
  "message": "Approved gate pass verified and consumed.",
  "gate_pass": {
    "id": "gp_example1234",
    "student_id": "usr_example5678",
    "student_name": "Example Student",
    "hostel": "H1",
    "status": "Used"
  },
  "log_id": "glog_example9012",
  "timestamp": "2026-12-08T10:30:00+00:00"
}
```

---

## Security and Privacy

1. **Password Hashing:** Salted `bcrypt` (`rounds=12`) via `app.core.security.hash_password`. Password hashes are stripped from all API responses (`to_public_user`).
2. **JWT Authentication & Blacklist Revocation:** Signed `HS256` tokens carrying `sub`, `role`, `email`, `jti`, `iat`, and `exp`; `POST /api/v1/auth/logout` stores `jti` in the TTL-indexed `token_blacklist` collection.
3. **Eight-Role & Object-Level RBAC:** Route dependencies (`require_roles`) combined with service-layer hostel (`H1`/`H2`), session conductor, and creator ownership checks.
4. **QR Token Hashing & Atomic Single-Use Redemption:** Gatepass and attendance tokens are indexed and looked up strictly by SHA-256 `token_hash`. Display copies use AES-256-GCM encryption bound to `context_id`. Guard verification executes atomic `find_one_and_update_atomic` transitions so concurrent gate scans cannot double-redeem a pass.
5. **Biometric Encryption & Key Separation:** `backend/app/config.py` enforces that `BIOMETRIC_ENCRYPTION_KEY` differs strictly from `JWT_SECRET`. 128-D enrollment centroids are encrypted with AES-256-GCM (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`) bound to `student_id` via Associated Authenticated Data (`vidyapravah:embedding:v1:{student_id}`).
6. **Consent, Withdrawal & Deletion:** Biometric attendance is optional. Consent withdrawal immediately disables biometric verification; `DELETE /api/v1/attendance/biometric` deletes the `biometric_enrollments` record and resets user flags. Raw webcam images never leave browser memory.
7. **Rate Limiting:** Thread-safe sliding-window limits protect registration (`20/60s`), login (`15/60s`), bootstrap (`10/60s`), gatepass verification (`120/60s`), liveness challenges (`30/300s`), biometric verify calls (`25/300s`) and verification failures (`5/300s`), and Help-a-Friend creation (`15/300s`).
8. **Environment Protection:** `.env` files are gitignored; seeder/cleaner scripts strip credentials when printing cluster host status and refuse production targets.

> **Important Security & Privacy Disclosures:**
> - Client-extracted 68-landmark EAR blink detection is a **lightweight liveness signal** only. It does **not** defeat determined video replay attacks, high-resolution photo/screen replays, or tampered browser clients without external hardware attestation.
> - Biometric processing requires explicit informed student consent and careful institutional governance. Although consent tracking, purpose limitation, minimization, and erasure follow privacy-by-design principles, **this codebase does not claim formal legal compliance certification under India's DPDP Act 2023 or any external regulatory standard**.

---

## Testing and Verification

Verified against the current codebase across isolated MongoDB Atlas test and development databases:

| Verification Suite | Scope & Environment | Result |
|---|---|---|
| **Pytest Integration Suite** | `.\backend\.venv\Scripts\python.exe -m pytest -v` against `vidyapravah_pytest_isolated` (auto-dropped on teardown) | **22 passed, 0 failed** (auth, RBAC, complaints/SLA, hostel isolation, 4-thread concurrent gatepass redemption, Segno QR, AES-256-GCM biometric encryption, EAR liveness expiry/replay/flat rejections, rate limiting, consent revocation & deletion, placement readiness, mock OTP) |
| **8-Role Live Server Launch (`vidyapravah_dev`)** | Live Uvicorn on `127.0.0.1:8001` backed by seeded `vidyapravah_dev` (`APP_ENV=development`) | `POST /api/v1/auth/login` returned `200` for all 8 roles; all 7 non-admin roles returned `403` on cross-role protected routes; Student blocked from Admin UI |
| **Headless Browser Verification (Edge CDP)** | Desktop (`1280 × 800`) & Mobile (`390 × 844`) across `/docs`, all 8 role dashboards, and module screens | Zero console errors, zero JS exceptions, zero horizontal overflow; all 6 `/ui/models/` manifests and shards loaded HTTP `200`; Segno SVG QR rendered on gatepass and teacher `live-qr.html` |
| **Seeding & Cleanup Safety Checks** | `seed_dev_data.py` & `clear_dev_data.py` | Refused missing flags (`exit 1`), `--db vidyapravah` (`exit 2`), and `APP_ENV=production` (`exit 2`); idempotent second seed inserted `0`, skipped `76`; cleanup deleted `76` dev docs without touching `vidyapravah` |
| **Static Syntax & Footprint** | `compileall` (`backend/app`, `backend/scripts`), `node --check` (`13` JS files), inline HTML `<script>` check (`80` blocks) | `0` syntax/compile errors; core tracked footprint ~`1.76 MB` (excluding `.venv/`, gitignored `frontend/models/`, caches) |

> **Hardware Limitation Note:** Browser camera and `face-api.js` canvas checks ran under headless Chromium synthetic stream flags (`--use-fake-device-for-media-stream`) because no physical webcam is attached in the automated test environment. Real-world optical QR scanning (`jsQR`) and live human facial capture/blink extraction remain to be verified on physical desktop and mobile camera hardware over HTTPS/`localhost`.

---

## Deployment

VidyaPravah is designed for deployment with **GitHub** (source control), **Render** (web service hosting), and **MongoDB Atlas** (managed persistence). Currently, the repository does **not** contain a committed `render.yaml`, `Dockerfile`, or `Procfile`; configure the service directly in the Render Dashboard when deploying:

- **Repository Integration:** Connect the GitHub repository to a Render Python Web Service with auto-deploy enabled on the target branch.
- **HTTPS Requirement:** Browsers restrict `navigator.mediaDevices.getUserMedia` (camera access for QR scanning and face recognition) to `localhost` or **HTTPS** origins. Render provides automatic TLS termination on its public `.onrender.com` URL.
- **Build Command:**
  ```bash
  pip install -r backend/requirements.txt && python backend/scripts/download_face_models.py
  ```
- **Start Command:**
  ```bash
  uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT
  ```
- **Required Production Environment Variables (Render Dashboard):**
  - `APP_ENV=production`
  - `MONGODB_URI=your_production_mongodb_atlas_connection_string`
  - `MONGODB_DB_NAME=vidyapravah` (strictly isolated from `vidyapravah_dev`)
  - `JWT_SECRET=<64-char-random-secret>`
  - `BIOMETRIC_ENCRYPTION_KEY=<separate-base64url-32-byte-aes256-key>`
  - `CORS_ORIGINS=https://your-render-service.onrender.com`
  - `EXPOSE_MOCK_OTP=false`
  - `RATE_LIMIT_ENABLED=true`

> **Note:** In `APP_ENV=production`, `backend/app/config.py` rejects startup if `BIOMETRIC_ENCRYPTION_KEY` is missing or equals `JWT_SECRET`. Never commit `.env` or deploy `vidyapravah_dev` dummy records to production.

---

## Known Limitations and Future Improvements

### Current Limitations
- **In-Memory Sliding-Window Rate Limiter:** `SlidingWindowRateLimiter` (`backend/app/core/rate_limit.py`) operates per-process in memory rather than across multiple worker replicas (Redis or shared store would be needed for multi-instance horizontal scaling).
- **Mock Help-a-Friend OTP:** Uses simulated in-app OTP hashes (`MockOTPProvider`) rather than a real SMS/email delivery service.
- **Basic Client-Extracted Liveness:** Landmark EAR blink checks do not provide server-verifiable 3D/depth anti-spoofing against video replay or tampered clients.
- **External URLs Only for Materials:** Binary file storage (S3/GCS/GridFS) is not implemented; study materials accept external HTTP(S) URLs only.
- **Placement Scope:** Tracks target roles, weighted skills, courses, and readiness metrics without full company application pipelines.

### Features Requiring Physical-Device Verification
- Optical `jsQR` decoding latency across varying mobile camera resolutions and classroom screen glare.
- Live human 3-sample `face-api.js` enrollment, real blink-EAR framing thresholds (`0.23`), and Euclidean match tuning (`0.55`) across real ambient lighting conditions.

### Potential Future Improvements
- Add a repository `render.yaml` Infrastructure-as-Code blueprint and GitHub Actions CI workflow running pytest automatically on pull requests.
- Integrate Redis-backed rate limiting and multi-worker session consistency.
- Add real SMS/email OTP delivery and password reset workflows.
- Support hardware-attested / challenge-response passive & active anti-spoofing models for high-assurance attendance.

---

## Contribution Guidelines

1. **Fork** the repository on GitHub and clone your fork locally.
2. **Create a feature branch** from `main` (e.g., `git checkout -b feat/your-feature-name`).
3. **Keep production isolated:** Use `MONGODB_DB_NAME=vidyapravah_dev` (or pytest's isolated DB) during local work—never commit `.env` files, credentials, or `frontend/models/` binary weights.
4. **Verify changes locally** before pushing:
   ```powershell
   .\backend\.venv\Scripts\python.exe -m compileall -q backend\app backend\scripts
   cd backend; .\.venv\Scripts\python.exe -m pytest -v
   ```
5. **Open a Pull Request** describing the change scope, affected modules/endpoints, and verification steps executed.

---

## License

This repository does **not** currently declare an open-source license (`LICENSE` file not present). All rights remain reserved by the project author unless a formal license is added to the repository.

---

## Author

- **Project:** VidyaPravah
- **Creator:** Yosabanta Barik
- **GitHub:** https://github.com/yosabantabarik
- **LinkedIn:** https://www.linkedin.com/in/yosabanta-barik-06627339b
