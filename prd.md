# Product Requirements Document (PRD)
# VidyaPravah
### Campus Management & Career Readiness Platform

**Version:** 1.0  
**Date:** 7 December 2026  
**Product Type:** Web Application  
**Project Category:** Hackathon Prototype  
**Problem Statement:** Campus & Industries — Build Smarter Ecosystems  
**Selected Vertical:** Campus

---

## 1. Product Overview

### 1.1 Product Name

**VidyaPravah**

### 1.2 Product Vision

VidyaPravah is a centralized, role-based campus management and career-readiness platform designed to digitize essential institutional workflows, improve administrative transparency, reduce manual processes, and help students prepare for industry requirements.

The platform connects students, faculty, wardens, administrative staff, and placement officers through a unified application.

### 1.3 Problem Statement

Many educational institutions still depend on paper-based applications, physical office visits, spreadsheets, and scattered communication channels to manage campus operations.

This creates several problems:

- Student complaints are difficult to track.
- Hostel gate passes require manual verification.
- Administrators lack centralized visibility into pending and overdue requests.
- Students struggle to identify skill gaps for their target careers.
- Placement cells lack a consolidated view of student readiness.
- Manual attendance consumes classroom time.
- Proxy attendance undermines attendance reliability.
- Academic notices and materials are distributed across disconnected channels.

### 1.4 Proposed Solution

VidyaPravah provides a unified web platform with eight user roles and five major functional areas:

1. Complaint Management and SLA Tracking.
2. Hostel Gate Pass Management with One-Time QR Verification.
3. Placement Readiness and Course Recommendations.
4. Face-Descriptor-Based Attendance with Liveness and Presence Checks.
5. Campus Communication, Help-a-Friend, and Administrative Control Tower.

---

## 2. Product Objectives

### Primary Objectives

1. Digitize common campus administrative workflows.
2. Improve transparency in complaint and service-request resolution.
3. Reduce manual hostel gate-pass verification.
4. Provide students with measurable career-readiness insights.
5. Reduce attendance proxy opportunities through layered verification.
6. Give administrators centralized operational visibility.
7. Provide a mobile-responsive and lightweight application.

### Success Criteria

The prototype will be considered successful when:

- All eight roles have appropriate access restrictions.
- Students can submit and track complaints.
- Wardens can process gate-pass requests.
- Guards can verify one-time QR approvals.
- Students can calculate and update placement readiness.
- Teachers can create attendance sessions.
- Attendance verification applies the configured checks.
- Teachers can export attendance records.
- Administrators can monitor pending and overdue work.
- The application can be accessed through a public HTTPS deployment.

---

## 3. User Roles and Permissions

The application will support eight roles.

### 3.1 STUDENT

Permissions:

- Register and manage their profile.
- Submit complaints.
- Track complaint status.
- Request hostel gate passes if registered as a hosteler.
- View gate-pass approval status.
- Access Placement Readiness.
- Add and update skills.
- View recommended courses.
- Check in to attendance sessions.
- View attendance records.
- Read notices and academic materials.
- Initiate Help-a-Friend requests.
- Provide or withdraw biometric consent.
- Delete stored face data.

### 3.2 ADMIN

Permissions:

- Manage user accounts.
- Manage user roles.
- Monitor complaints and service requests.
- Configure SLA policies.
- View pending and overdue requests.
- View SLA compliance metrics.
- Manage course and career-role data.
- Manage required skills for career roles.
- View placement-readiness summaries.
- Manage institutional configuration.

### 3.3 WARDEN

Permissions:

- View hostel gate-pass requests.
- Approve or reject requests.
- Generate one-time QR approvals through the backend.
- View approval and rejection history.

### 3.4 HOSTEL_FACULTY

Permissions:

- Access authorized hostel-related student information.
- Perform assigned hostel-related tasks.
- Manage permitted hostel workflows.

### 3.5 TEACHER

Permissions:

- Create attendance sessions.
- Generate and refresh attendance QR tokens.
- View live attendance.
- View final attendance.
- Export attendance as CSV.
- Publish notices.
- Publish academic materials.

### 3.6 LAB_ASSISTANT

Permissions:

- View assigned laboratory-related requests.
- Update request progress.
- Record resolution details.

### 3.7 STAFF

Permissions:

- View operational service requests assigned to them.
- Update request status.
- Record resolution information.

### 3.8 GUARD

Permissions:

- Scan hostel gate-pass QR codes.
- Submit QR verification requests to the backend.
- View verification results.
- Reject invalid, expired, or previously used QR codes.

