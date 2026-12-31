import { useCallback, useEffect, useRef, useState } from "react";
import {
  BookOpenCheck,
  ExternalLink,
  Loader2,
  MessageSquare,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { askAssistant, getAssistantHealth } from "../api/assistant";
import { parseApiError } from "../api/client";
import { ErrorBanner } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import type { AssistantCitation, AssistantHealthResponse } from "../types/assistant";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: AssistantCitation[];
  insufficientInfo?: boolean;
  generationMode?: string;
}

const SUGGESTED_QUESTIONS = [
  "How can I improve soil health before planting rice?",
  "What are common causes of yellow leaves in tomato plants?",
  "How should I manage irrigation during a dry spell?",
  "What are the symptoms of nitrogen deficiency?",
  "What precautions should I take before applying fertilizer?",
];

export default function AssistantPage() {
  const [health, setHealth] = useState<AssistantHealthResponse | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [crop, setCrop] = useState("");
  const [location, setLocation] = useState("");
  const [conversationId, setConversationId] = useState<string | undefined>(undefined);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const loadHealth = useCallback(async () => {
    try {
      const resp = await getAssistantHealth();
      setHealth(resp);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const sendQuestion = async (rawText: string) => {
    const trimmed = rawText.trim();
    if (!trimmed || sending) return;
    setError(null);
    setSending(true);

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");

    try {
      const resp = await askAssistant({
        question: trimmed,
        crop: crop.trim() || undefined,
        location: location.trim() || undefined,
        conversation_id: conversationId,
      });
      setConversationId(resp.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: resp.answer,
          sources: resp.sources,
          insufficientInfo: resp.insufficient_information,
          generationMode: resp.generation_mode,
        },
      ]);
    } catch (err) {
      setError(parseApiError(err).message);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendQuestion(question);
  };

  const clearChat = () => {
    setMessages([]);
    setConversationId(undefined);
    setError(null);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Main Chat Panel */}
      <section className="card-surface flex min-h-[600px] flex-col overflow-hidden lg:col-span-8">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#e3eae5] bg-sage-50/60 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <BookOpenCheck className="h-5 w-5 text-forest-700" />
            <div>
              <h2 className="text-sm font-semibold text-stone-900">
                Agricultural Knowledge Assistant (RAG)
              </h2>
              <p className="text-[11px] text-stone-500">
                Mode: <code className="rounded bg-white px-1 py-0.5">extractive_retrieval</code>{" "}
                · FAISS + all-MiniLM-L6-v2 (no local LLM)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <StatusBadge tone={health?.ready ? "green" : "amber"} dot>
              {health?.ready
                ? `${health.documents_indexed} docs · ${health.chunks_indexed} chunks`
                : "Index Not Built"}
            </StatusBadge>
            {messages.length > 0 && (
              <button
                type="button"
                onClick={clearChat}
                className="rounded-lg border border-stone-200 bg-white p-1.5 text-stone-500 hover:bg-stone-50 hover:text-stone-700"
                title="Clear conversation"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-5">
          {messages.length === 0 ? (
            <div className="py-10 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-50 text-forest-700">
                <MessageSquare className="h-6 w-6" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-stone-900">
                Ask an evidence-based farming question
              </h3>
              <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-stone-600">
                Answers are retrieved directly from verified agricultural extension documents
                with explicit citations. The assistant never invents pesticide dosages or
                fertilizer quantities.
              </p>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    msg.role === "user"
                      ? "bg-forest-800 text-white"
                      : msg.insufficientInfo
                        ? "border border-amber-200 bg-amber-50 text-amber-950"
                        : "border border-[#e3eae5] bg-sage-50/70 text-stone-800"
                  }`}
                >
                  <p className="whitespace-pre-line">{msg.content}</p>

                  {msg.sources && msg.sources.length > 0 && (
                    <div className="mt-3 border-t border-[#d8e5dd] pt-2.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
                        Retrieved Sources
                      </p>
                      <ul className="mt-1.5 space-y-1">
                        {msg.sources.map((src, i) => (
                          <li key={`${src.document_name}-${i}`} className="text-xs text-stone-700">
                            <span className="font-medium">{src.title}</span> — {src.publisher}
                            {src.page_number ? ` (p. ${src.page_number})` : ""}
                            {src.source_url && (
                              <a
                                href={src.source_url}
                                target="_blank"
                                rel="noreferrer"
                                className="ml-1.5 inline-flex items-center gap-0.5 text-forest-700 underline underline-offset-2"
                              >
                                Source <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-stone-500">
              <Loader2 className="h-4 w-4 animate-spin text-forest-700" />
              Retrieving relevant extension documents…
            </div>
          )}

          {error && <ErrorBanner title="Assistant request failed" message={error} />}
          <div ref={endRef} />
        </div>

        {/* Input */}
        <form onSubmit={handleSubmit} className="border-t border-[#e3eae5] bg-white p-4">
          <div className="flex gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about rice soil health, tomato leaf spots, irrigation, IPM…"
              className="flex-1 rounded-xl border border-[#d4e1d9] px-4 py-2.5 text-sm text-stone-900 outline-none focus:border-forest-600 focus:ring-2 focus:ring-emerald-100"
            />
            <button
              type="submit"
              disabled={sending || question.trim().length < 3}
              className="inline-flex items-center gap-2 rounded-xl bg-forest-800 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-forest-900 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              Send
            </button>
          </div>
        </form>
      </section>

      {/* Side Context & Suggested Questions */}
      <aside className="space-y-5 lg:col-span-4">
        <section className="card-surface p-5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-forest-700" />
            <h3 className="text-sm font-semibold text-stone-900">Suggested Questions</h3>
          </div>
          <div className="mt-3 space-y-2">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                disabled={sending}
                onClick={() => void sendQuestion(q)}
                className="w-full rounded-xl border border-[#dde8e1] bg-sage-50/60 px-3.5 py-2.5 text-left text-xs text-stone-700 transition hover:border-forest-500 hover:bg-sage-100/70 disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>
        </section>

        <section className="card-surface p-5">
          <h3 className="text-sm font-semibold text-stone-900">Optional Context</h3>
          <p className="mt-1 text-xs text-stone-500">
            Helps focus retrieval (not stored as personal account data).
          </p>
          <div className="mt-3 space-y-3">
            <div>
              <label htmlFor="ctx-crop" className="mb-1 block text-xs font-medium text-stone-700">
                Crop Name
              </label>
              <input
                id="ctx-crop"
                type="text"
                value={crop}
                onChange={(e) => setCrop(e.target.value)}
                placeholder="e.g. rice, tomato"
                className="w-full rounded-xl border border-[#d4e1d9] px-3 py-2 text-xs outline-none focus:border-forest-600"
              />
            </div>
            <div>
              <label htmlFor="ctx-loc" className="mb-1 block text-xs font-medium text-stone-700">
                Location / Climate
              </label>
              <input
                id="ctx-loc"
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="e.g. Maharashtra, Tamil Nadu"
                className="w-full rounded-xl border border-[#d4e1d9] px-3 py-2 text-xs outline-none focus:border-forest-600"
              />
            </div>
          </div>
        </section>
      </aside>
    </div>
  );
}
