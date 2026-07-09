import { useCallback, useRef, useState } from "react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000/api/chat";
const NODE_LABELS = {
  supervisor: "🧭 Supervisor",
  researcher: "🔎 Researcher",
  writer: "✍️ Writer",
  human_approval: "🙋 Approval",
  deliver: "📦 Delivery",
};

async function streamPost(url, body, onEvent, signal) {
  console.log(`[streamPost] Starting POST request to ${url}`, body);
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });

    if (!res.ok) {
      const errText = await res.text();
      console.error("[streamPost] Backend Error HTTP", res.status, errText);
      onEvent({ type: "error", message: `HTTP ${res.status}: ${errText}` });
      return;
    }

    console.log("[streamPost] Connection established, reading stream...");
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      
      if (value) {
        buffer += decoder.decode(value, { stream: true });
      }

      // FIX: Use Regex to handle both \r\n\r\n and \n\n frame separators
      const frames = buffer.split(/\r?\n\r?\n/);
      
      // The last element is either an incomplete frame or an empty string, keep it in the buffer
      buffer = frames.pop() ?? ""; 

      for (const frame of frames) {
        if (!frame.trim()) continue;
        
        // FIX: Split internal frame lines robustly as well
        const dataLine = frame.split(/\r?\n/).find((l) => l.startsWith("data:"));
        
        if (!dataLine) {
          continue;
        }
        
        try {
          const parsed = JSON.parse(dataLine.slice(5).trim());
          onEvent(parsed);
        } catch (e) {
          console.error("[streamPost] Parsing error on frame:", e, dataLine);
        }
      }

      if (done) {
        console.log("[streamPost] Stream complete.");
        // Safely process any final straggling data in the buffer
        if (buffer.trim()) {
          const dataLine = buffer.split(/\r?\n/).find((l) => l.startsWith("data:"));
          if (dataLine) {
            try {
              const parsed = JSON.parse(dataLine.slice(5).trim());
              onEvent(parsed);
            } catch (e) {}
          }
        }
        break;
      }
    }
  } catch (err) {
    if (err.name !== "AbortError") {
      console.error("[streamPost] Network or stream error:", err);
      onEvent({ type: "error", message: err.message });
    } else {
      console.log("[streamPost] Stream aborted by user or system.");
    }
  }
}

function EventRow({ event }) {
  switch (event.type) {
    case "user_message":
      return (
        <div className="event" style={{ borderColor: 'var(--accent)', backgroundColor: 'var(--panel)' }}>
          <span className="event-label">👤 You:</span>
          <span className="event-detail" style={{ color: 'var(--text)' }}>{event.text}</span>
        </div>
      );
    case "node_start":
      if (event.node === "__thread__") return null;
      return (
        <div className="event event-node-start">
          <span className="event-label">{NODE_LABELS[event.node] ?? event.node}</span>
          <span className="event-detail">started…</span>
        </div>
      );
    case "node_end":
      return (
        <div className="event event-node-end">
          <span className="event-label">{NODE_LABELS[event.node] ?? event.node}</span>
          <span className="event-detail">done</span>
        </div>
      );
    case "tool_start":
      return (
        <div className="event event-tool">
          <span className="event-label">🔧 {event.tool}</span>
          <span className="event-detail">{JSON.stringify(event.args)}</span>
        </div>
      );
    case "tool_end":
      return (
        <div className="event event-tool event-tool-end">
          <span className="event-label">✅ {event.tool}</span>
          <span className="event-detail">{event.result}</span>
        </div>
      );
    case "error":
      return (
        <div className="event event-error">
          <span className="event-label">⚠️ Error</span>
          <span className="event-detail">{event.message}</span>
        </div>
      );
    default:
      return null;
  }
}

