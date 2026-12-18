import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import DOMPurify from "dompurify";
import { marked } from "marked";
import "./App.css";

const API_ROOT = import.meta.env.VITE_API_URL || "";
const API_BASE = `${API_ROOT}/api/chat`;
const TOKEN_KEY = "briefline_auth_token";

/* Crisp UI Icons */
function BrandMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
      <path d="M6 3v4M4 5h4" />
      <circle cx="6" cy="5" r="0.5" fill="currentColor" />
      <line x1="11" y1="6" x2="20" y2="6" />
      <line x1="4" y1="12" x2="20" y2="12" />
      <line x1="4" y1="17" x2="15" y2="17" />
      <path d="M18 15l2 2-2 2" />
    </svg>
  );
}

function IconPaperclip() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48" />
    </svg>
  );
}

function IconFile() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
      <polyline points="14 2 14 8 20 8" />
    </svg>
  );
}

function IconTrash() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    </svg>
  );
}

function IconSun() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
    </svg>
  );
}

function IconMoon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
    </svg>
  );
}

function IconLogOut() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <polyline points="16 17 21 12 16 7" />
      <line x1="21" y1="12" x2="9" y2="12" />
    </svg>
  );
}

function IconCheck({ size = 12 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

function IconSearch() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="7" />
      <line x1="20" y1="20" x2="16.65" y2="16.65" />
    </svg>
  );
}

function IconDatabase() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <ellipse cx="12" cy="5" rx="9" ry="3" />
      <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" />
      <path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3" />
    </svg>
  );
}

function IconShieldCheck() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <polyline points="9 12 11 14 15 10" />
    </svg>
  );
}

function IconAlert() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="8" x2="12" y2="12" />
      <line x1="12" y1="16" x2="12.01" y2="16" />
      <circle cx="12" cy="12" r="10" />
    </svg>
  );
}

function IconChevronDown({ rotated = false }) {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{
        transition: "transform 0.2s ease",
        transform: rotated ? "rotate(180deg)" : "rotate(0deg)",
      }}
    >
      <polyline points="6 9 12 15 18 9" />
    </svg>
  );
}

marked.setOptions({
  gfm: true,
  breaks: true,
});

const WORKFLOW_STAGES = [
  {
    id: "supervisor",
    label: "Understand Idea",
    desc: "Breaking down your prompt",
  },
  {
    id: "researcher",
    label: "Gather Insights",
    desc: "Checking live sources & docs",
  },
  {
    id: "writer",
    label: "Draft Guide",
    desc: "Structuring clear steps",
  },
  {
    id: "deliver",
    label: "Ready to Read",
    desc: "Formatted & exportable",
  },
];

const QUICK_IDEAS = [
  {
    tag: "Prompt",
    label: "Expand a simple idea into a detailed AI prompt",
    prompt:
      "Take a rough one-line idea for building a personal habit-tracking web app and turn it into a detailed, structured, production-ready AI prompt with features, UI layout, and edge cases.",
  },
  {
    tag: "Study",
    label: "2-week smart exam preparation plan",
    prompt:
      "Create a practical, high-yield 14-day study strategy for mastering tough technical college exams with active recall, spaced repetition, and minimal burnout.",
  },
  {
    tag: "Health",
    label: "Beginner daily nutrition & energy routine",
    prompt:
      "Design a simple, science-backed daily meal and hydration plan for busy students or professionals looking to improve focus, stamina, and overall fitness.",
  },
  {
    tag: "Career",
    label: "Standout tech portfolio & interview checklist",
    prompt:
      "Outline a step-by-step action plan for structuring a developer portfolio, showcasing real projects, and preparing for technical interviews efficiently.",
  },
];

/* ==========================================================================
   HUMAN-FRIENDLY NARRATION HELPERS (NO INTERNAL CODE LEAKS)
   ========================================================================== */

function describeToolAction(toolName, args, isDone) {
  if (toolName === "web_search") {
    const topic = args?.query ? `"${args.query}"` : "live web publications & market sources";
    return isDone
      ? `Gathered live web insights on ${topic}`
      : `Searching the live web for ${topic}…`;
  }
  if (toolName === "database_query") {
    return isDone
      ? "Cross-referenced structured analytical data"
      : "Checking structured analytical records…";
  }
  return isDone ? "Completed research verification step" : "Gathering supporting evidence…";
}

function formatActivityStep(step) {
  if (step.tool === "web_search") {
    const query =
      step.args?.query ||
      (step.label || "")
        .replace(/^(Gathered live web insights on|Searching the live web for)\s*/i, "")
        .replace(/^["“]|["”…]$/g, "")
        .trim();
    return {
      kind: "search",
      tag: "Web Search",
      text: query || "Live web publications & market sources",
    };
  }
  if (step.tool === "pdf_reader") {
    const file = step.args?.file_path || "Uploaded PDF document";
    return {
      kind: "pdf",
      tag: "PDF Reader",
      text: file,
    };
  }
  if (step.tool === "database_query") {
    return {
      kind: "database",
      tag: "Data Lookup",
      text: step.args?.sql || step.args?.query || "Structured analytical records",
    };
  }
  if (step.tool === "structured_file_writer") {
    return {
      kind: "export",
      tag: "Deliverable",
      text: step.status === "done" || step.done ? "Saved final report output" : "Saving final report output…",
    };
  }
  return {
    kind: "verify",
    tag: "Research Step",
    text: step.label || "Supporting research step",
  };
}

function getLiveProcessHeadline(activeNode, activeTool, pendingApproval, hasFinal) {
  if (pendingApproval) {
    return {
      title: "Draft Ready for Your Editorial Review",
      subtitle:
        "Please review the synthesized report below and either approve it or request specific refinements.",
    };
  }
  if (hasFinal) {
    return {
      title: "Research Complete & Published",
      subtitle:
        "All sources have been analyzed and synthesized into your final structured report below.",
    };
  }
  if (activeTool) {
    return {
      title: describeToolAction(activeTool.tool, activeTool.args, false),
      subtitle: "Cross-referencing reliable live sources to ensure factual accuracy.",
    };
  }
  switch (activeNode) {
    case "supervisor":
      return {
        title: "Analyzing Your Request & Planning Research Strategy…",
        subtitle:
          "Determining the best search angles and analytical structure for your topic.",
      };
    case "researcher":
      return {
        title: "Investigating Live Web Sources & Collecting Evidence…",
        subtitle:
          "Scanning current publications, industry benchmarks, and authoritative insights.",
      };
    case "writer":
      return {
        title: "Synthesizing Findings into a Structured Report…",
        subtitle:
          "Organizing key takeaways, comparisons, and recommendations in real time.",
      };
    case "deliver":
      return {
        title: "Finalizing & Formatting Your Report…",
        subtitle: "Polishing layout and preparing exportable formats.",
      };
    default:
      return {
        title: "Preparing Research Studio…",
        subtitle: "Initializing multi-stage analysis.",
      };
  }
}