**Authorization principle:** All permissions must be validated by the backend. Frontend role information must never be treated as an authorization mechanism.

---

## 4. Functional Requirements

## Module 1: Complaint Management

### Objective

Provide a centralized complaint submission, assignment, tracking, and resolution system.

### Student Workflow

1. Student logs in.
2. Student opens the complaints section.
3. Student submits a complaint.
4. Backend stores the complaint.
5. Student receives a complaint reference.
6. Student can track its status.

### Staff/Admin Workflow

1. Authorized personnel view complaints.
2. Admin or authorized staff assign complaints.
3. Staff update complaint status.
4. Admin monitors pending and overdue complaints.
5. Resolved complaints remain available for tracking and administrative records.

### Suggested Complaint Statuses

- SUBMITTED
- ASSIGNED
- IN_PROGRESS
- RESOLVED
- REJECTED
- REOPENED

### SLA Requirements

- Admin can configure SLA duration.
- Complaint deadlines are calculated by the backend.
- Overdue complaints are identified automatically when queried.
- Dashboard displays pending, overdue, and resolved items.
- SLA compliance metrics are available to administrators.

### Acceptance Criteria

- Complaints persist in MongoDB.
- Students can only access their authorized complaint records.
- Authorized staff can update assigned complaints.
- Admin can view the overall complaint dashboard.
- SLA calculations use server-side timestamps.

---

## Module 2: Hostel Gate Pass Management

### Objective

Digitize hostel gate-pass requests and introduce backend-verified, one-time QR approvals.

### Eligibility

Only registered hostelers can request hostel gate passes.

Registration options:

- Hosteler
- Day Scholar

Hostel details:

- H1 — Boys' Hostel
- H2 — Girls' Hostel

Day scholars must not receive hostel gate-pass privileges.

### Workflow

1. Student submits a gate-pass request.
2. Backend stores the request.
3. Warden reviews the request.
4. Warden approves or rejects it.
5. On approval, the backend generates a unique QR approval.
6. Student displays the QR to the guard.
7. Guard scans the QR.
8. Frontend sends the QR token to the backend.
9. Backend verifies validity and expiration.
10. If valid and unused, the backend marks it as used.
11. Repeated verification is rejected.

### Security Requirements

- QR tokens must be unpredictable.
- QR approval must be generated server-side.
- QR verification must happen exclusively on the backend.
- Each approval must be associated with one gate-pass request.
- Used tokens must never be accepted again.
- Expired and invalid tokens must be rejected.
- Verification and consumption must be atomic to prevent concurrent reuse.

### Acceptance Criteria

- Only hostelers can request gate passes.
- Only authorized wardens can approve requests.
- QR verification works through the guard interface.
- Reusing a QR returns a rejection.
- Invalid and expired QR codes are rejected.

---

## Module 3: Placement Readiness

### Objective

Help students identify career skill gaps and provide administrators with visibility into student preparation.

### Student Inputs

- Current skills.
- CGPA.
- Target job role.
- Completed skills.

### Role and Skill Database

MongoDB collection: `roles`

Each role should contain:

- Role name.
- Role description.
- Required skills.
- Skill importance or weight.
- Related course recommendations.

Only ADMIN can manage institutional role and skill information.

### Readiness Calculation

The readiness score will be calculated using weighted skill matching.

For a role with required skills:

Readiness Score = (Sum of weights of matched skills / Sum of weights of all required skills) × 100

A skill counts as matched when the student has completed or possesses the required skill.

The score is calculated by the backend and updated when student skill information changes.

CGPA is displayed as an additional placement-readiness indicator. It will not silently alter the skill-match score.

### Missing Skills

The system identifies:

- Missing skill.
- Importance or weight.
- Short explanation of why it matters.
- Recommended learning resources.

### Course Recommendations

Courses must be associated with relevant career roles and skills.

Course fields:

- Course name.
- Provider.
- Course URL.
- Associated skills.
- Target role.
- Free or Paid classification.
- Partner/sponsored classification.

Rules:

1. Use real course names and valid provider links.
2. Do not invent courses, prices, or institutional partnerships.
3. Free courses must always appear alongside paid recommendations.
4. Paid institutional partner listings must display:
   - Recommended by your institute.
   - Sponsored or partner listing.
5. The application supports partnership labeling, not actual commercial partnerships.

### Student Features

- Add skills.
- Mark skills completed.
- View missing skills.
- View readiness score.
- View recommended courses.
- Track progress over time.

### Placement Officer Dashboard

Display:

