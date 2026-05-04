"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { sendChat, sendFeedback } from "../lib/api";

type Msg = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sql?: string;
  queryId?: string;
  feedback?: "approved" | "rejected" | null;
  route?: string;
};

const SUGGESTIONS = [
  "Top 5 selling artists",
  "How many invoices were issued in 2010",
  "Total revenue by country",
  "Which genre has the most tracks",
];

function genId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

export default function Chat() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string>("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setSessionId(genId());
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTo({
        top: scrollRef.current.scrollHeight,
        behavior: "smooth",
      });
    }
  }, [messages, loading]);

  async function handleSend(textValue: string) {
    const trimmed = textValue.trim();
    if (!trimmed || loading) return;

    const userMsg: Msg = {
      id: genId(),
      role: "user",
      content: trimmed,
    };
    setMessages((m) => [...m, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const history = messages.map((m) => ({
        message: m.content,
        is_assistant: m.role === "assistant",
      }));
      const res = await sendChat({
        query: trimmed,
        session_id: sessionId,
        history,
      });
      const assistantMsg: Msg = {
        id: genId(),
        role: "assistant",
        content: res.output,
        sql: res.sql || undefined,
        queryId: res.query_id,
        feedback: null,
        route: res.route,
      };
      setMessages((m) => [...m, assistantMsg]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unknown error";
      setMessages((m) => [
        ...m,
        {
          id: genId(),
          role: "assistant",
          content: `Sorry, something went wrong: ${msg}`,
        },
      ]);
    } finally {
      setLoading(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }

  async function handleFeedback(msg: Msg, kind: "approve" | "reject") {
    if (!msg.queryId || msg.feedback) return;
    try {
      await sendFeedback(msg.queryId, kind);
      setMessages((all) =>
        all.map((m) =>
          m.id === msg.id
            ? { ...m, feedback: kind === "approve" ? "approved" : "rejected" }
            : m
        )
      );
    } catch (err) {
      console.error(err);
    }
  }

  return (
    <div className="flex flex-col h-[calc(100vh-180px)] min-h-[480px] bg-white border border-slate-200 rounded-lg shadow-sm">
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-5 space-y-4">
        {messages.length === 0 && (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">
              Try one of these to get started:
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => handleSend(s)}
                  className="px-3 py-1.5 text-sm border border-slate-300 rounded-full text-slate-700 hover:bg-slate-50 hover:border-slate-400 transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>
            <p className="text-xs text-slate-400 pt-2">
              Ask follow-ups like &quot;for 2011&quot; or &quot;sort
              ascending&quot; — context is preserved per session.
            </p>
          </div>
        )}

        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[88%] rounded-lg px-4 py-3 ${
                m.role === "user"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-900"
              }`}
            >
              {m.role === "user" ? (
                <p className="text-sm whitespace-pre-wrap">{m.content}</p>
              ) : (
                <>
                  <div className="markdown-body text-sm">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {m.content}
                    </ReactMarkdown>
                  </div>

                  {m.sql && (
                    <details className="mt-3 text-xs">
                      <summary className="cursor-pointer text-slate-500 hover:text-slate-700 select-none">
                        View SQL
                        {m.route ? (
                          <span className="ml-2 text-slate-400">
                            ({m.route})
                          </span>
                        ) : null}
                      </summary>
                      <pre className="mt-2 p-2 bg-slate-900 text-slate-100 rounded overflow-x-auto text-xs">
                        <code>{m.sql}</code>
                      </pre>
                    </details>
                  )}

                  {m.queryId && (
                    <div className="mt-3 flex items-center gap-2 text-xs">
                      {!m.feedback ? (
                        <>
                          <span className="text-slate-500">
                            Was this correct?
                          </span>
                          <button
                            onClick={() => handleFeedback(m, "approve")}
                            className="px-2 py-0.5 border border-slate-300 rounded hover:bg-emerald-50 hover:border-emerald-400 transition-colors"
                          >
                            Yes
                          </button>
                          <button
                            onClick={() => handleFeedback(m, "reject")}
                            className="px-2 py-0.5 border border-slate-300 rounded hover:bg-rose-50 hover:border-rose-400 transition-colors"
                          >
                            No
                          </button>
                        </>
                      ) : m.feedback === "approved" ? (
                        <span className="text-emerald-700">
                          Marked as correct — saved to references.
                        </span>
                      ) : (
                        <span className="text-rose-700">
                          Marked as incorrect.
                        </span>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-slate-100 rounded-lg px-4 py-3 text-slate-500 dot-pulse">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend(input);
        }}
        className="border-t border-slate-200 px-4 py-3 flex gap-2"
      >
        <input
          ref={inputRef}
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about Chinook data..."
          disabled={loading}
          className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-400 focus:border-transparent disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="px-4 py-2 text-sm bg-slate-900 text-white rounded-md hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          Send
        </button>
      </form>
    </div>
  );
}
