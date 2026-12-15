# Briefline — Complete Project Documentation & Architecture Guide

> **Start with one sentence. Get a clear, structured, citation-backed guide.**

This document is a complete technical reference for **Briefline**, designed so you can open it anytime and immediately understand how every piece of the frontend, backend, multi-agent graph, database, security layer, and Docker setup works together.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    User["User Browser\n(React + Vite SPA)"]
    Nginx["Nginx / Vite Proxy\n(/api & /healthz)"]
    API["FastAPI Backend\n(main.py)"]
    Auth["JWT + bcrypt Auth\n& Rate Limiter"]
    ClamAV["ClamAV Daemon\n(clamd :3310)"]
    Graph["LangGraph Engine\n(AsyncSqliteSaver)"]
    Groq["Groq Cloud LLM\n(qwen/qwen3.8-27b)"]
    Tavily["Tavily Search API\n(Live Web)"]
    DB["SQLite (app.db)\nusers, documents, threads"]
    CP["SQLite (checkpoints.sqlite)\nGraph State"]
    Langfuse["Langfuse\nTracing & Telemetry"]

    User -->|"HTTP / SSE"| Nginx
    Nginx --> API
    API --> Auth
    API -->|"PDF Virus Scan"| ClamAV
    API -->|"User & Doc Metadata"| DB
    API -->|"astream_events"| Graph
    Graph -->|"State Persistence"| CP
    Graph -->|"LLM Inference"| Groq
    Graph -->|"web_search"| Tavily
    Graph -.->|"Callbacks & Spans"| Langfuse