- Student name.
- Roll number.
- Target role.
- CGPA.
- Readiness score.
- Missing skill count.
- Students requiring assistance.

### Acceptance Criteria

- Role requirements come from MongoDB.
- Score is calculated by the backend.
- Skill completion persists across sessions.
- Course recommendations are filtered by role and missing skill.
- Placement officers can view authorized student summaries.

---

## Module 4: Biometric Attendance

### Objective

Provide a digital attendance system using browser-side face descriptors, blink detection, short-lived QR tokens, and presence verification.

### 4.1 Face Enrollment

Face enrollment occurs during student registration.

Process:

1. Student gives explicit biometric consent.
2. Browser requests camera access.
3. Browser captures a frame.
4. face-api.js extracts a 128-number face descriptor.
5. Raw image is discarded immediately.
6. Only the descriptor is sent to the backend.
7. Backend stores the descriptor associated with the student.

### Privacy Requirements

- Raw face photographs must never be uploaded.
- Only face descriptors are stored.
- Consent must be recorded.
- Students must be able to withdraw consent.
- Students must be able to delete their stored face descriptor.
- Attendance requiring face verification must stop if the student withdraws consent or deletes their descriptor.
- The application must provide a clear biometric privacy notice.

### 4.2 Liveness Detection

Blink detection will run in the browser using eye landmarks and eye aspect ratio.

The student must blink during check-in.

The backend receives the liveness result.

**Security limitation:** This is a prototype-level liveness mechanism. A determined attacker controlling the browser can manipulate or bypass client-side checks. It must not be described as production-grade biometric security.

### 4.3 Teacher Attendance Session

Teacher workflow:

1. Select class.
2. Select subject.
3. Create attendance session.
4. Backend generates a short-lived session token.
5. Teacher dashboard displays a QR code and session link.
6. QR refreshes every 20–30 seconds.
7. Each refresh requests a new backend-issued token.
8. Previous tokens expire.

### 4.4 Student Check-In

1. Student scans QR or opens the attendance link.
2. Backend validates the session token.
3. Browser performs blink detection.
4. Browser computes the current face descriptor.
5. Student descriptor is compared with the enrolled descriptor.
6. Backend calculates Euclidean distance.
7. Backend evaluates the configured matching threshold.
8. Presence verification is performed.
9. Attendance is recorded if every check passes.

### 4.5 Presence Verification

Two modes are supported.

**Mode A — Wi-Fi classrooms**

- Classroom has a registered public network IP.
- Backend evaluates the student's public IP using trusted reverse-proxy forwarding configuration.
- Student IP must match the registered classroom network IP.

Limitation: Students sharing a mobile hotspot or another network can produce false matches. IP verification does not establish precise physical location.

**Mode B — No-Wi-Fi classrooms**

- Teacher displays the dynamically refreshing QR.
- Students must obtain the current QR token in the classroom.
- Short token expiry makes previously shared links unusable after the validity window.

Limitation: A live QR can still be shared remotely during its validity window. This mode is not cryptographic proof of physical presence.

### 4.6 Anti-Proxy Rules

Backend must enforce:

- Short-lived session tokens.
- Server-issued token refresh.
- One attendance record per student per session.
- Face verification on every check-in.
- Presence verification on every check-in.
- Liveness result validation.
- Session state validation.
- Duplicate attendance rejection.

### 4.7 Teacher Dashboard

Display:

- Current attendance session.
- Live attendance count.
- Student names.
- Roll numbers.
- Check-in timestamps.
- Final attendance list.

CSV export must include:

- Student name.
- Roll number.
- Subject.
- Class.
- Date.
- Attendance time.
- Attendance status.

### Acceptance Criteria

- Students cannot enroll face data without consent.
- Raw photographs never reach the backend.
- Face descriptors are stored securely.
- Students can delete their descriptors.
- QR tokens expire.
- Duplicate attendance is rejected.
- Teacher can view live and final attendance.
- CSV export works.

---

## Module 5: Notices, Academic Materials, Help-a-Friend and SLA Control Tower

### 5.1 Notices and Academic Materials

Authorized teachers and administrators can publish notices and academic resources.

Students can:

- View notices.
- Read academic announcements.
- Access available learning materials.

Backend must enforce publishing permissions.

### 5.2 Help-a-Friend

Objective: Allow a student to initiate an OTP-based proxy request for an authorized assistance workflow.

Prototype implementation:

- Student initiates a request.
- Backend generates a mocked OTP.
- OTP verification is performed against the mocked value.
- Request status is updated after successful verification.

