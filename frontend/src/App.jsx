import { useEffect, useMemo, useRef, useState } from "react";
import {
  Send,
  ThumbsUp,
  ThumbsDown,
  ChevronDown,
  ChevronUp,
  ShieldCheck,
  MessageSquare,
  Trash2,
  Plus,
  Pencil,
  LogOut,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
} from "lucide-react";
import api from "./api/client";

const QUICK_PROMPTS = [
  "How do I reset my password?",
  "What is your refund policy?",
  "How do I contact support?",
];

function getSessionId() {
  let id = localStorage.getItem("smart_sahayta_session");
  if (!id) {
    id = `sess-${crypto.randomUUID?.() || Date.now()}`;
    localStorage.setItem("smart_sahayta_session", id);
  }
  return id;
}

function Toast({ toast }) {
  if (!toast) return null;
  const isError = toast.type === "error";
  return (
    <div
      className={`fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-xl border px-4 py-3 text-sm shadow-lg backdrop-blur ${
        isError
          ? "border-rose-500/40 bg-rose-950/90 text-rose-100"
          : "border-emerald-500/40 bg-emerald-950/90 text-emerald-100"
      }`}
    >
      {isError ? <AlertTriangle className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
      <span>{toast.message}</span>
    </div>
  );
}

function MarkdownMessage({ text }) {
  const lines = (text || "").split("\n");

  const renderInline = (line) => {
    const parts = line.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).filter(Boolean);
    return parts.map((part, i) => {
      if (part.startsWith("`") && part.endsWith("`")) {
        return (
          <code
            key={i}
            className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-indigo-300"
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={i} className="font-semibold text-white">
            {part.slice(2, -2)}
          </strong>
        );
      }
      return <span key={i}>{part}</span>;
    });
  };

  return (
    <div className="space-y-1.5">
      {lines.map((raw, idx) => {
        const line = raw.trim();
        if (!line) return <div key={idx} className="h-1" />;
        if (line.startsWith("### ")) {
          return (
            <h3 key={idx} className="pt-1 text-sm font-semibold text-white">
              {renderInline(line.slice(4))}
            </h3>
          );
        }
        if (line.startsWith("## ")) {
          return (
            <h2 key={idx} className="pt-1 text-sm font-semibold text-white">
              {renderInline(line.slice(3))}
            </h2>
          );
        }
        if (line.startsWith("# ")) {
          return (
            <h1 key={idx} className="pt-1 text-base font-semibold text-white">
              {renderInline(line.slice(2))}
            </h1>
          );
        }
        if (line.startsWith("- ") || line.startsWith("* ")) {
          return (
            <div key={idx} className="flex gap-2 pl-2">
              <span className="text-indigo-400">•</span>
              <span className="leading-relaxed">{renderInline(line.slice(2))}</span>
            </div>
          );
        }
        const numMatch = line.match(/^(\d+)\.\s+(.*)$/);
        if (numMatch) {
          return (
            <div key={idx} className="flex gap-2 pl-2">
              <span className="font-medium text-indigo-300">{numMatch[1]}.</span>
              <span className="leading-relaxed">{renderInline(numMatch[2])}</span>
            </div>
          );
        }
        return (
          <p key={idx} className="leading-relaxed">
            {renderInline(line)}
          </p>
        );
      })}
    </div>
  );
}

