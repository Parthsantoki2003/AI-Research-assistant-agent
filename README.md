# Briefline — One-Line AI Research & Guide Studio

> **Start with one sentence. Get a clear, structured, citation-backed guide.**

**Briefline** is a full-stack, multi-agent AI assistant built with **FastAPI**, **LangGraph**, **React (Vite)**, **Groq**, and **Tavily**. It transforms anything from a simple one-line everyday question or prompt idea into a well-structured, exportable Markdown guide—while scaling seamlessly to multi-round web research, PDF document analysis, and internal SQLite metrics synthesis.

All operations are secured with **JWT authentication & per-user data isolation**, streamed live over **Server-Sent Events (SSE)**, persisted via a **WAL-mode SQLite checkpointer**, and traced end-to-end with **Langfuse**.

---

## ✨ Key Capabilities

* **One-Line Idea to Structured Guide:** Enter a single sentence (a daily problem, study goal, prompt to refine, or technical comparison) and receive an organized Markdown guide with headings, tables, checklists, and actionable takeaways.
* **Autonomous Multi-Agent Pipeline (LangGraph):** A cyclic `Supervisor → Researcher → Writer → Deliver` workflow plans research, runs up to 4 evidence-gathering rounds, and synthesizes a polished final output.
* **Live Web Intelligence (Tavily):** Performs real-time web searches (`search_depth="advanced"`) and automatically includes clickable **Sources & References** citations.
* **User-Scoped PDF Library:** Upload PDFs directly from the browser (`POST /api/upload`), manage stored documents in SQLite (`app.db`), attach them to prompts, and permanently delete files from both database and disk.
* **Read-Only SQLite Analytics:** Safely queries local structured data (`projects` and `metrics` in `app.db`) with strict `SELECT`-only sanitization.
* **JWT Authentication & Security:** Full Register / Login / Session verification using `bcrypt` password hashing and HS256 JWT tokens, isolating threads and uploaded PDFs per user.
* **Real-Time Process Narration & Markdown Reader:** Streams node transitions and tokens via SSE, translating backend steps into human-friendly progress updates and rendering GitHub Flavored Markdown (`marked`) with one-click copy and `.md` export.
* **Persistent State & Observability:** Uses SQLite in WAL mode (`checkpoints.sqlite`) to survive server reloads without Windows file-locking issues, and integrates **Langfuse** (`@traced_tool`) for nested LLM + tool telemetry.

---

## 💡 Use Cases

| Category | Example Prompt | Output |
| :--- | :--- | :--- |
| **Prompt Refinement** | *"Turn a rough idea for a habit-tracking app into a detailed AI prompt."* | Structured product spec with features, UI layout, and edge cases. |
| **Study & Productivity** | *"Create a 14-day smart exam prep plan using active recall."* | Day-by-day schedule, study techniques, and time-blocking table. |
| **Document Q&A** | *"Summarize the architecture and API endpoints in the attached PDF."* | Concise technical breakdown extracted from up to 30 PDF pages. |
| **Tech & Market Research** | *"Compare LangGraph, CrewAI, and AutoGen for production agents."* | Side-by-side comparison table, trade-offs, and cited sources. |

---

## 🧭 System Architecture

```mermaid
flowchart TD
    START([Start]) --> supervisor{Supervisor Node}
    supervisor -- "needs info (max 4 rounds)" --> researcher[Researcher Node]
    supervisor -- "ready to write" --> writer[Writer Node]
    supervisor -- "done" --> END([End])

    researcher --> supervisor
    writer --> deliver[Deliver Node]
    deliver --> END

    subgraph Tools
        web_search[Tavily Web Search]
        pdf_reader[PDF Reader]
        db_query[Read-Only SQLite Query]
        file_writer[JSON Deliverable Writer]
    end

    researcher -.-> web_search
    researcher -.-> pdf_reader
    researcher -.-> db_query
    deliver -.-> file_writer
```

*(Note: A `human_approval` HITL node using LangGraph `interrupt()` is also implemented in [main.py](main.py) and supported in the React UI if you wish to re-enable editorial approval before delivery.)*

---

## 📁 Project Structure