/* ==========================================================================
   SSE STREAM HELPER
   ========================================================================== */

async function streamPost(url, body, onEvent, signal, token, onUnauthorized) {
  try {
    const headers = { "Content-Type": "application/json" };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    const res = await fetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      signal,
    });

    if (res.status === 401) {
      onUnauthorized?.();
      onEvent({ type: "error", message: "Your session has expired. Please sign in again." });
      return;
    }

    if (!res.ok) {
      const errText = await res.text();
      let friendlyMsg = `Service returned status ${res.status}`;
      try {
        const parsed = JSON.parse(errText);
        if (typeof parsed?.detail === "string") {
          friendlyMsg = parsed.detail;
        } else if (Array.isArray(parsed?.detail) && parsed.detail.length > 0) {
          friendlyMsg = parsed.detail[0]?.msg || friendlyMsg;
        }
      } catch (_) {
        if (errText && errText.length < 300) friendlyMsg = errText;
      }
      onEvent({ type: "error", message: friendlyMsg });
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (value) {
        buffer += decoder.decode(value, { stream: true });
      }

      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        if (!frame.trim()) continue;
        const dataLine = frame.split(/\r?\n/).find((l) => l.startsWith("data:"));
        if (!dataLine) continue;

        try {
          const parsed = JSON.parse(dataLine.slice(5).trim());
          onEvent(parsed);
        } catch (_) {
          console.warn("Briefline: failed to parse SSE frame:", dataLine.slice(0, 200));
          onEvent({ type: "error", message: "Received invalid data from the research stream." });
        }
      }

      if (done) {
        if (buffer.trim()) {
          const dataLine = buffer.split(/\r?\n/).find((l) => l.startsWith("data:"));
          if (dataLine) {
            try {
              const parsed = JSON.parse(dataLine.slice(5).trim());
              onEvent(parsed);
            } catch (_) {}
          }
        }
        break;
      }
    }
  } catch (err) {
    if (err.name !== "AbortError") {
      onEvent({ type: "error", message: err.message });
    }
  }
}

/* ==========================================================================
   RICH MARKDOWN RENDERER (USING MARKED GFM)
   ========================================================================== */

