# 38. AI-Powered Multi-Organization Knowledge Intelligence Platform

Knowledge platform for automatic technical documentation, research collaboration and industrial problem resolution.

This is a complete, runnable full-stack project for the topic above: a FastAPI backend,
a MongoDB Atlas database layer, a responsive web dashboard with its own logo, and AI
modules that work offline out of the box and switch to a real LLM as soon as you add an
API key.

---

## 1. Quick start (Windows)

```bat
run.bat
```

The script installs the dependencies, opens `http://127.0.0.1:8000` in your browser and
starts the server. First run needs internet to install packages.

Manual start:

```bat
python -m pip install -r requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

On macOS / Linux:

```bash
bash run.sh
```

## 2. Enabling the AI modules

The platform runs immediately in **offline analysis mode** (no key needed). To enable live
AI answers, open the `.env` file and set one value:

```env
OPENAI_API_KEY=sk-your-key-here
```

Optional:

| Variable          | Default                      | Meaning                                   |
| ----------------- | ---------------------------- | ----------------------------------------- |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1`  | Any OpenAI-compatible endpoint (Groq, etc.) |
| `OPENAI_MODEL`    | `gpt-4o-mini`                | Model name                                 |
| `OPENAI_TIMEOUT`  | `60`                         | Request timeout in seconds                 |

Restart the server after editing `.env`. The sidebar chip changes from `ai: offline mode`
to `ai: connected`.

## 3. Database

This project stores its data in **MongoDB Atlas**. The connection string is already set in
the local `.env` file (`MONGODB_URI`) and every project uses its own database
(`MONGODB_DB=p38_knowledge-intelligence`), so multiple projects can share one cluster safely.

- The app starts with **empty collections** — no sample/demo records are inserted.
  Create real records from the dashboard or the API.
- `.env` is listed in `.gitignore` and must never be committed (it contains credentials).
  Use `.env.example` as the template on a new machine.
- If the cluster is temporarily unreachable the app falls back to an in-memory store so it
  still boots; the sidebar chip shows `store: memory` instead of `store: mongodb`.

## 4. Modules included

- **Documents** — Doc Title, Domain, Doc Type, Summary, Uploaded On
- **Experts** — Full Name, Domain, Expertise, Availability
- **Problems** — Problem Title, Domain, Description, Status, Raised On
- **Collaborations** — Organization, Domain, Participants, Status, Started On

Dashboard metrics:

- Documents
- Experts
- Problems
- Collaborations

AI modules:

- **Technical Document Summarizer** — Summarize this technical document into key points, decisions and open questions.
- **Problem Resolution Advisor** — Propose a structured resolution plan and route this problem to the right expert.

## 5. Features

- Full CRUD for every module (create, search, edit, delete)
- Dashboard with live KPI cards and charts (safe empty state before any data exists)
- AI analysis modules + a chat assistant over your own data
- MongoDB Atlas persistence, per-project database names
- Every project has a unique topic logo (`frontend/logo.svg`) used as app icon/favicon
- Responsive single-page UI, no CDN dependency (works offline)
- Smoke test covering API, CRUD, AI fallback, ML prediction and the UI page

## 6. Project structure

```
38-knowledge-intelligence/
  backend/
    app.py        FastAPI app: CRUD, dashboard, AI, static hosting
    domain.py     Topic configuration (modules, fields, metrics, AI actions)
    db.py         MongoDB store + in-memory fallback
    ai.py         OpenAI-compatible client + offline analyzer
    config.py     .env loader and settings
  frontend/
    index.html    Dashboard shell
    app.js        SPA logic (views, tables, forms, AI)
    style.css     UI theme
    logo.svg      Topic logo (also used as favicon)
  tests/
    test_smoke.py End-to-end smoke test
  .env            Local configuration (Atlas URI + optional AI key)
  .env.example    Configuration template
  requirements.txt
  run.bat / run.sh
```

## 7. API reference

| Method | Path                   | Purpose                        |
| ------ | ---------------------- | ------------------------------ |
| GET    | `/api/health`          | Store and AI status            |
| GET    | `/api/meta`            | Topic, modules, fields, AI     |
| GET    | `/api/dashboard`       | KPI cards, charts, counts      |
| GET    | `/api/{module}`        | List / search records          |
| POST   | `/api/{module}`        | Create record                  |
| PUT    | `/api/{module}/{id}`   | Update record                  |
| DELETE | `/api/{module}/{id}`   | Delete record                  |
| POST   | `/api/ai/{action}`     | Run an AI module               |
| POST   | `/api/ai/chat`         | Chat with the data assistant   |

## 8. Run the smoke test

```bat
python -m pip install httpx
python tests/test_smoke.py
```

## 9. Tech stack

Python 3.10+, FastAPI, Uvicorn, MongoDB Atlas (PyMongo), vanilla HTML/CSS/JS,
OpenAI-compatible LLM API.