function CustomerChat({ notify }) {
  const [messages, setMessages] = useState([
    {
      id: "welcome",
      role: "assistant",
      text: "Namaste! Ask me anything from our helpdesk FAQs. If I am not confident enough, I will escalate it for the owner to review.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [expandedIds, setExpandedIds] = useState({});
  const [feedbackSent, setFeedbackSent] = useState({});
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const sendQuestion = async (text) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: trimmed }]);
    setInput("");
    setSending(true);

    try {
      const { data } = await api.post("/api/chat", {
        question: trimmed,
        session_id: getSessionId(),
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${data.log_id || Date.now()}`,
          role: "assistant",
          text: data.answer,
          meta: {
            log_id: data.log_id,
            confidence_score: data.confidence_score ?? 0,
            response_mode: data.response_mode || "retrieval_fallback",
            latency_ms: data.latency_ms ?? 0,
            matched_faqs: data.matched_faqs || [],
          },
        },
      ]);
    } catch (err) {
      const msg =
        err.response?.data?.error ||
        "Unable to reach Smart Sahayta backend. Check if Flask is running on port 5000.";
      notify(msg, "error");
      setMessages((prev) => [
        ...prev,
        { id: `err-${Date.now()}`, role: "assistant", text: msg, isError: true },
      ]);
    } finally {
      setSending(false);
    }
  };

  const sendFeedback = async (logId, helpful) => {
    if (!logId || feedbackSent[logId] !== undefined) return;
    try {
      await api.post(`/api/chat/${logId}/feedback`, { helpful });
      setFeedbackSent((prev) => ({ ...prev, [logId]: helpful }));
      notify("Feedback saved.");
    } catch {
      notify("Could not save feedback.", "error");
    }
  };

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-4">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 backdrop-blur">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-2">
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                disabled={sending}
                onClick={() => sendQuestion(q)}
                className="rounded-full border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs text-slate-200 transition hover:border-indigo-400 hover:text-white disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setMessages((prev) => prev.slice(0, 1))}
            className="text-xs text-slate-400 hover:text-slate-200"
          >
            Clear chat
          </button>
        </div>

        <div className="flex h-[460px] flex-col gap-3 overflow-y-auto pr-1">
          {messages.map((m) => {
            const isUser = m.role === "user";
            const meta = m.meta;
            const isOpen = !!expandedIds[m.id];
            const pct = meta ? Math.round((meta.confidence_score || 0) * 100) : 0;

            return (
              <div key={m.id} className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}>
                <div
                  className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    isUser
                      ? "bg-indigo-600 text-white"
                      : m.isError
                        ? "border border-rose-500/40 bg-rose-950/50 text-rose-100"
                        : "border border-slate-800 bg-slate-950/80 text-slate-100"
                  }`}
                >
                  {isUser ? m.text : <MarkdownMessage text={m.text} />}
                </div>

                {meta && (
                  <div className="mt-1.5 flex w-full max-w-[82%] flex-col gap-1.5">
                    <div className="flex items-center justify-between text-xs text-slate-400">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedIds((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                        }
                        className="inline-flex items-center gap-1 hover:text-indigo-300"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        How this answer was generated
                        {isOpen ? (
                          <ChevronUp className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronDown className="h-3.5 w-3.5" />
                        )}
                      </button>

                      {meta.log_id && (
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            disabled={feedbackSent[meta.log_id] !== undefined}
                            onClick={() => sendFeedback(meta.log_id, true)}
                            className={`rounded p-1 transition ${
                              feedbackSent[meta.log_id] === true
                                ? "bg-emerald-500/20 text-emerald-300"
                                : "text-slate-400 hover:bg-slate-800"
                            }`}
                            aria-label="Helpful"
                          >
                            <ThumbsUp className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            disabled={feedbackSent[meta.log_id] !== undefined}
                            onClick={() => sendFeedback(meta.log_id, false)}
                            className={`rounded p-1 transition ${
                              feedbackSent[meta.log_id] === false
                                ? "bg-rose-500/20 text-rose-300"
                                : "text-slate-400 hover:bg-slate-800"
                            }`}
                            aria-label="Not helpful"
                          >
                            <ThumbsDown className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </div>

                    {isOpen && (
                      <div className="rounded-xl border border-slate-800 bg-slate-950/90 p-3 text-xs text-slate-300">
                        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                          <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-indigo-300">
                            {meta.response_mode}
                          </span>
                          <span>Confidence: {pct}%</span>
                          <span>Latency: {meta.latency_ms} ms</span>
                        </div>
                        <div className="mb-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                          <div
                            className="h-full bg-indigo-500"
                            style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                          />
                        </div>
                        {meta.matched_faqs.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {meta.matched_faqs.map((f) => (
                              <span
                                key={f.id}
                                className="rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[11px] text-slate-200"
                              >
                                {f.category}: {f.question}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}

          {sending && (
            <div className="inline-flex w-fit items-center gap-2 rounded-2xl border border-slate-800 bg-slate-950/80 px-4 py-2.5 text-xs text-slate-400">
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              Retrieving grounded answer...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="mt-3 flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
            placeholder="Ask a question..."
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white placeholder-slate-500 outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </form>
      </div>
    </div>
  );
}

function OwnerDashboard({ notify }) {
  const [token, setToken] = useState(() => localStorage.getItem("smart_sahayta_token") || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authLoading, setAuthLoading] = useState(false);

  const [analytics, setAnalytics] = useState(null);
  const [faqs, setFaqs] = useState([]);
  const [unanswered, setUnanswered] = useState([]);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("ALL");

  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({
    question: "",
    answer: "",
    category: "General",
    keywords: "",
  });

  useEffect(() => {
    const onLogout = () => setToken("");
    window.addEventListener("auth:logout", onLogout);
    return () => window.removeEventListener("auth:logout", onLogout);
  }, []);

  const loadDashboard = async () => {
    try {
      const [analyticsRes, faqsRes, unansweredRes] = await Promise.all([
        api.get("/api/analytics"),
        api.get("/api/faqs"),
        api.get("/api/unanswered?status=pending"),
      ]);
      setAnalytics(analyticsRes.data);
      setFaqs(faqsRes.data || []);
      setUnanswered(unansweredRes.data || []);
    } catch (err) {
      if (err.response?.status !== 401) {
        notify("Failed to load dashboard data.", "error");
      }
    }
  };

  useEffect(() => {
    if (token) loadDashboard();
  }, [token]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthLoading(true);
    try {
      const { data } = await api.post("/api/auth/login", { email, password });
      localStorage.setItem("smart_sahayta_token", data.token);
      setToken(data.token);
      notify("Signed in to Owner Dashboard.");
    } catch (err) {
      notify(err.response?.data?.error || "Login failed.", "error");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("smart_sahayta_token");
    setToken("");
    setAnalytics(null);
  };

  const saveFaq = async (e) => {
    e.preventDefault();
    try {
      if (editingId) {
        await api.put(`/api/faqs/${editingId}`, form);
        notify("FAQ updated and index rebuilt.");
      } else {
        await api.post("/api/faqs", form);
        notify("FAQ created and index rebuilt.");
      }
      setEditingId(null);
      setForm({ question: "", answer: "", category: "General", keywords: "" });
      loadDashboard();
    } catch (err) {
      notify(err.response?.data?.error || "Failed to save FAQ.", "error");
    }
  };

  const deleteFaq = async (id) => {
    try {
      await api.delete(`/api/faqs/${id}`);
      notify("FAQ deleted.");
      loadDashboard();
    } catch {
      notify("Failed to delete FAQ.", "error");
    }
  };

  const categories = useMemo(
    () => ["ALL", ...new Set(faqs.map((f) => f.category || "General"))],
    [faqs]
  );

  const filteredFaqs = useMemo(
    () =>
      faqs.filter((f) => {
        const matchesCat = categoryFilter === "ALL" || f.category === categoryFilter;
        const q = search.toLowerCase();
        const matchesText =
          !q || f.question.toLowerCase().includes(q) || f.answer.toLowerCase().includes(q);
        return matchesCat && matchesText;
      }),
    [faqs, categoryFilter, search]
  );

  if (!token) {
    return (
      <div className="mx-auto max-w-md rounded-2xl border border-slate-800 bg-slate-900/80 p-6">
        <h2 className="text-lg font-semibold text-white">Owner Login</h2>
        <p className="mt-1 text-xs text-slate-400">
          JWT-protected access to analytics, FAQs, and escalations.
        </p>
        <form onSubmit={handleLogin} className="mt-4 flex flex-col gap-3">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="owner@smarthelpdesk.com"
            className="rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            className="rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setEmail("owner@smarthelpdesk.com");
                setPassword("Demo@12345");
              }}
              className="rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
            >
              Autofill Demo
            </button>
            <button
              type="submit"
              disabled={authLoading}
              className="flex-1 rounded-xl bg-indigo-600 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              {authLoading ? "Signing in..." : "Sign In"}
            </button>
          </div>
        </form>
      </div>
    );
  }

  const total = analytics?.total_queries || 0;
  const answered = analytics?.answered_count || 0;
  const escalated = analytics?.escalated_count || 0;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={loadDashboard}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/30 bg-rose-950/40 px-3 py-2 text-xs text-rose-200 hover:bg-rose-950/70"
        >
          <LogOut className="h-3.5 w-3.5" /> Logout
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: "Containment Rate", value: `${analytics?.containment_rate ?? 0}%` },
          { label: "Total Queries", value: total },
          {
            label: "Avg Confidence",
            value: `${Math.round((analytics?.average_confidence ?? 0) * 100)}%`,
          },
          { label: "Avg Latency", value: `${analytics?.average_latency_ms ?? 0} ms` },
        ].map((kpi) => (
          <div key={kpi.label} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <p className="text-xs text-slate-400">{kpi.label}</p>
            <p className="mt-1 text-2xl font-semibold text-white">{kpi.value}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="mb-3 text-sm font-semibold text-white">Answered vs Escalated</h3>
          {[
            { label: "Answered", count: answered, color: "bg-emerald-500" },
            { label: "Escalated", count: escalated, color: "bg-amber-500" },
          ].map((row) => (
            <div key={row.label} className="mb-3">
              <div className="mb-1 flex justify-between text-xs text-slate-300">
                <span>{row.label}</span>
                <span>{row.count}</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full ${row.color}`}
                  style={{ width: `${total ? (row.count / total) * 100 : 0}%` }}
                />
              </div>
            </div>
          ))}
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="mb-3 text-sm font-semibold text-white">Category Coverage</h3>
          <div className="flex flex-col gap-2">
            {(analytics?.category_coverage || []).map((c) => (
              <div key={c.category} className="flex items-center justify-between text-xs">
                <span className="text-slate-300">{c.category}</span>
                <span className="rounded-md bg-slate-800 px-2 py-0.5 text-indigo-300">
                  {c.count} FAQs
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="mb-4 text-sm font-semibold text-white">
          {editingId ? "Edit FAQ" : "Add FAQ"}
        </h3>
        <form onSubmit={saveFaq} className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <input
            required
            value={form.question}
            onChange={(e) => setForm({ ...form, question: e.target.value })}
            placeholder="Question"
            className="rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white"
          />
          <div className="flex gap-2">
            <input
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              placeholder="Category"
              className="w-1/2 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white"
            />
            <input
              value={form.keywords}
              onChange={(e) => setForm({ ...form, keywords: e.target.value })}
              placeholder="Keywords (comma separated)"
              className="w-1/2 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white"
            />
          </div>
          <textarea
            required
            rows={2}
            value={form.answer}
            onChange={(e) => setForm({ ...form, answer: e.target.value })}
            placeholder="Grounded answer"
            className="rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white md:col-span-2"
          />
          <div className="flex gap-2 md:col-span-2">
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
            >
              {editingId ? <Pencil className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
              {editingId ? "Update FAQ" : "Add FAQ"}
            </button>
            {editingId && (
              <button
                type="button"
                onClick={() => {
                  setEditingId(null);
                  setForm({ question: "", answer: "", category: "General", keywords: "" });
                }}
                className="rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
            )}
          </div>
        </form>

        <div className="mt-5 flex flex-wrap gap-2">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search FAQs..."
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white"
          />
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-4 divide-y divide-slate-800">
          {filteredFaqs.map((f) => (
            <div key={f.id} className="flex items-start justify-between gap-4 py-3">
              <div>
                <p className="text-sm font-medium text-white">{f.question}</p>
                <p className="mt-0.5 text-xs text-slate-400">{f.answer}</p>
              </div>
              <div className="flex shrink-0 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(f.id);
                    setForm({
                      question: f.question,
                      answer: f.answer,
                      category: f.category || "General",
                      keywords: f.keywords || "",
                    });
                  }}
                  className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"
                >
                  <Pencil className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => deleteFaq(f.id)}
                  className="rounded-lg border border-rose-500/30 p-1.5 text-rose-300 hover:bg-rose-950/60"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="mb-3 text-sm font-semibold text-white">
          Unanswered Queue ({unanswered.length})
        </h3>
        {unanswered.length === 0 ? (
          <p className="text-xs text-slate-400">No pending escalations.</p>
        ) : (
          <div className="divide-y divide-slate-800">
            {unanswered.map((item) => (
              <div key={item.id} className="flex items-center justify-between gap-3 py-2.5">
                <span className="text-sm text-slate-200">{item.question}</span>
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(null);
                    setForm({
                      question: item.question,
                      answer: "",
                      category: item.category_hint || "General",
                      keywords: "",
                    });
                    window.scrollTo({ top: 380, behavior: "smooth" });
                  }}
                  className="rounded-lg bg-indigo-600/20 px-3 py-1.5 text-xs font-medium text-indigo-300 hover:bg-indigo-600/30"
                >
                  Turn into FAQ
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="mb-3 text-sm font-semibold text-white">Recent Chat Logs</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 pr-3">Question</th>
                <th className="py-2 pr-3">Mode</th>
                <th className="py-2 pr-3">Confidence</th>
                <th className="py-2">Feedback</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {(analytics?.recent_chat_logs || []).map((log) => (
                <tr key={log.id} className="text-slate-200">
                  <td className="py-2 pr-3">{log.question}</td>
                  <td className="py-2 pr-3 font-mono">{log.response_mode}</td>
                  <td className="py-2 pr-3">{Math.round((log.confidence_score || 0) * 100)}%</td>
                  <td className="py-2">
                    {log.helpful_feedback === true
                      ? "👍"
                      : log.helpful_feedback === false
                        ? "👎"
                        : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("chat");
  const [toast, setToast] = useState(null);

  const notify = (message, type = "success") => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 3200);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">Smart Sahayta</h1>
            <p className="text-xs text-slate-400">
              Grounded AI Helpdesk • TF-IDF Retrieval & Owner Analytics
            </p>
          </div>
          <nav className="flex gap-2">
            <button
              type="button"
              onClick={() => setTab("chat")}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium ${
                tab === "chat"
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-800 bg-slate-900 text-slate-300"
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5" /> Customer Chat
            </button>
            <button
              type="button"
              onClick={() => setTab("dashboard")}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium ${
                tab === "dashboard"
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-800 bg-slate-900 text-slate-300"
              }`}
            >
              <ShieldCheck className="h-3.5 w-3.5" /> Owner Dashboard
            </button>
          </nav>
        </div>
      </header>

      <main className="px-4 py-6">
        {tab === "chat" ? <CustomerChat notify={notify} /> : <OwnerDashboard notify={notify} />}
      </main>

      <Toast toast={toast} />
    </div>
  );
}