```text
.
├── main.py                  # FastAPI server, JWT auth, LangGraph pipeline, SSE & tools
├── db_seed.py               # Initializes app.db schema (users, documents, projects, metrics)
├── requirements.txt         # Python dependencies
├── start.ps1                # One-command PowerShell launcher (backend + frontend)
├── start.bat                # Windows double-click wrapper for start.ps1
├── .env                     # API keys & configuration (not committed)
└── agent-ui/
    ├── index.html           # Typography (Plus Jakarta Sans, JetBrains Mono)
    ├── package.json         # React + Vite + marked dependencies
    └── src/
        ├── App.jsx          # Split-screen Auth UI, Studio workspace, SSE client & Markdown viewer
        └── App.css          # Hybrid obsidian-sidebar + crisp-white workspace theme
```

---

## 🛠️ Tech Stack

* **Backend:** FastAPI, LangGraph, LangChain Groq (`ChatGroq`), Tavily (`tavily-python`), `pypdf`, `sse-starlette`, `PyJWT`, `bcrypt`, SQLite (WAL mode)
* **Frontend:** React 18, Vite 5, `marked` (GFM Markdown renderer), Vanilla CSS
* **Observability:** Langfuse (`CallbackHandler` + `@observe`)

---

## ⚙️ Environment Variables

Create a `.env` file in the project root:

| Variable | Description | Default / Example | Required |
| :--- | :--- | :--- | :---: |
| `GROQ_API_KEY` | API key for Groq Cloud | `gsk_...` | Yes |
| `GROQ_MODEL` | Groq model ID | `qwen/qwen3.8-27b` | No |
| `TAVILY_API_KEY` | API key for Tavily web search | `tvly-...` | Yes |
| `JWT_SECRET_KEY` | Secret key for signing JWT tokens | Auto-generated if unset | Recommended |
| `JWT_EXPIRE_MINUTES` | JWT token lifetime in minutes | `1440` (24 hours) | No |
| `LANGFUSE_PUBLIC_KEY` | Langfuse public key | `pk-lf-...` | No |
| `LANGFUSE_SECRET_KEY` | Langfuse secret key | `sk-lf-...` | No |
| `LANGFUSE_HOST` | Langfuse server URL | `https://cloud.langfuse.com` | No |
| `DATABASE_PATH` | SQLite path for users, docs & metrics | `./app.db` | No |
| `CHECKPOINT_DB_PATH` | SQLite path for LangGraph checkpoints | `./checkpoints.sqlite` | No |
| `OUTPUT_DIR` | Directory for delivered JSON outputs | `./outputs` | No |
| `UPLOAD_DIR` | Directory for user-uploaded PDFs | `./uploads` | No |
| `CORS_ORIGINS` | Allowed frontend origin | `http://localhost:5173` | No |

---

## 🚀 Installation & Setup

### Prerequisites
* **Python 3.10+**
* **Node.js 18+** and **npm**

### 1. Backend Setup
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python db_seed.py
```

### 2. Frontend Setup
```powershell
cd agent-ui
npm install
cd ..
```

### 3. Run Both Servers at Once
Use the included launcher script from the project root:
```powershell
.\start.ps1
```
Or double-click **`start.bat`** on Windows.

* **Frontend Studio:** `http://localhost:5173`
* **Backend API & Swagger Docs:** `http://127.0.0.1:8000/docs`

*(To run manually in separate terminals: `.\venv\Scripts\uvicorn.exe main:app --reload` and `cd agent-ui; npm run dev`.)*

---

## 📡 API Reference

All `/api/chat/*`, `/api/upload`, and `/api/documents*` endpoints require an `Authorization: Bearer <token>` header.

### Authentication
* `POST /api/auth/register` — Register a new user (`{ name, email, password }`) and receive a JWT.
* `POST /api/auth/login` — Authenticate (`{ email, password }`) and receive a JWT.
* `GET /api/auth/me` — Return the authenticated user's profile.

### Research Pipeline (SSE)
* `POST /api/chat/start` — Start a new thread (`{ task, thread_id? }`) and stream `node_start`, `node_end`, `tool_start`, `tool_end`, `token`, `interrupt`, and `final` events.
* `POST /api/chat/resume` — Resume a paused HITL thread (`{ thread_id, decision, feedback }`).
* `GET /api/chat/{thread_id}/state` — Inspect the current state snapshot of a user-owned thread.

### Document Management
* `POST /api/upload` — Upload a `.pdf` file (`multipart/form-data`), save under `./uploads/user_<id>/`, and register in `app.db`.
* `GET /api/documents` — List all PDFs uploaded by the current user.
* `DELETE /api/documents/{filename}` — Permanently remove a document from `app.db` and disk.

### Health Check
* `GET /healthz` — Public health endpoint (`{ "status": "ok" }`).
