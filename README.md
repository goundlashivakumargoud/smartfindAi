# SmartFind AI — Intelligent Campus Lost & Found Ecosystem

> **"Lost something? Let's find it together."**

SmartFind AI is a full-stack, AI-powered Campus Lost & Found platform built with **React + Vite + TypeScript**, **Python Flask**, **SQLAlchemy (SQLite locally, PostgreSQL in production)**, and a **10-agent modular AI architecture**. It works out of the box with zero paid APIs and optionally upgrades with **Google Gemini Vision** and **SMTP email delivery**.

---

## Core Features

1. **10-Agent Modular AI System** (`backend/agents/`) with typed `AgentResult` contracts (`base_agent.py`):
   - **Image Recognition Agent** (`image_recognition_agent.py`): Extracts dominant colors, histograms, perceptual `dHash`, and category/title suggestions (with optional Gemini Vision).
   - **Visual Similarity Agent** (`visual_similarity_agent.py`): Compares photos using structural hash + color distributions + AI tags.
   - **Description Analysis Agent** (`description_matching_agent.py`): Matches brands, colors, keywords, campus synonyms, and parses natural-language search queries.
   - **Location Intelligence Agent** (`location_agent.py`): Maps campus buildings into zones and scores proximity.
   - **Time Analysis Agent** (`time_agent.py`): Validates lost vs. found chronological plausibility.
   - **Duplicate Detection Agent** (`duplicate_detection_agent.py`): Warns users before submitting duplicate reports (`HTTP 409` with override option).
   - **Trust & Spam Detection Agent** (`trust_spam_agent.py`): Scores report trustworthiness and flags suspicious links/spam for admin review.
   - **Matching Coordinator Agent** (`coordinator_agent.py`): Orchestrates agents, ranks candidate matches, and tracks tasks.
   - **Ownership Verification Agent** (`ownership_verification_agent.py`): Generates private verification questions and advisory review notes without ever declaring ownership independently.
   - **Notification Agent** (`notification_agent.py`): Dispatches live in-app notifications (SSE), email alerts, and respects per-user preferences.
2. **Dashboards & Role-Based Access (`student`, `staff`, `admin`)**:
   - **Student Dashboard** (`/dashboard`): Report status tracking timeline, college email verification, notification preferences, QR passes, and personal privacy data export.
   - **Staff Dashboard** (`/staff`): Campus desk claim review and QR handover verification.
   - **Admin Control Center** (`/admin`): Manage users/roles, moderate suspicious reports, review uncertain matches, monitor background `agent_tasks` & unclaimed reminders, inspect `audit_logs`, publish announcements, and export safe JSON backups.
3. **Advanced User Experience**:
   - **Interactive Campus Map** (`/campus-map` + map picker inside report forms).
   - **AI Chatbot Widget**: Floating assistant (`/api/chatbot`) supporting English, Telugu, and Hindi.
   - **Voice-Based Reporting & Search**: Web Speech API microphone dictation in forms, browse search, and chatbot.
   - **Multilingual UI**: Instant switcher for **English**, **తెలుగు (Telugu)**, and **हिन्दी (Hindi)**.
   - **Dark & Light Mode**: Persistent theme toggle in the navigation bar.
   - **QR Codes for Recovered Items**: Scannable PNG pickup passes generated upon claim approval and verified at handover.
   - **Analytics Dashboard** (`/analytics`): Category breakdowns, campus hotspots, match confidence distribution, and recovery rate KPIs.

---

## Key Files Explained (Simple Guide)

### Backend (`backend/`)
- `app.py` — Main Flask REST API server (auth, items, AI endpoints, claims, QR codes, SSE alerts, admin controls).
- `config.py` — Loads environment variables (`.env`), database URL (`SQLite` or `PostgreSQL`), upload rules, and Vercel `/tmp` safety.
- `security.py` — Per-IP sliding-window rate limiter and `audit_logs` recorder.
- `database/models.py` — SQLAlchemy ORM models for `Role`, `User`, `LostItem`, `FoundItem`, `ImageAsset`, `AIMatch`, `OwnershipClaim`, `Notification`, `RecoveryRecord`, `AuditLog`, `AgentTask`, `NotificationPreference`, `EmailLog`, and `SupportTicket`.
- `database/db.py` — Dual-dialect database engine (PostgreSQL + SQLite) and safe migrations.
- `database/backup.py` — Sanitized JSON/DB backup exporter (never exports password hashes).
- `agents/task_runner.py` — Executes retryable background `agent_tasks` and unclaimed item reminder sweeps.
- `agents/chatbot_agent.py` — Conversational search and reporting guide in EN/TE/HI.

### Frontend (`frontend/src/`)
- `types/smartfind.ts` — TypeScript interfaces for users, items, matches, claims, analytics, and chatbot.
- `context/ThemeContext.tsx` & `context/LanguageContext.tsx` — Dark/light theme and EN/TE/HI translations (`i18n/translations.ts`).
- `hooks/useVoiceInput.ts` — Browser Web Speech API hook for voice dictation.
- `components/CampusMapPicker.tsx` & `pages/CampusMapPage.tsx` — Clickable campus building map with live item counts.
- `components/ChatbotWidget.tsx` — Floating multilingual AI assistant.
- `pages/StudentDashboardPage.tsx`, `pages/StaffDashboardPage.tsx`, `pages/AdminDashboardPage.jsx` — Role-specific dashboards.
- `pages/AnalyticsPage.tsx` & `pages/SupportPage.tsx` — Charts dashboard and Feedback/Support center.

---

## Setup & Running Locally

### 1. Environment Configuration (Optional)
```powershell
copy .env.example .env
```
Leave `DATABASE_URL`, `GEMINI_API_KEY`, and `SMTP_HOST` blank to run locally with free built-in SQLite, Pillow visual intelligence, and local email alert logs.

### 2. Start Backend (Terminal 1)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe app.py
```
Backend runs at `http://127.0.0.1:5000`.

### 3. Start Frontend (Terminal 2)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open **http://localhost:5173** in your browser.

---

## Demo Accounts

| Role | Email | Password |
| :--- | :--- | :--- |
| **Student** | `alex@smartfind.edu` | `Student@123` |
| **Student** | `priya@smartfind.edu` | `Student@123` |
| **Desk Staff** | `staff@smartfind.edu` | `Staff@123` |
| **Admin** | `admin@smartfind.edu` | `Admin@123` |

---

## Running Tests & Production Checks

```powershell
# Backend security, functional, agent, and performance tests
cd backend
.\venv\Scripts\python.exe test_app.py

# Frontend TypeScript check & production build
cd ..\frontend
npm.cmd run typecheck
npm.cmd run build
```

For production deployment on Vercel, see `vercel.json` and set `DATABASE_URL` to a managed PostgreSQL connection string in your Vercel Environment Variables.