**Important:** OTP is a stub. No real SMS or OTP delivery is implemented. The interface must clearly label it as a demo/mock OTP.

### 5.3 SLA Control Tower

Admin dashboard provides:

- Total requests.
- Pending requests.
- Overdue requests.
- Resolved requests.
- SLA compliance.
- Request status breakdown.
- Operational workload visibility.

Metrics must be calculated from actual database records.

---

## 5. Registration and User Onboarding

### Required Student Fields

- Full name.
- Email.
- Password.
- Roll number.
- Registration number.
- Hosteler/day-scholar selection.
- Hostel selection where applicable.
- Biometric consent.

### Registration Rules

- Roll number and registration number must be unique.
- Hostel details are required only for hostelers.
- H1 represents boys' hostel.
- H2 represents girls' hostel.
- Day scholars cannot request gate passes.
- Face enrollment occurs only after consent.
- Passwords are hashed using bcrypt.

### Account Management

- JWT-based authentication.
- Role-based authorization.
- Password hashing.
- Protected API routes.
- Appropriate session expiration.
- Administrative account management.

No fake institutional records should be inserted into the production database.

Only clearly labeled demo accounts may be provided for demonstrations.

---

## 6. User Interface and Experience Requirements

### Design Direction

VidyaPravah should have a modern, professional campus-management interface.

Design priorities:

- Clean dashboard layouts.
- Consistent navigation.
- Clear status indicators.
- Mobile responsiveness.
- Low-bandwidth compatibility.
- Accessible forms.
- Simple student workflows.
- Role-specific dashboards.

### Design Workflow

1. Generate screen layouts using Google Stitch.
2. Review and finalize UI structure.
3. Rebuild layouts using HTML, CSS, and vanilla JavaScript.
4. Connect frontend to FastAPI endpoints.
5. Test every workflow on desktop and mobile.

### Core Screens

1. Landing page.
2. Login.
3. Registration.
4. Student dashboard.
5. Admin dashboard.
6. Warden dashboard.
7. Teacher dashboard.
8. Guard QR scanner.
9. Staff dashboard.
10. Complaint management.
11. Gate-pass management.
12. Placement Readiness.
13. Attendance.
14. Notices and materials.
15. Help-a-Friend.
16. Profile and privacy settings.

---

## 7. Technical Architecture

### Frontend

- HTML5.
- CSS3.
- Vanilla JavaScript.
- face-api.js.
- Browser camera APIs.
- Fetch API for backend communication.

### Backend

- Python.
- FastAPI.
- Pydantic v2.
- PyMongo.
- JWT authentication.
- bcrypt password hashing.
- Segno QR generation.

### Database

MongoDB Atlas M0.

Planned collections:

| Collection | Purpose |
|---|---|
| users | User accounts and profiles |
| complaints | Complaints and resolution status |
| sla_policies | Administrative SLA configuration |
| gate_passes | Hostel gate-pass requests |
| qr_approvals | One-time gate-pass QR approvals |
| roles | Career roles and required skills |
| courses | Course recommendation catalog |
| attendance_sessions | Teacher-created sessions |
| attendance_tokens | Short-lived attendance tokens |
| attendance_records | Attendance records |
| notices | Campus notices |
| materials | Academic resources |
| help_requests | Help-a-Friend requests |

Additional collections may be introduced only when justified by implementation requirements.

### Hosting

- Backend and frontend: Render Free.
- Database: MongoDB Atlas M0.
- HTTPS: Render-provided deployment URL.
- Source code: Public GitHub repository.

### Deployment Architecture

FastAPI serves the frontend static files and API from a single Render web service.

No separate paid frontend hosting is required.

---

## 8. Security and Privacy Requirements

### Authentication

- Passwords must never be stored in plaintext.
- JWT signing secret must be stored in environment variables.
- Access tokens must have expiration.
- Protected routes must validate tokens.

### Authorization

- All role permissions are enforced by the backend.
- Users cannot elevate privileges by changing frontend values.
- Students cannot access other students' private records without authorization.
- Administrative endpoints require ADMIN privileges.

### Secrets Management

Environment variables:

- MONGODB_URI
- JWT_SECRET
- MONGODB_DATABASE
- Other deployment configuration as needed.

`.env` must be excluded from Git.

### Biometric Privacy

The implementation will follow the principles of India's Digital Personal Data Protection Act, 2023:

- Clear consent.
- Purpose limitation.
- Data minimization.
- Appropriate safeguards.
- Withdrawal of consent.
- Deletion of biometric descriptors.

This is a prototype designed around these principles, not a claim of complete legal compliance.

