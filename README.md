# SmartFind AI — Intelligent Campus Lost & Found Platform

> **"Lost something? Let's find it together."**

SmartFind AI is a full-stack campus Lost & Found web application powered by a modular **6-agent Python AI pipeline**, a **Flask + SQLite** backend, and a responsive **React + Vite** frontend. It works out of the box with zero paid API keys using built-in visual and textual intelligence, and optionally upgrades image analysis with **Google Gemini Vision** when `GEMINI_API_KEY` is configured.

---

## Key Features

- **8 Complete Pages**: Home, Report Lost Item, Report Found Item, Browse & Item Details, AI Matching Dashboard, Ownership Verification, Notifications, and Admin Dashboard (plus Login/Register).
- **6 Modular AI Agents** (`backend/agents/`):
  1. **Coordinator Agent** — Orchestrates all agents, applies dynamic weighting, ranks matches, and saves results.
  2. **Image Intelligence Agent** — Extracts dominant colors, RGB histograms, and perceptual hashes with Pillow (and uses Gemini Vision when `GEMINI_API_KEY` is set).
  3. **Description Matching Agent** — Compares item names, categories, keywords, and campus synonyms.
  4. **Location & Time Agent** — Maps campus buildings into zones and validates lost vs. found timelines.
  5. **Ownership Verification Agent** — Generates private verification questions and advisory review notes without leaking private details or declaring ownership on its own.
  6. **Notification Agent** — Creates match alerts, claim updates, recovery updates, and campus announcements.
- **Privacy & Security**:
  - Passwords hashed with Werkzeug (`generate_password_hash`).
  - Public listings never expose user emails or finder contact details.
  - Sensitive numbers/PIN/password patterns are automatically redacted.
  - AI confidence scores are clearly presented as discovery aids, never proof of ownership.
  - Uploaded images are validated by extension, file size (max 5 MB), and binary verification via Pillow.

---

## Project Structure

```
smartfind-ai/
├── frontend/               # React.js + Vite frontend
│   ├── src/
│   │   ├── api/            # Fetch client with auth headers
│   │   ├── components/     # Navbar, Footer, ItemCard, ProtectedRoute
│   │   ├── context/        # AuthContext
│   │   └── pages/          # All 8 pages + Item Detail + Auth
│   ├── package.json
│   └── vite.config.js
├── backend/                # Python Flask backend
│   ├── agents/             # 6 modular AI agent Python files
│   ├── database/           # SQLite schema & initial seed data
│   ├── uploads/            # Validated uploaded item images
│   ├── app.py              # Flask REST API entry point
│   ├── config.py           # Environment configuration
│   ├── test_app.py         # Automated backend & agent test suite
│   └── requirements.txt
├── .env.example            # Environment variable template
└── README.md
```

---

## Setup & Running Instructions

### 1. Configure Environment (Optional)

Copy `.env.example` to `.env` in the `smartfind-ai/` folder if you want to customize settings or add an optional `GEMINI_API_KEY`:

```powershell
copy .env.example .env
```

*(The app runs completely free without any API key!)*

### 2. Start the Backend (Python Flask)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

The Flask API will start at `http://127.0.0.1:5000` and automatically create and seed `backend/database/smartfind.db`.

### 3. Start the Frontend (React + Vite)

Open a **second terminal** in `smartfind-ai/frontend`:

```powershell
cd frontend
npm install
npm run dev
```

*(Note: On Windows PowerShell if `npm` script execution is restricted, run `npm.cmd install` and `npm.cmd run dev`.)*

Open your browser to **http://localhost:5173**.

---

## Demo Accounts

You can register your own account or click a quick-demo button on the Login page:

| Role | Email | Password |
| :--- | :--- | :--- |
| **Student** | `alex@smartfind.edu` | `Student@123` |
| **Student** | `priya@smartfind.edu` | `Student@123` |
| **Admin** | `admin@smartfind.edu` | `Admin@123` |

---

## Running Automated Tests

From `backend/`:

```powershell
.\venv\Scripts\python.exe test_app.py
```

And to verify the frontend production bundle builds cleanly from `frontend/`:

```powershell
npm.cmd run build
```