function RichMarkdown({ content }) {
  const html = useMemo(() => {
    if (!content) return "";
    return DOMPurify.sanitize(marked.parse(content));
  }, [content]);

  return (
    <div
      className="editorial-markdown"
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

/* ==========================================================================
   LANDING PAGE (GLASSMORPHIC EDITORIAL)
   ========================================================================== */

function LandingPage({ onEnterStudio }) {
  return (
    <div className="landing-root">
      <div className="ambient-canvas">
        <div className="orb-bg orb-1" />
        <div className="orb-bg orb-2" />
        <div className="orb-bg orb-3" />
      </div>

      <div className="landing-layer">
        <nav className="landing-nav">
          <div className="landing-container landing-nav-inner">
            <div className="landing-brand">
              <div className="brand-orb">
                <BrandMark />
              </div>
              <span>BRIEFLINE</span>
            </div>
            <div className="landing-links">
              <a href="#how-it-works">How It Works</a>
              <a href="#capabilities">Capabilities</a>
              <button
                type="button"
                className="landing-btn landing-btn-primary"
                onClick={onEnterStudio}
              >
                Open Studio
              </button>
            </div>
          </div>
        </nav>

        <header className="landing-hero landing-container">
          <div className="landing-eyebrow">
            <span className="landing-eyebrow-dot" />
            <span>One Sentence to Complete Guide</span>
          </div>
          <h1>
            Start with one line. Get a <span>structured</span> solution.
          </h1>
          <p>
            Briefline turns any simple idea, everyday question, or complex research topic
            into a clear, citation-backed Markdown guide using a multi-agent AI pipeline.
          </p>
          <div className="landing-hero-actions">
            <button
              type="button"
              className="landing-btn landing-btn-primary"
              onClick={onEnterStudio}
            >
              Launch Briefline
            </button>
            <a href="#how-it-works" className="landing-btn landing-btn-outline">
              See How It Works
            </a>
          </div>
        </header>

        <section id="how-it-works" className="landing-section landing-container">
          <h2 className="landing-section-title">How Briefline Works</h2>
          <p className="landing-section-sub">
            Go from a quick one-line thought to a complete, ready-to-use guide in five simple steps.
          </p>
          <div className="landing-steps-grid">
            <div className="landing-card">
              <div className="landing-step-num">1</div>
              <h3>Type One Line</h3>
              <p>Enter any simple question, rough idea, or prompt you want to improve—no special formatting needed.</p>
            </div>
            <div className="landing-card">
              <div className="landing-step-num">2</div>
              <h3>Understands Your Goal</h3>
              <p>Briefline figures out what you&apos;re looking for and decides whether to search the web or check your PDFs.</p>
            </div>
            <div className="landing-card">
              <div className="landing-step-num">3</div>
              <h3>Finds Real Facts</h3>
              <p>It pulls up-to-date information from reliable web pages and any PDF document you attached.</p>
            </div>
            <div className="landing-card">
              <div className="landing-step-num">4</div>
              <h3>Builds Your Guide</h3>
              <p>Everything is organized into clear steps, comparison tables, and clickable source links.</p>
            </div>
            <div className="landing-card">
              <div className="landing-step-num">5</div>
              <h3>Read &amp; Save</h3>
              <p>Read your finished guide in a clean view, copy it in one click, or download it for later.</p>
            </div>
          </div>
        </section>

        <section id="capabilities" className="landing-section landing-container">
          <h2 className="landing-section-title">Built for Everyday Clarity &amp; Deep Work</h2>
          <p className="landing-section-sub">
            Private, fast, and transparent from your first question to the final document.
          </p>
          <div className="landing-features-grid">
            <div className="landing-card">
              <h3>Live Web + PDF Library</h3>
              <p>Combine up-to-date internet answers with your own uploaded PDFs stored securely per user account.</p>
            </div>
            <div className="landing-card">
              <h3>Real-Time Progress</h3>
              <p>Watch each stage progress live with human-friendly status updates—no black-box waiting.</p>
            </div>
            <div className="landing-card">
              <h3>Protected Workspace</h3>
              <p>Your account, saved guides, and uploaded PDFs are isolated with JWT auth and virus scanning.</p>
            </div>
          </div>
        </section>

        <div className="landing-container">
          <div className="landing-cta-box">
            <h2>Ready to turn one sentence into a clear plan?</h2>
            <p>Sign in to your Briefline workspace and generate your first guide in seconds.</p>
            <button
              type="button"
              className="landing-btn landing-btn-primary"
              onClick={onEnterStudio}
            >
              Get Started Free
            </button>
          </div>
        </div>

        <footer className="landing-footer">
          <div className="landing-container">
            Briefline · Powered by FastAPI, LangGraph, Groq &amp; Tavily
          </div>
        </footer>
      </div>
    </div>
  );
}

/* ==========================================================================
   AUTHENTICATION SCREEN (REGISTER & LOGIN)
   ========================================================================== */

function AuthScreen({ onAuthSuccess }) {
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const endpoint = mode === "register" ? "/api/auth/register" : "/api/auth/login";
      const payload =
        mode === "register" ? { name, email, password } : { email, password };

      const res = await fetch(`${API_ROOT}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg =
          typeof data.detail === "string"
            ? data.detail
            : Array.isArray(data.detail)
            ? data.detail.map((d) => d.msg).join(", ")
            : "Authentication failed.";
        throw new Error(msg);
      }

      onAuthSuccess(data.access_token, data.user, rememberMe);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-split">
      {/* Left Dark Studio Showcase */}
      <section className="auth-hero-pane">
        <div className="auth-hero-brand">
          <div className="brand-orb">
            <BrandMark />
          </div>
          <div>
            <h1 className="auth-hero-brand-title">BRIEFLINE</h1>
            <p className="auth-hero-brand-sub">One-Line Guide &amp; Research Studio</p>
          </div>
        </div>

        <div className="auth-hero-center">
          <div className="auth-status-pill">
            <span className="auth-status-dot" />
            <span>Multi-Agent Pipeline Operational</span>
          </div>

          <h2 className="auth-hero-heading">
            Turn complex questions into <span>decision-ready</span> reports.
          </h2>

          <p className="auth-hero-copy">
            Type any one-line idea, everyday question, or complex topic—and get a clear,
            well-structured guide backed by live web sources and your uploaded PDFs.
          </p>
        </div>

        <div className="auth-hero-stats">
          <div>
            <div className="auth-stat-label">Architecture</div>
            <div className="auth-stat-value">Multi-Agent</div>
          </div>
          <div>
            <div className="auth-stat-label">Knowledge</div>
            <div className="auth-stat-value">Web + PDF</div>
          </div>
          <div>
            <div className="auth-stat-label">Streaming</div>
            <div className="auth-stat-value accent">Real-Time SSE</div>
          </div>
        </div>
      </section>

      {/* Right Clean Access Panel */}
      <section className="auth-form-pane">
        <div className="auth-form-box">
          <div>
            <p className="auth-eyebrow">Secure Workspace Access</p>
            <h2 className="auth-title">
              {mode === "login" ? "Sign in to continue." : "Create your account."}
            </h2>
            <p className="auth-subtitle">
              {mode === "login"
                ? "Use your credentials to access Briefline."
                : "Register to start generating and saving guides."}
            </p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit}>
            {mode === "register" && (
              <div className="auth-field">
                <label className="auth-label">
                  Full Name <span className="auth-label-req">*</span>
                </label>
                <input
                  type="text"
                  className="auth-input"
                  placeholder="Parth Santoki"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  minLength={2}
                />
              </div>
            )}

            <div className="auth-field">
              <label className="auth-label">
                Email <span className="auth-label-req">*</span>
              </label>
              <input
                type="email"
                className="auth-input"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="auth-field">
              <label className="auth-label">
                Password <span className="auth-label-req">*</span>
              </label>
              <div className="auth-input-wrap">
                <input
                  type={showPassword ? "text" : "password"}
                  className="auth-input has-toggle"
                  placeholder={mode === "register" ? "At least 6 characters" : "Enter your password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={6}
                />
                <button
                  type="button"
                  className="auth-eye-btn"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>
            </div>

            {mode === "login" && (
              <div className="auth-row-meta">
                <label className="auth-remember">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                  />
                  <span>Remember me</span>
                </label>
              </div>
            )}

            {error && <div className="auth-error">{error}</div>}

            <button type="submit" className="auth-submit-btn" disabled={submitting}>
              {submitting
                ? mode === "register"
                  ? "Creating account…"
                  : "Signing in…"
                : mode === "register"
                ? "Create Briefline Account"
                : "Sign in to Briefline"}
            </button>
          </form>

          <div className="auth-switch">
            {mode === "login" ? (
              <>
                Don&apos;t have an account?{" "}
                <button
                  type="button"
                  className="auth-switch-btn"
                  onClick={() => {
                    setMode("register");
                    setError("");
                  }}
                >
                  Register
                </button>
              </>
            ) : (
              <>
                Already have an account?{" "}
                <button
                  type="button"
                  className="auth-switch-btn"
                  onClick={() => {
                    setMode("login");
                    setError("");
                  }}
                >
                  Sign in
                </button>
              </>
            )}
          </div>

          <div className="auth-security-foot">
            <span>Protected session · JWT + bcrypt encrypted</span>
          </div>
        </div>
      </section>
    </div>
  );
}

/* ==========================================================================
   MAIN STUDIO COMPONENT
   ========================================================================== */

export default function App() {
  const [theme, setTheme] = useState("light");
  const [serviceOnline, setServiceOnline] = useState(true);

  const [token, setToken] = useState(
    () => localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY) || ""
  );
  const [currentUser, setCurrentUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [showAuth, setShowAuth] = useState(false);

  const [promptInput, setPromptInput] = useState("");
  const [depth, setDepth] = useState("medium");
  const [followUpInput, setFollowUpInput] = useState("");
  const [activeQuery, setActiveQuery] = useState("");
  const [threadId, setThreadId] = useState(null);
  const [isRunning, setIsRunning] = useState(false);

  const [activeNode, setActiveNode] = useState(null);
  const [completedNodes, setCompletedNodes] = useState([]);
  const [activeTool, setActiveTool] = useState(null);
  const [journeySteps, setJourneySteps] = useState([]);
  const [activityExpanded, setActivityExpanded] = useState(true);

  const [streamedDraft, setStreamedDraft] = useState("");
  const [pendingApproval, setPendingApproval] = useState(null);
  const [finalOutput, setFinalOutput] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [feedbackInput, setFeedbackInput] = useState("");
  const [copied, setCopied] = useState(false);

  const [history, setHistory] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [sidebarTab, setSidebarTab] = useState("inquiries"); // "inquiries" | "documents"
  const [isDeletingDoc, setIsDeletingDoc] = useState(null);
  const [attachedFile, setAttachedFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);
  const abortRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const handleLogout = useCallback(() => {
    abortRef.current?.abort();
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    setToken("");
    setCurrentUser(null);
    setDocuments([]);
    setHistory([]);
    setAttachedFile(null);
    setActiveQuery("");
    setThreadId(null);
    setFinalOutput("");
    setPendingApproval(null);
    setIsRunning(false);
  }, []);

  const handleAuthSuccess = useCallback((accessToken, user, remember = true) => {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    if (remember) {
      localStorage.setItem(TOKEN_KEY, accessToken);
    } else {
      sessionStorage.setItem(TOKEN_KEY, accessToken);
    }
    setToken(accessToken);
    setCurrentUser(user);
    setAuthChecked(true);
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (!token) {
      setCurrentUser(null);
      setAuthChecked(true);
      return;
    }
    fetch(`${API_ROOT}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (!res.ok) throw new Error("Unauthorized");
        return res.json();
      })
      .then((user) => {
        if (!cancelled) {
          setCurrentUser(user);
          setAuthChecked(true);
        }
      })
      .catch(() => {
        if (!cancelled) {
          localStorage.removeItem(TOKEN_KEY);
          sessionStorage.removeItem(TOKEN_KEY);
          setToken("");
          setCurrentUser(null);
          setAuthChecked(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const fetchDocuments = useCallback(async () => {
    if (!token) return;
    try {
      const res = await fetch(`${API_ROOT}/api/documents`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        handleLogout();
        return;
      }
      if (res.ok) {
        const data = await res.json();
        setDocuments(data);
      }
    } catch (err) {
      console.warn("Failed to fetch documents", err);
    }
  }, [token, handleLogout]);

  useEffect(() => {
    if (!currentUser || !token) return;
    fetchDocuments();
    fetch(`${API_ROOT}/api/chat/threads`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => (r.ok ? r.json() : []))
      .then((rows) => {
        if (Array.isArray(rows) && rows.length > 0) {
          setHistory(
            rows.map((t) => ({
              threadId: t.thread_id,
              query: t.title,
              statusLabel: "Saved",
              completedNodes: ["supervisor", "researcher", "writer", "deliver"],
              journeySteps: [],
              streamedDraft: "",
              pendingApproval: null,
              finalOutput: "",
              timestamp: new Date(t.created_at).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              }),
            }))
          );
        }
      })
      .catch(() => {});
  }, [currentUser, token, fetchDocuments]);

  useEffect(() => {
    let mounted = true;
    const checkHealth = () => {
      fetch(`${API_ROOT}/healthz`)
        .then((r) => {
          if (mounted) setServiceOnline(r.ok);
        })
        .catch(() => {
          if (mounted) setServiceOnline(false);
        });
    };
    checkHealth();
    const timer = setInterval(checkHealth, 30000);
    window.addEventListener("focus", checkHealth);
    return () => {
      mounted = false;
      clearInterval(timer);
      window.removeEventListener("focus", checkHealth);
    };
  }, [currentUser]);

  // Persist completed or active runs in sidebar history
  useEffect(() => {
    if (!threadId || !activeQuery) return;
    setHistory((prev) => {
      const statusLabel = isRunning
        ? "In Progress"
        : pendingApproval
        ? "Awaiting Review"
        : finalOutput
        ? "Completed"
        : "Saved";

      const snapshot = {
        threadId,
        query: activeQuery,
        statusLabel,
        completedNodes,
        journeySteps,
        streamedDraft,
        pendingApproval,
        finalOutput,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      const exists = prev.some((item) => item.threadId === threadId);
      if (exists) {
        return prev.map((item) =>
          item.threadId === threadId
            ? {
                ...snapshot,
                query: item.query || snapshot.query,
                timestamp: item.timestamp || snapshot.timestamp,
              }
            : item
        );
      }
      return [snapshot, ...prev];
    });
  }, [
    threadId,
    activeQuery,
    isRunning,
    completedNodes,
    journeySteps,
    pendingApproval,
    finalOutput,
  ]);

  const handleEvent = useCallback((evt) => {
    if (evt.type === "node_start") {
      if (evt.node === "__thread__") {
        setThreadId(evt.data?.thread_id || null);
        return;
      }
      setActiveNode(evt.node);
      if (evt.node === "writer") {
        setStreamedDraft("");
      }
      return;
    }

    if (evt.type === "node_end") {
      setCompletedNodes((prev) => (prev.includes(evt.node) ? prev : [...prev, evt.node]));
      return;
    }

    if (evt.type === "tool_start") {
      const stepId = evt.run_id || `${Date.now()}-${Math.random()}`;
      setActiveTool({ id: stepId, runId: evt.run_id || null, tool: evt.tool, args: evt.args });
      setJourneySteps((prev) => [
        ...prev,
        {
          id: stepId,
          runId: evt.run_id || null,
          label: describeToolAction(evt.tool, evt.args, false),
          status: "running",
          done: false,
          error: null,
          tool: evt.tool,
          args: evt.args,
        },
      ]);
      return;
    }

    if (evt.type === "tool_end" || evt.type === "tool_error") {
      setActiveTool(null);
      const isFailed = evt.type === "tool_error" || evt.ok === false;
      const errDetail = isFailed ? evt.error || "Tool execution failed" : null;

      setJourneySteps((prev) => {
        const copy = [...prev];
        let matchIdx = -1;

        if (evt.run_id) {
          matchIdx = copy.findIndex((s) => s.runId === evt.run_id);
        }
        if (matchIdx === -1) {
          matchIdx = copy.findIndex(
            (s) => s.tool === evt.tool && (s.status === "running" || (!s.status && !s.done))
          );
        }

        if (matchIdx !== -1) {
          copy[matchIdx] = {
            ...copy[matchIdx],
            status: isFailed ? "error" : "done",
            done: !isFailed,
            error: errDetail,
            label: isFailed
              ? `${copy[matchIdx].tool} failed`
              : describeToolAction(copy[matchIdx].tool, copy[matchIdx].args, true),
          };
        }
        return copy;
      });
      return;
    }

    if (evt.type === "token") {
      if (evt.node === "writer" && evt.text) {
        setStreamedDraft((prev) => prev + evt.text);
      }
      return;
    }

    if (evt.type === "interrupt") {
      const draft = evt.draft ?? evt.data?.draft ?? "";
      const task = evt.task ?? evt.data?.task ?? "";
      const revisionCount = evt.revision_count ?? evt.data?.revision_count ?? 0;

      setActiveNode("human_approval");
      setActiveTool(null);
      setPendingApproval({
        task,
        draft,
        revision_count: revisionCount,
      });
      if (draft) {
        setStreamedDraft(draft);
      }
      setIsRunning(false);
      return;
    }

    if (evt.type === "final") {
      setActiveNode(null);
      setActiveTool(null);
      setCompletedNodes((prev) => (prev.includes("deliver") ? prev : [...prev, "deliver"]));
      setJourneySteps((prev) =>
        prev.map((step) =>
          step.status === "running" || (!step.status && !step.done)
            ? {
                ...step,
                status: "error",
                done: false,
                error: step.error || "Did not finish before report generation",
              }
            : step
        )
      );
      setFinalOutput(evt.output || "");
      setPendingApproval(null);
      setIsRunning(false);
      return;
    }

    if (evt.type === "error") {
      setErrorMsg(evt.message || "An unexpected issue occurred while processing your request.");
      setActiveTool(null);
      setJourneySteps((prev) =>
        prev.map((step) =>
          step.status === "running" || (!step.status && !step.done)
            ? {
                ...step,
                status: "error",
                done: false,
                error: step.error || evt.message || "Interrupted by error",
              }
            : step
        )
      );
      setIsRunning(false);
    }
  }, []);

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setErrorMsg("Only PDF documents (.pdf) are supported.");
      return;
    }
    setIsUploading(true);
    setErrorMsg("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API_ROOT}/api/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      if (res.status === 401) {
        handleLogout();
        return;
      }
      if (!res.ok) {
        const errData = await res.json().catch(() => null);
        throw new Error(errData?.detail || `Upload failed with HTTP ${res.status}`);
      }
      const data = await res.json();
      setAttachedFile(data);
      await fetchDocuments();
      setSidebarTab("documents");
    } catch (err) {
      setErrorMsg(`Failed to upload PDF: ${err.message}`);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDeleteDocument = async (filename, e) => {
    e?.stopPropagation();
    if (!window.confirm(`Are you sure you want to permanently delete "${filename}" from the database and storage?`)) {
      return;
    }
    setIsDeletingDoc(filename);
    try {
      const res = await fetch(`${API_ROOT}/api/documents/${encodeURIComponent(filename)}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        handleLogout();
        return;
      }
      if (!res.ok) {
        const errData = await res.json().catch(() => null);
        throw new Error(errData?.detail || `Delete failed with HTTP ${res.status}`);
      }
      if (attachedFile?.filename === filename) {
        setAttachedFile(null);
      }
      await fetchDocuments();
    } catch (err) {
      setErrorMsg(`Failed to delete document: ${err.message}`);
    } finally {
      setIsDeletingDoc(null);
    }
  };

  const startResearch = async (customPrompt, includeAttachment = true, continueThreadId = null) => {
    let query = (customPrompt ?? promptInput).trim();
    if (!query || isRunning) return;

    if (includeAttachment && attachedFile) {
      query += ` (Reference document: ${attachedFile.file_path || attachedFile.filename})`;
    }

    if (continueThreadId) {
      setFollowUpInput("");
      setJourneySteps([]);
    } else {
      setPromptInput("");
      setThreadId(null);
      setJourneySteps([]);
    }
    setActiveQuery(query);
    setActiveNode("supervisor");
    setCompletedNodes([]);
    setActiveTool(null);
    setStreamedDraft("");
    setPendingApproval(null);
    setFinalOutput("");
    setErrorMsg("");
    setIsRunning(true);

    abortRef.current?.abort();
    abortRef.current = new AbortController();

    await streamPost(
      `${API_BASE}/start`,
      { task: query, thread_id: continueThreadId, depth },
      handleEvent,
      abortRef.current.signal,
      token,
      handleLogout
    );
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    startResearch(promptInput);
  };

  const handleStop = () => {
    abortRef.current?.abort();
    setIsRunning(false);
    setActiveNode(null);
    setActiveTool(null);
  };

  const handleReviewDecision = async (decision) => {
    if (!threadId || isRunning) return;
    const feedback = feedbackInput;
    setFeedbackInput("");
    setPendingApproval(null);
    setIsRunning(true);

    abortRef.current?.abort();
    abortRef.current = new AbortController();

    await streamPost(
      `${API_BASE}/resume`,
      { thread_id: threadId, decision, feedback },
      handleEvent,
      abortRef.current.signal,
      token,
      handleLogout
    );
  };

  const handleNewResearch = () => {
    if (isRunning) handleStop();
    setPromptInput("");
    setActiveQuery("");
    setThreadId(null);
    setActiveNode(null);
    setCompletedNodes([]);
    setActiveTool(null);
    setJourneySteps([]);
    setStreamedDraft("");
    setPendingApproval(null);
    setFinalOutput("");
    setAttachedFile(null);
    setErrorMsg("");
  };

  const handleLoadHistory = async (item) => {
    if (isRunning) return;
    setThreadId(item.threadId);
    setActiveQuery(item.query);
    setActiveNode(null);
    setCompletedNodes(item.completedNodes);
    setJourneySteps(item.journeySteps);
    setStreamedDraft(item.streamedDraft);
    setPendingApproval(item.pendingApproval);
    setFinalOutput(item.finalOutput);
    setErrorMsg("");

    if (!item.finalOutput && token) {
      try {
        const res = await fetch(`${API_ROOT}/api/chat/${item.threadId}/state`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (res.ok) {
          const data = await res.json();
          const vals = data.values || {};
          if (vals.final_output) setFinalOutput(vals.final_output);
          else if (vals.draft) setStreamedDraft(vals.draft);
        }
      } catch (_) {}
    }
  };

  const handleDeleteThread = async (tid, e) => {
    e?.stopPropagation();
    if (!token || isRunning) return;
    try {
      const res = await fetch(`${API_ROOT}/api/chat/${encodeURIComponent(tid)}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        handleLogout();
        return;
      }
      if (!res.ok) {
        const errData = await res.json().catch(() => null);
        throw new Error(errData?.detail || `Delete failed with HTTP ${res.status}`);
      }
      setHistory((prev) => prev.filter((item) => item.threadId !== tid));
      if (threadId === tid) {
        handleNewResearch();
      }
    } catch (err) {
      setErrorMsg(`Failed to delete inquiry: ${err.message}`);
    }
  };

  const reportMarkdown = finalOutput || pendingApproval?.draft || streamedDraft;
  const processHeadline = getLiveProcessHeadline(
    activeNode,
    activeTool,
    pendingApproval,
    Boolean(finalOutput)
  );

  const handleCopyReport = () => {
    if (!reportMarkdown) return;
    navigator.clipboard.writeText(reportMarkdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadReport = () => {
    if (!reportMarkdown) return;
    const blob = new Blob([reportMarkdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "Research_Report.md";
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!authChecked) {
    return (
      <div className="auth-shell">
        <div className="status-badge">
          <span className="pulse-dot busy" />
          <span>Verifying session…</span>
        </div>
      </div>
    );
  }

  if (!currentUser) {
    if (!showAuth) {
      return <LandingPage onEnterStudio={() => setShowAuth(true)} />;
    }
    return <AuthScreen onAuthSuccess={handleAuthSuccess} />;
  }

  return (
    <div className="studio-shell">
      {/* ====================================================================
          SIDEBAR: BRAND, RESEARCH ARCHIVE & KNOWLEDGE CAPABILITIES
          ==================================================================== */}
      <aside className="studio-sidebar">
        <div className="sidebar-header">
          <div className="brand-orb">
            <BrandMark />
          </div>
          <div>
            <h1 className="brand-name">BRIEFLINE</h1>
            <p className="brand-tagline">One-Line Guide Studio</p>
          </div>
        </div>

        <div className="sidebar-cta">
          <button
            type="button"
            className="btn-new-research"
            onClick={handleNewResearch}
            disabled={isRunning}
          >
            <span>+ New Research</span>
          </button>
        </div>

        <div className="sidebar-tabs">
          <button
            type="button"
            className={`sidebar-tab-btn ${sidebarTab === "inquiries" ? "active" : ""}`}
            onClick={() => setSidebarTab("inquiries")}
          >
            Inquiries ({history.length})
          </button>
          <button
            type="button"
            className={`sidebar-tab-btn ${sidebarTab === "documents" ? "active" : ""}`}
            onClick={() => setSidebarTab("documents")}
          >
            Documents ({documents.length})
          </button>
        </div>

        <div className="sidebar-body">
          {sidebarTab === "inquiries" ? (
            <>
              <div className="sidebar-label">
                <span>Recent Inquiries</span>
                <span>{history.length}</span>
              </div>

              {history.length === 0 ? (
                <div className="history-empty">
                  Your completed research reports in this session will be archived here for instant access.
                </div>
              ) : (
                <div className="history-list">
                  {history.map((item) => (
                    <div
                      key={item.threadId}
                      role="button"
                      tabIndex={0}
                      className={`history-card ${item.threadId === threadId ? "active" : ""}`}
                      onClick={() => handleLoadHistory(item)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") handleLoadHistory(item);
                      }}
                    >
                      <div className="history-card-top">
                        <div className="history-title">{item.query}</div>
                        <button
                          type="button"
                          className="btn-del-doc"
                          title="Delete inquiry"
                          aria-label="Delete inquiry"
                          onClick={(e) => handleDeleteThread(item.threadId, e)}
                        >
                          <IconTrash />
                        </button>
                      </div>
                      <div className="history-meta">
                        <span>{item.statusLabel}</span>
                        <span>{item.timestamp}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <>
              <div className="sidebar-label">
                <span>Stored Documents</span>
                <button
                  type="button"
                  className="btn-upload-text"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploading}
                >
                  + Upload PDF
                </button>
              </div>

              {documents.length === 0 ? (
                <div className="history-empty">
                  No documents stored. Click <strong>+ Upload PDF</strong> or attach a PDF in the prompt bar.
                </div>
              ) : (
                <div className="doc-list">
                  {documents.map((doc) => {
                    const isAttached = attachedFile?.filename === doc.filename;
                    const isDeleting = isDeletingDoc === doc.filename;
                    return (
                      <div
                        key={doc.id || doc.filename}
                        className={`doc-card ${isAttached ? "attached" : ""}`}
                      >
                        <div className="doc-card-header">
                          <span className="doc-name" title={doc.original_name}>
                            <IconFile /> {doc.original_name}
                          </span>
                          <button
                            type="button"
                            className="btn-del-doc"
                            title="Permanently delete from database & storage"
                            disabled={isDeleting}
                            onClick={(e) => handleDeleteDocument(doc.filename, e)}
                          >
                            {isDeleting ? "…" : <IconTrash />}
                          </button>
                        </div>
                        <div className="doc-card-meta">
                          <span>{Math.round(doc.size_bytes / 1024)} KB</span>
                          <button
                            type="button"
                            className={`btn-attach-toggle ${isAttached ? "active" : ""}`}
                            onClick={() =>
                              setAttachedFile(
                                isAttached
                                  ? null
                                  : {
                                      filename: doc.filename,
                                      original_name: doc.original_name,
                                      file_path: doc.file_path,
                                      size_bytes: doc.size_bytes,
                                    }
                              )
                            }
                          >
                            {isAttached ? "Attached ✓" : "Attach"}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </div>

        <div className="sidebar-account">
          <div className="account-info" title={currentUser.email}>
            <span className="user-avatar">{currentUser.name?.[0] || "U"}</span>
            <div className="account-meta">
              <div className="account-name">{currentUser.name}</div>
              <div className="account-email">{currentUser.email}</div>
            </div>
          </div>
          <div className="account-actions">
            <button
              type="button"
              className="sidebar-icon-btn"
              title={theme === "dark" ? "Switch to Light Canvas" : "Switch to Dark Canvas"}
              aria-label="Toggle theme"
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            >
              {theme === "dark" ? <IconSun /> : <IconMoon />}
            </button>
            <button
              type="button"
              className="sidebar-icon-btn danger"
              title="Sign Out"
              aria-label="Sign Out"
              onClick={handleLogout}
            >
              <IconLogOut />
            </button>
          </div>
        </div>
      </aside>

      {/* ====================================================================
          MAIN STUDIO AREA
          ==================================================================== */}
      <div className="studio-main">
        <header className="studio-topbar">
          <div className="status-badge">
            <span
              className={`pulse-dot ${
                !serviceOnline ? "offline" : isRunning ? "busy" : ""
              }`}
            />
            <span>
              {!serviceOnline
                ? "Research Engine Offline"
                : isRunning
                ? processHeadline.title
                : "Research Engine Ready"}
            </span>
          </div>

          <div className="topbar-capabilities">
            <div className="topbar-cap-pill" title="Expand simple ideas into full plans">
              <span className="capability-dot web" />
              <span>One-Line to Guide</span>
            </div>
            <div className="topbar-cap-pill" title="Up-to-date facts & document insights">
              <span className="capability-dot sql" />
              <span>Live Web &amp; PDF</span>
            </div>
            <div className="topbar-cap-pill" title="Clear steps, checklists & tables">
              <span className="capability-dot pdf" />
              <span>Actionable Format</span>
            </div>
          </div>
        </header>

        <main className="studio-container">
          {/* 1. HERO HEADER */}
          {!activeQuery && (
            <section className="hero-header">
              <div className="hero-eyebrow">One Sentence to Complete Guide</div>
              <h2 className="hero-title">
                Start with one line. Get a <span>detailed</span> solution.
              </h2>
              <p className="hero-subtitle">
                Enter any simple idea, everyday goal, prompt to refine, or complex question
                and get a clear, structured guide.
              </p>
            </section>
          )}

          {/* 2. PROMPT COMPOSER DECK */}
          <section className="prompt-deck">
            <form onSubmit={handleFormSubmit}>
              <div className="prompt-row">
                <input
                  type="file"
                  ref={fileInputRef}
                  style={{ display: "none" }}
                  accept=".pdf"
                  onChange={handleFileUpload}
                />
                <textarea
                  className="prompt-input"
                  placeholder="Type any idea, everyday question, or prompt in one sentence..."
                  value={promptInput}
                  onChange={(e) => setPromptInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                      handleFormSubmit(e);
                    }
                  }}
                  disabled={isRunning}
                />
                <button
                  type="button"
                  className="btn-attach"
                  title="Upload a PDF document for analysis"
                  disabled={isRunning || isUploading}
                  onClick={() => fileInputRef.current?.click()}
                >
                  <IconPaperclip />
                  <span>{isUploading ? "Uploading…" : "Attach PDF"}</span>
                </button>
                {isRunning ? (
                  <button type="button" className="btn-abort" onClick={handleStop}>
                    Stop
                  </button>
                ) : (
                  <button
                    type="submit"
                    className="btn-dispatch"
                    disabled={!promptInput.trim()}
                  >
                    Get Detailed Guide
                  </button>
                )}
              </div>
              {attachedFile && (
                <div className="attached-banner">
                  <IconFile />
                  <span>{attachedFile.original_name}</span>
                  <span style={{ opacity: 0.7 }}>({Math.round(attachedFile.size_bytes / 1024)} KB)</span>
                  <button
                    type="button"
                    className="btn-remove-attachment"
                    onClick={() => setAttachedFile(null)}
                    title="Remove file"
                  >
                    ✕
                  </button>
                </div>
              )}
            </form>

            <div className="depth-bar">
              <span className="quick-label">Search Depth &amp; Detail</span>
              <div className="depth-options" role="group" aria-label="Search depth">
                {[
                  { id: "low", label: "Low", hint: "Quick summary" },
                  { id: "medium", label: "Medium", hint: "Balanced guide" },
                  { id: "high", label: "High", hint: "Detailed tables" },
                  { id: "ultra_high", label: "Ultra High", hint: "Deep-dive" },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    disabled={isRunning}
                    className={`depth-pill ${depth === opt.id ? "active" : ""}`}
                    onClick={() => setDepth(opt.id)}
                    title={opt.hint}
                  >
                    <span>{opt.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="quick-ideas">
              <span className="quick-label">Explore Topics</span>
              <div className="quick-ideas-grid">
                {QUICK_IDEAS.map((idea, index) => (
                  <button
                    key={index}
                    type="button"
                    className="idea-pill"
                    disabled={isRunning}
                    onClick={() => startResearch(idea.prompt, false)}
                  >
                    <span className="idea-tag">{idea.tag}</span>
                    <span>{idea.label}</span>
                  </button>
                ))}
              </div>
            </div>
          </section>

          {/* 3. LIVE PROCESS NARRATOR & PROGRESS (Visible once a query starts) */}
          {activeQuery && (() => {
            const activeStageIdx = WORKFLOW_STAGES.findIndex((s) => s.id === activeNode);
            const completedStageCount = WORKFLOW_STAGES.filter((s) =>
              completedNodes.includes(s.id)
            ).length;

            const getStepStatus = (step) =>
              step.status || (step.done ? "done" : "running");

            const doneStepCount = journeySteps.filter((s) => getStepStatus(s) === "done").length;
            const failedStepCount = journeySteps.filter((s) => getStepStatus(s) === "error").length;
            const runningStepCount = journeySteps.filter((s) => getStepStatus(s) === "running").length;
            const totalStepCount = journeySteps.length;

            const progressPercent = Math.round(
              (completedStageCount / WORKFLOW_STAGES.length) * 100
            );

            const statusBadge = finalOutput
              ? { tone: "done", label: "Completed" }
              : pendingApproval
                ? { tone: "review", label: "Review Needed" }
                : activeStageIdx >= 0
                  ? { tone: "live", label: `Step ${activeStageIdx + 1} of ${WORKFLOW_STAGES.length}` }
                  : { tone: "live", label: "In Progress" };

            let activitySummaryText = `${doneStepCount} of ${totalStepCount} completed`;
            if (runningStepCount === 0) {
              if (failedStepCount > 0 && doneStepCount > 0) {
                activitySummaryText = `${doneStepCount} completed · ${failedStepCount} failed`;
              } else if (failedStepCount > 0) {
                activitySummaryText = `${failedStepCount} failed`;
              } else {
                activitySummaryText = `${doneStepCount} ${doneStepCount === 1 ? "step" : "steps"} completed`;
              }
            }

            const activitySummaryTone =
              runningStepCount > 0
                ? "live"
                : failedStepCount > 0
                  ? "error"
                  : "done";

            return (
              <section className="process-banner">
                <div className="process-status-row">
                  <div className="process-headline-group">
                    <div
                      className={`process-spinner ${
                        finalOutput ? "done" : pendingApproval ? "review" : isRunning ? "active" : ""
                      }`}
                    >
                      {finalOutput ? <IconCheck size={16} /> : <BrandMark />}
                    </div>
                    <div className="process-headline-text">
                      <h3 className="process-stage-title">{processHeadline.title}</h3>
                      <p className="process-stage-sub">{processHeadline.subtitle}</p>
                    </div>
                  </div>

                  <div className={`process-status-badge ${statusBadge.tone}`}>
                    <span className="process-status-dot" />
                    <span>{statusBadge.label}</span>
                  </div>
                </div>

                <div className="process-progress-bar" aria-hidden="true">
                  <div
                    className={`process-progress-fill ${finalOutput ? "done" : ""}`}
                    style={{ width: `${progressPercent}%` }}
                  />
                </div>

                <div className="stage-track">
                  {WORKFLOW_STAGES.map((stage, idx) => {
                    const isStageActive = !finalOutput && activeNode === stage.id;
                    const isStageCompleted = completedNodes.includes(stage.id);
                    const isStageSkipped = Boolean(finalOutput) && !isStageCompleted;

                    const stageClass = isStageActive
                      ? "active"
                      : isStageCompleted
                        ? "completed"
                        : isStageSkipped
                          ? "skipped"
                          : "pending";

                    return (
                      <div key={stage.id} className={`stage-pill ${stageClass}`}>
                        <div className="stage-num">
                          {isStageCompleted && !isStageActive ? (
                            <IconCheck size={11} />
                          ) : isStageSkipped ? (
                            "–"
                          ) : (
                            idx + 1
                          )}
                        </div>
                        <div className="stage-copy">
                          <div className="stage-label">{stage.label}</div>
                          <div className="stage-desc">
                            {isStageSkipped ? "Not needed for this query" : stage.desc}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {totalStepCount > 0 && (
                  <div className="activity-panel">
                    <button
                      type="button"
                      className="activity-toggle"
                      onClick={() => setActivityExpanded((prev) => !prev)}
                      aria-expanded={activityExpanded}
                    >
                      <div className="activity-toggle-left">
                        <span className={`activity-summary-dot ${activitySummaryTone}`} />
                        <span className="activity-toggle-title">Research Activity</span>
                        <span className={`activity-count-pill ${activitySummaryTone === "error" ? "has-error" : ""}`}>
                          {activitySummaryText}
                        </span>
                      </div>
                      <span className="activity-toggle-action">
                        <span>{activityExpanded ? "Hide" : "Show"}</span>
                        <IconChevronDown rotated={activityExpanded} />
                      </span>
                    </button>

                    {activityExpanded && (
                      <div className="activity-grid">
                        {journeySteps.map((step) => {
                          const meta = formatActivityStep(step);
                          const stepStatus = getStepStatus(step);
                          return (
                            <div
                              key={step.id}
                              className={`activity-item ${stepStatus}`}
                              title={step.error ? `${meta.text} — ${step.error}` : meta.text}
                            >
                              <div className={`activity-icon ${meta.kind}`}>
                                {meta.kind === "search" ? (
                                  <IconSearch />
                                ) : meta.kind === "database" ? (
                                  <IconDatabase />
                                ) : meta.kind === "pdf" || meta.kind === "export" ? (
                                  <IconFile />
                                ) : (
                                  <IconShieldCheck />
                                )}
                              </div>
                              <div className="activity-body">
                                <span className="activity-tag">
                                  {meta.tag}
                                  {stepStatus === "error" ? " · Failed" : ""}
                                </span>
                                <span className="activity-query">{meta.text}</span>
                                {stepStatus === "error" && step.error && (
                                  <span className="activity-error-note">{step.error}</span>
                                )}
                              </div>
                              <div
                                className="activity-state"
                                aria-label={
                                  stepStatus === "done"
                                    ? "Completed"
                                    : stepStatus === "error"
                                      ? "Failed"
                                      : "Running"
                                }
                              >
                                {stepStatus === "done" ? (
                                  <span className="activity-check">
                                    <IconCheck size={11} />
                                  </span>
                                ) : stepStatus === "error" ? (
                                  <span className="activity-error-badge">
                                    <IconAlert />
                                  </span>
                                ) : (
                                  <span className="activity-spinner" />
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}

                {errorMsg && (
                  <div
                    style={{
                      padding: "12px 16px",
                      borderRadius: "10px",
                      background: "var(--danger-soft)",
                      border: "1px solid var(--danger-border)",
                      color: "var(--danger)",
                      fontSize: "13.5px",
                      fontWeight: 600,
                    }}
                  >
                    {errorMsg}
                  </div>
                )}
              </section>
            );
          })()}

          {/* 4. EDITORIAL REVIEW GATE (If HITL is enabled) */}
          {pendingApproval && (
            <section className="review-card">
              <div>
                <span className="review-badge">Editorial Review Requested</span>
                <p
                  style={{
                    margin: "8px 0 0",
                    fontSize: "14px",
                    color: "var(--text-secondary)",
                  }}
                >
                  Review the drafted report below. Approve it to finalize publication, or share
                  notes on how you would like it refined.
                </p>
              </div>

              <textarea
                className="review-textarea"
                placeholder="Add optional refinement notes (e.g., 'Include an executive summary table' or 'Expand on key recommendations')…"
                value={feedbackInput}
                onChange={(e) => setFeedbackInput(e.target.value)}
                disabled={isRunning}
              />

              <div className="review-actions">
                <button
                  type="button"
                  className="btn-approve"
                  disabled={isRunning}
                  onClick={() => handleReviewDecision("approve")}
                >
                  Approve &amp; Finalize Report
                </button>
                <button
                  type="button"
                  className="btn-revise"
                  disabled={isRunning}
                  onClick={() => handleReviewDecision("reject")}
                >
                  Refine Draft
                </button>
              </div>
            </section>
          )}

          {/* 5. PUBLISHED REPORT CANVAS (Rich Editorial Markdown) */}
          {(reportMarkdown || isRunning) && (
            <section className="report-card">
              <div className="report-topbar">
                <div className="report-status-group">
                  <span className={`report-tag ${!finalOutput ? "drafting" : ""}`}>
                    {finalOutput
                      ? "✓ Verified Research Report"
                      : pendingApproval
                      ? "Draft Pending Approval"
                      : "Composing Report…"}
                  </span>
                </div>

                {reportMarkdown && (
                  <div className="report-actions">
                    <button
                      type="button"
                      className="btn-action"
                      onClick={handleCopyReport}
                    >
                      {copied ? "Copied to Clipboard ✓" : "Copy Report"}
                    </button>
                    <button
                      type="button"
                      className="btn-action"
                      onClick={handleDownloadReport}
                    >
                      Download Markdown
                    </button>
                  </div>
                )}
              </div>

              <div className="report-body">
                {activeQuery && (
                  <div className="report-query-banner">
                    <div className="report-query-label">Research Topic</div>
                    <div className="report-query-text">{activeQuery}</div>
                  </div>
                )}

                {reportMarkdown ? (
                  <RichMarkdown content={reportMarkdown} />
                ) : (
                  <div
                    style={{
                      padding: "48px 20px",
                      textAlign: "center",
                      color: "var(--text-muted)",
                    }}
                  >
                    <div style={{ fontSize: "16px", fontWeight: 600, color: "var(--text-primary)" }}>
                      {processHeadline.title}
                    </div>
                    <p style={{ fontSize: "14px", marginTop: "6px" }}>
                      Your formatted report will appear here automatically as soon as evidence gathering completes.
                    </p>
                  </div>
                )}
              </div>
            </section>
          )}
          {/* 6. FOLLOW-UP MESSAGE BAR (Shown after a guide is delivered) */}
          {finalOutput && threadId && !isRunning && (
            <section className="followup-card">
              <form
                className="prompt-row"
                onSubmit={(e) => {
                  e.preventDefault();
                  startResearch(followUpInput, true, threadId);
                }}
              >
                <input
                  type="text"
                  className="followup-input"
                  placeholder="Ask a follow-up question or request changes on this guide..."
                  value={followUpInput}
                  onChange={(e) => setFollowUpInput(e.target.value)}
                />
                <button
                  type="submit"
                  className="btn-dispatch"
                  disabled={!followUpInput.trim()}
                >
                  Ask Follow-Up
                </button>
              </form>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