function ApprovalCard({ approval, onDecision }) {
  const [feedback, setFeedback] = useState("");
  
  console.log("[UI] Rendering ApprovalCard with data:", approval);

  return (
    <div className="approval-card">
      <div className="approval-header">
        Human approval requested for: <strong>{approval.task || "Research Task"}</strong>
        {approval.revision_count > 0 && ` (Revision ${approval.revision_count})`}
      </div>
      
      <pre className="approval-draft">
        {approval.draft || "No draft content found."}
      </pre>

      <textarea
        className="approval-feedback"
        placeholder="Optional feedback if you're requesting changes…"
        value={feedback}
        onChange={(e) => setFeedback(e.target.value)}
      />
      
      <div className="approval-actions">
        <button className="btn btn-approve" onClick={() => onDecision("approve", feedback)}>
          Approve &amp; deliver
        </button>
        <button className="btn btn-reject" onClick={() => onDecision("reject", feedback)}>
          Request changes
        </button>
      </div>
    </div>
  );
}

export default function App() {
  const [task, setTask] = useState("");
  const [events, setEvents] = useState([]);
  const [pendingApproval, setPendingApproval] = useState(null);
  const [finalOutput, setFinalOutput] = useState(null);
  const [threadId, setThreadId] = useState(null);
  const [isRunning, setIsRunning] = useState(false);
  const abortRef = useRef(null);

  const handleEvent = useCallback((evt) => {
    console.log("[State] Handling event in React state:", evt);
    
    setEvents((prev) => [...prev, evt]);
    
    if (evt.node === "__thread__") {
      console.log("[State] Thread ID captured:", evt.data?.thread_id);
      setThreadId(evt.data?.thread_id);
    }
    
    if (evt.type === "interrupt") {
      const payload = evt.data; 
      console.log("[State] Interrupt payload received for approval:", payload);
      
      setPendingApproval({
        task: payload?.task || "No task provided",
        draft: payload?.draft || "No draft content.",
        revision_count: payload?.revision_count || 0,
      });

      setIsRunning(false);
    }
    
    if (evt.type === "final") {
      console.log("[State] Final output received.");
      setFinalOutput(evt.output);
      setIsRunning(false);
    }
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!task.trim() || isRunning) return;
    
    console.log("[Action] User submitted task:", task);
    const currentTask = task;
    setTask(""); 

    setEvents([{ type: "user_message", text: currentTask }]); 
    setPendingApproval(null);
    setFinalOutput(null);
    setIsRunning(true);
    
    abortRef.current?.abort();
    abortRef.current = new AbortController();
    
    await streamPost(`${API_BASE}/start`, { task: currentTask }, handleEvent, abortRef.current.signal);
  };

  const handleDecision = async (decision, feedback) => {
    console.log(`[Action] User made decision: ${decision}, feedback: "${feedback}"`);
    if (!threadId) {
      console.error("[Action] Cannot resume, threadId is missing!");
      return;
    }

    setPendingApproval(null);
    setIsRunning(true);
    
    abortRef.current?.abort();
    abortRef.current = new AbortController();
    
    await streamPost(
      `${API_BASE}/resume`,
      { thread_id: threadId, decision, feedback },
      handleEvent,
      abortRef.current.signal
    );
  };

  return (
    <div className="app">
      <header className="header">
        <h1>Supervisor · Researcher · Writer</h1>
        <p className="subtitle">Multi-agent LangGraph pipeline with human approval before delivery</p>
      </header>

      <form className="task-form" onSubmit={handleSubmit}>
        <input
          className="task-input"
          placeholder="Ask the agent team to research and write something…"
          value={task}
          onChange={(e) => setTask(e.target.value)}
          disabled={isRunning}
        />
        <button className="btn btn-primary" type="submit" disabled={isRunning || !task.trim()}>
          {isRunning ? "Running…" : "Send"}
        </button>
      </form>

      <main className="feed">
        {events.map((evt, i) => (
          <EventRow key={i} event={evt} />
        ))}

        {pendingApproval && (
          <ApprovalCard 
            approval={pendingApproval} 
            onDecision={handleDecision} 
          />
        )}

        {finalOutput && (
          <div className="final-output">
            <div className="final-header">✅ Delivered</div>
            <pre className="final-content">{finalOutput}</pre>
          </div>
        )}
      </main>
    </div>
  );
}