```

---

## 2. Repository Structure (File-by-File)

| File / Folder | Purpose |
| :--- | :--- |
| `main.py` | **Core Backend:** FastAPI app, JWT auth (`/api/auth/*`), PDF upload + ClamAV scan (`/api/upload`, `/api/documents*`), LangGraph 5-node pipeline, SSE streaming (`/api/chat/*`), and all agent tools (`web_search`, `pdf_reader`, `database_query`, `structured_file_writer`). |
| `db_seed.py` | **Database Initializer:** Creates `app.db` tables (`users`, `user_threads`, `documents`, `projects`, `metrics`) and seeds sample analytics rows. |
| `requirements.txt` | **Python Dependencies:** FastAPI, LangGraph, `langgraph-checkpoint-sqlite`, `aiosqlite`, `langchain-groq`, `tavily-python`, `langfuse`, `pypdf`, `PyJWT`, `bcrypt`, `python-multipart`, `pyclamd`. |
| `agent-ui/src/App.jsx` | **Frontend SPA:** Split-screen Login/Register (`AuthScreen`), sidebar (`Inquiries` & `Documents` tabs, account bar), prompt composer, live 4-stage progress narrator, and `DOMPurify` + `marked` Markdown report reader. |
| `agent-ui/src/App.css` | **Design System:** Hybrid dark-obsidian sidebar (`#070913`) + crisp white workspace (`#f8fafc`/`#ffffff`) with violet-to-cyan gradients. |
| `agent-ui/vite.config.js` | **Dev Proxy:** Proxies `/api` and `/healthz` to `http://127.0.0.1:8000`. |
| `docker-compose.yml` | **Container Stack:** Runs `backend` (`8000`), `frontend` (`5173:80` via Nginx), and `clamd` (`clamav/clamav:stable`) with persistent volumes. |
| `Dockerfile.backend` | **Backend Image:** `python:3.11-slim` running `uvicorn main:app`. |
| `agent-ui/Dockerfile` & `nginx.conf` | **Frontend Image:** Node 20 build → Nginx Alpine serving `dist/` and proxying SSE with `proxy_buffering off;`. |
| `start.ps1` & `start.bat` | **Local Launcher:** Starts both Uvicorn and Vite in one terminal and cleans up both process trees on `Ctrl+C`. |
| `tests/test_security_and_api.py` | **Automated Tests:** Verifies auth blocking (`401`), CORS, SQL table allowlist, PDF path containment, and per-user upload/delete isolation. |
| `landing-pages/` | **Marketing Pages:** 3 standalone HTML landing pages (`landing-1-editorial.html`, `landing-2-obsidian.html`, `landing-3-bento.html`). |

---

## 3. End-to-End Request & Streaming Workflow

```mermaid
sequenceDiagram
    actor U as User
    participant UI as React UI (App.jsx)
    participant API as FastAPI (main.py)
    participant AV as ClamAV (clamd)
    participant LG as LangGraph Pipeline
    participant LLM as Groq + Tavily

    U->>UI: 1. Sign In / Register
    UI->>API: POST /api/auth/login
    API-->>UI: JWT Bearer Token (stored in localStorage)

    opt Attach PDF
        U->>UI: Select PDF
        UI->>API: POST /api/upload (Bearer Token)
        API->>AV: Scan bytes (EICAR / malware)
        AV-->>API: Clean (or Skipped if local)
        API-->>UI: Saved to uploads/user_<id>/ & app.db
    end

    U->>UI: 2. Enter one-line prompt & click Get Detailed Guide
    UI->>API: POST /api/chat/start (SSE Stream)
    API->>LG: astream_events(initial_state, config)

    loop Up to 4 Research Rounds
        LG->>LLM: Supervisor decides: researcher or writer
        LG->>LLM: Researcher calls web_search / pdf_reader
        LLM-->>LG: <untrusted_source> data
        LG-->>UI: SSE: node_start, tool_start, tool_end
    end

    LG->>LLM: Writer streams Markdown guide (max_tokens=4096)
    LLM-->>UI: SSE: token events
    LG->>API: Deliver saves JSON to outputs/
    LG-->>UI: SSE: final event
    UI->>U: Renders sanitized GFM Markdown (DOMPurify + marked)
```

---

## 4. Multi-Agent LangGraph State Machine

The backend orchestrates 5 nodes over a shared `AgentState` (`task`, `messages`, `plan`, `research_notes`, `research_rounds`, `draft`, `final_output`, `next_agent`, `approval_status`, `approval_feedback`, `revision_count`):

```mermaid
flowchart TD
    START(["1. You Ask a Question"]) --> supervisor{"2. Manager (Supervisor)\nDecides what to do next"}

    supervisor -- "Need more facts\n(up to 4 rounds)" --> researcher["3. Fact-Finder (Researcher)\nSearches Web, PDFs, or DB"]
    researcher -- "Sends notes back" --> supervisor

    supervisor -- "Enough facts gathered" --> writer["4. Author (Writer)\nWrites clear Markdown guide"]
    writer --> deliver["5. Saver (Deliver)\nSaves output & sends to UI"]
    deliver --> DONE(["6. Answer Shown on Screen"])
```

### How Each Node Works
1. **Supervisor (`supervisor_node`):** Reads compact 500-char digests of recent `research_notes` and `research_rounds`. Outputs `SupervisorDecision(next_agent, instructions)` with automatic retry + fallback if Groq tool validation fails.
2. **Researcher (`researcher_node`):** Bound to `web_search`, `pdf_reader`, and `database_query`. Executes all requested tool calls, catches tool errors gracefully, increments `research_rounds`, and appends findings to `research_notes`.
3. **Writer (`writer_node`):** Synthesizes all `research_notes` into a structured GitHub Flavored Markdown guide (`max_tokens=4096`) with comparison tables and a mandatory **`### Sources & References`** section.
4. **Deliver (`deliver_node`):** Writes the final JSON deliverable to `outputs/final_deliverable_<timestamp>_<uuid>.json` and returns `final_output`.

---

## 5. Database Schema (`app.db` & `checkpoints.sqlite`)

```mermaid
erDiagram
    USERS ||--o{ USER_THREADS : "owns"
    USERS ||--o{ DOCUMENTS : "uploads"
    PROJECTS ||--o{ METRICS : "tracks"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string created_at
    }
    USER_THREADS {
        string thread_id PK
        int user_id FK
        string title
        string created_at
    }
    DOCUMENTS {
        int id PK
        int user_id FK
        string filename
        string original_name
        string file_path
        int size_bytes
        string uploaded_at
    }
    PROJECTS {
        int id PK
        string name
        string status
        string owner
        string updated_at
    }
    METRICS {
        int id PK
        int project_id FK
        string metric_name
        float metric_value
        string recorded_at
    }
```

* **`checkpoints.sqlite`:** Managed automatically by LangGraph's `AsyncSqliteSaver` (`checkpoints` and `writes` tables) so thread state persists across restarts. Deleting a thread via `DELETE /api/chat/{thread_id}` cleans both `app.db` (`user_threads`) and `checkpoints.sqlite`.

---

## 6. Security & Defense-in-Depth Layers

| Layer | Protection Implemented |
| :--- | :--- |
| **Authentication** | `bcrypt` password hashing + HS256 JWT tokens (`POST /api/auth/register`, `/login`, `/me`). |
| **Authorization** | Every `/api/chat/*`, `/api/upload`, and `/api/documents*` route enforces `user_id` ownership (`401`/`403`/`404`). |
| **PDF Upload Security** | 15 MB size cap (`413`), `%PDF-` magic-byte check (`400`), ClamAV `clamd` stream scan, and `os.path.realpath` + `commonpath` containment in `uploads/user_<id>/`. |
| **SQL Tool Isolation** | `database_query` blocks `users`, `user_threads`, `documents`, `sqlite_master`, and write keywords, and connects in read-only URI mode (`?mode=ro`). |
| **Prompt Injection Defense** | `web_search` and `pdf_reader` outputs are wrapped in `<untrusted_source>` tags; system prompts instruct LLMs to treat them as data only and ignore embedded overrides. |
| **XSS Prevention** | Frontend `RichMarkdown` sanitizes all `marked.parse()` HTML through `DOMPurify.sanitize()`. |
| **CORS & Rate Limiting** | `CORS_ORIGINS` enforced from `.env`; sliding-window rate limits on `/api/auth/login`, `/api/auth/register`, and `/api/chat/start`. |

---

## 7. Running & Testing

* **Local Development (One Command):**
  ```powershell
  .\start.ps1
  ```
* **Docker Compose (Backend + Frontend + ClamAV):**
  ```powershell
  docker compose up --build -d
  ```
* **Run Security & API Unit Tests:**
  ```powershell
  .\venv\Scripts\python.exe -m unittest discover -s tests -v
  ```
