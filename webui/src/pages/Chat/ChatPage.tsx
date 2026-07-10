import { useState, useRef, useEffect, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Send, Bot, User, Loader2, Zap, Sparkles } from "lucide-react";
import ChatThreadSidebar from "../../components/chat/ChatThreadSidebar";
import MarkdownMessage from "../../components/chat/MarkdownMessage";
import api, { getToken } from "../../lib/api";
import type { ChatMessage, ChatThreadDetail } from "../../types";

const SUGGESTED = [
  "How many employees are in the Software Development department?",
  "Show me the payroll summary for May 2026 as a table",
  "Which departments have the most employees?",
  "List all teams with their lead and member count",
  "Who is the head of the Finance department?",
];

export default function ChatPage() {
  const qc = useQueryClient();
  const [activeThreadId, setActiveThreadId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, statusMsg]);

  // Load messages when switching to an existing thread
  const loadThread = useCallback(async (id: number | null) => {
    setActiveThreadId(id);
    setStatusMsg("");
    if (id === null) {
      setMessages([]);
      return;
    }
    try {
      const { data } = await api.get<ChatThreadDetail>(`/ai/threads/${id}`);
      setMessages(data.messages);
    } catch {
      setMessages([]);
    }
  }, []);

  const newChat = () => {
    setActiveThreadId(null);
    setMessages([]);
    setStatusMsg("");
  };

  const send = async (text?: string) => {
    const msg = (text ?? input).trim();
    if (!msg || loading) return;

    setInput("");
    setStatusMsg("");

    const userMsg: ChatMessage = { role: "user", content: msg };
    setMessages((m) => [...m, userMsg, { role: "assistant", content: "" }]);
    setLoading(true);

    try {
      const res = await fetch("/api/ai/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken() ?? ""}`,
        },
        body: JSON.stringify({ thread_id: activeThreadId, message: msg }),
      });
      if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = "";
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });

        const events = buf.split("\n\n");
        buf = events.pop() ?? ""; // keep incomplete trailing chunk

        for (const evt of events) {
          const line = evt.trim();
          if (!line.startsWith("data:")) continue;
          const payload = line.slice(5).trim();
          if (payload === "[DONE]") continue;

          try {
            const parsed = JSON.parse(payload);

            if (parsed.thread_id && !activeThreadId) {
              setActiveThreadId(parsed.thread_id);
            }
            if (parsed.status) {
              setStatusMsg(parsed.status);
              continue;
            }
            if (parsed.content !== undefined) {
              setStatusMsg("");
              accumulated += parsed.content;
              setMessages((m) => {
                const u = [...m];
                u[u.length - 1] = { role: "assistant", content: accumulated };
                return u;
              });
            }
          } catch {
            /* skip malformed line */
          }
        }
      }

      if (!accumulated) {
        setMessages((m) => {
          const u = [...m];
          u[u.length - 1] = { role: "assistant", content: "I couldn't generate a response. Please try again." };
          return u;
        });
      }
      // Refresh the sidebar so the new/updated thread (and its title) shows
      qc.invalidateQueries({ queryKey: ["chat", "threads"] });
    } catch {
      setMessages((m) => {
        const u = [...m];
        u[u.length - 1] = {
          role: "assistant",
          content: "⚠️ Could not reach the AI service. Make sure the API is running and `GEMINI_API_KEY` is set in `.env`.",
        };
        return u;
      });
    } finally {
      setLoading(false);
      setStatusMsg("");
    }
  };

  const isEmpty = messages.length === 0;

  return (
    <div className="flex h-screen bg-slate-50">
      <ChatThreadSidebar activeId={activeThreadId} onSelect={loadThread} onNewChat={newChat} />

      {/* Chat area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className="bg-white border-b px-6 py-3.5 flex items-center gap-3 shadow-sm flex-shrink-0">
          <div className="w-9 h-9 rounded-full bg-gradient-to-br from-purple-500 to-blue-600 flex items-center justify-center shadow-md">
            <Bot size={18} className="text-white" />
          </div>
          <div>
            <h2 className="font-semibold text-slate-800 text-sm">ERP AI Assistant</h2>
            <p className="text-[11px] text-slate-400">Gemini 2.5 Flash · 7 live data tools</p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${loading ? "bg-yellow-400 animate-pulse" : "bg-green-400"}`} />
            <span className="text-xs text-slate-500">{loading ? "Thinking…" : "Ready"}</span>
          </div>
        </div>

        {/* Messages / empty state */}
        <div className="flex-1 overflow-y-auto">
          {isEmpty ? (
            <div className="h-full flex flex-col items-center justify-center px-6 text-center">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-purple-500 to-blue-600 flex items-center justify-center shadow-lg mb-4">
                <Sparkles size={26} className="text-white" />
              </div>
              <h1 className="text-xl font-semibold text-slate-800 mb-1.5">How can I help you today?</h1>
              <p className="text-sm text-slate-400 max-w-md mb-6">
                Ask anything about your 2,000+ employees, departments, teams, payroll, and attendance — I query the live database.
              </p>
              <div className="grid sm:grid-cols-2 gap-2 max-w-2xl w-full">
                {SUGGESTED.map((q) => (
                  <button
                    key={q}
                    onClick={() => send(q)}
                    disabled={loading}
                    className="text-left text-sm border border-slate-200 bg-white text-slate-600 px-4 py-3 rounded-xl hover:border-blue-300 hover:bg-blue-50/50 transition-colors disabled:opacity-40"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto px-4 md:px-6 py-6 space-y-5">
              {messages.map((m, i) => (
                <div key={i} className={`flex gap-3 ${m.role === "user" ? "flex-row-reverse" : "flex-row"}`}>
                  <div
                    className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 self-end ${
                      m.role === "user" ? "bg-blue-600" : "bg-gradient-to-br from-purple-500 to-blue-600"
                    }`}
                  >
                    {m.role === "user" ? <User size={14} className="text-white" /> : <Bot size={14} className="text-white" />}
                  </div>
                  <div
                    className={`rounded-2xl px-4 py-2.5 text-sm shadow-sm ${
                      m.role === "user"
                        ? "bg-blue-600 text-white rounded-tr-sm max-w-xl whitespace-pre-wrap"
                        : "bg-white text-slate-700 rounded-tl-sm border border-slate-100 max-w-2xl"
                    }`}
                  >
                    {m.role === "user" ? (
                      m.content
                    ) : m.content ? (
                      <MarkdownMessage content={m.content} />
                    ) : loading && i === messages.length - 1 ? (
                      <span className="flex items-center gap-2 text-slate-400">
                        <Loader2 size={14} className="animate-spin" />
                        <span>{statusMsg || "Thinking…"}</span>
                      </span>
                    ) : null}
                    {m.tools_used && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {m.tools_used.split(",").map((t) => (
                          <span key={t} className="inline-flex items-center gap-1 text-[10px] bg-purple-50 text-purple-600 px-1.5 py-0.5 rounded border border-purple-100">
                            <Zap size={9} /> {t}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}

              {loading && statusMsg && (
                <div className="flex items-center gap-2 pl-11">
                  <span className="inline-flex items-center gap-1.5 bg-purple-50 text-purple-700 text-xs px-3 py-1.5 rounded-full border border-purple-100 font-medium">
                    <Zap size={11} className="animate-pulse" /> {statusMsg}
                  </span>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Input bar */}
        <div className="bg-white border-t px-4 md:px-6 py-3.5 flex-shrink-0">
          <div className="flex items-end gap-3 max-w-3xl mx-auto">
            <textarea
              className="flex-1 border border-slate-200 rounded-xl px-4 py-3 text-sm outline-none resize-none focus:ring-2 focus:ring-blue-300 focus:border-transparent max-h-36 bg-slate-50"
              placeholder="Ask about employees, payroll, attendance, teams…  (Enter to send, Shift+Enter for newline)"
              value={input}
              rows={1}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = `${Math.min(e.target.scrollHeight, 144)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              disabled={loading}
            />
            <button
              onClick={() => send()}
              disabled={!input.trim() || loading}
              className="bg-blue-600 text-white rounded-xl p-3.5 hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex-shrink-0 shadow-sm"
            >
              {loading ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
            </button>
          </div>
          <p className="text-center text-[11px] text-slate-300 mt-2">
            Powered by Gemini 2.5 Flash · FastAPI tools · Responses use live ERP data
          </p>
        </div>
      </div>
    </div>
  );
}