---

## 9. Non-Functional Requirements

### Performance

- Lightweight application.
- Minimal dependencies.
- No heavy native libraries.
- Efficient MongoDB queries.
- Avoid unnecessary background services.
- Avoid storing unnecessary images or files.

### Compatibility

- Modern desktop browsers.
- Android mobile browsers.
- Responsive mobile interface.
- HTTPS camera access.

### Reliability

- Backend validation for all critical workflows.
- Consistent error handling.
- Database persistence.
- Duplicate-request protection.
- Secure QR token consumption.

### Scalability

The prototype should use a modular monolithic architecture.

No Redis, Kafka, Celery, Kubernetes, or separate microservices are required.

### Hosting Limitations

The README must document:

- Render Free cold starts.
- MongoDB Atlas M0 storage and resource limitations.
- Browser-controlled liveness limitations.
- IP-based Wi-Fi presence limitations.
- QR-sharing limitations in no-Wi-Fi mode.

---

## 10. Development and Testing Strategy

Development will follow incremental stages.

Each module must be implemented and tested before integration with the next module.

### Testing Categories

**Backend testing**
- API validation.
- Authentication.
- Authorization.
- Database operations.
- Business logic.
- QR verification.
- Attendance token expiration.

**Frontend testing**
- Responsive layout.
- Form validation.
- API integration.
- Camera permissions.
- QR scanning.
- Dashboard rendering.

**Security testing**
- Unauthorized access.
- Role escalation attempts.
- Invalid JWT.
- Duplicate QR usage.
- Expired token usage.
- Duplicate attendance.
- Biometric deletion.
- Unauthorized data access.

**Integration testing**
- Complete user workflows.
- Cross-role operations.
- Database persistence.
- Deployment verification.

---

## 11. GitHub and Submission Requirements

The final repository must:

- Be public.
- Use one branch: `main`.
- Remain below 10 MB.
- Contain complete source code.
- Exclude `.venv`.
- Exclude `.env`.
- Exclude large model weights.
- Exclude unnecessary generated files.
- Include README.md.

### README Requirements

The README must cover:

1. Project overview.
2. Problem statement.
3. Selected vertical.
4. Proposed solution.
5. Development approach.
6. Technology stack.
7. Architecture.
8. Setup instructions.
9. Environment variables.
10. Deployment instructions.
11. Assumptions.
12. Privacy and security.
13. Known limitations.
14. Module status.

### Module Status

The README must explicitly classify every module as:

- Fully Working.
- Partially Working.
- Stubbed.

It must never claim a module works unless that functionality has been implemented and tested.

---

## 12. Assumptions and Scope Boundaries

1. VidyaPravah is a hackathon prototype, not a production institutional ERP.
2. The institution's real student records are not available by default.
3. No fabricated institutional data will be inserted into production.
4. Clearly labeled demo accounts are permitted.
5. Course recommendations must use verifiable real resources.
6. No paid third-party service is required.
7. Mock OTP is permitted for demonstration.
8. No real SMS delivery is claimed.
9. Browser-side biometric checks are not production-grade authentication.
10. Wi-Fi IP verification is an approximate presence signal.
11. No-Wi-Fi QR verification does not guarantee physical presence.
12. Render Free may introduce cold starts and temporary availability delays.
13. The proposed institute partnership model is a business concept, not an existing partnership.
14. All business-critical decisions must be enforced by the backend.

---

## 13. Project Deliverables

| Deliverable | Expected Result |
|---|---|
| Source code | Complete application |
| GitHub repository | Public, under 10 MB |
| Branch | Single `main` |
| Deployment | Public Render URL |
| Database | MongoDB Atlas M0 |
| README | Complete technical and product documentation |
| Authentication | Eight role types |
| Campus workflows | Functional modules |
| Attendance | Prototype-level biometric verification |
| Testing | Documented test results |
| Module status | Honest implementation status |

---

## 14. Definition of Done

VidyaPravah is ready for hackathon submission when:

- The public GitHub repository is accessible.
- The repository remains below 10 MB.
- The deployed application loads over HTTPS.
- MongoDB connectivity works.
- Authentication and authorization work.
- All implemented modules pass their documented tests.
- Critical limitations are disclosed.
- README accurately reflects implementation status.
- No secrets or unauthorized personal data are exposed.
- A reviewer can follow the README to understand and run the project.

---

**Document Status:** Baseline Product Requirements — Version 1.0

**Development Principle:** Build incrementally, test each module, verify functionality, and obtain approval before proceeding to the next development stage.