"use client";

import React, { useState } from "react";
import {
  BrainCircuit,
  Building2,
  CheckCircle2,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useToast } from "@/components/ui/ToastProvider";
import { apiFetch } from "@/lib/api";
import { AIStructuredResponse } from "@/types";

const SAMPLE_QUESTIONS = [
  "Why is Medicine X at risk of stockout?",
  "Which facilities have surplus Medicine Y?",
  "Which medicines may expire soon?",
  "What redistribution opportunity should be prioritized?",
  "Which medicines need procurement attention?",
];

export default function AIInsightsPage() {
  const { toast } = useToast();
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<AIStructuredResponse | null>(null);

  const askQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (trimmed.length < 3) return;
    setQuestion(trimmed);
    setLoading(true);
    try {
      const res = await apiFetch<AIStructuredResponse>(
        "/intelligence/ai/query",
        {
          method: "POST",
          body: JSON.stringify({ question: trimmed }),
        }
      );
      setResponse(res);
    } catch (err) {
      toast({
        title: "AI query failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6 max-w-5xl mx-auto">
        <div>
          <div className="flex items-center gap-2.5">
            <BrainCircuit className="h-6 w-6 text-[#39C9E8]" />
            <h1 className="text-2xl font-bold">AI Decision Intelligence</h1>
          </div>
          <p className="text-sm text-[#A8B8D0] mt-1">
            Ask natural-language supply-chain questions grounded strictly in
            live backend inventory, prediction, and redistribution records.
          </p>
        </div>

        {/* Prompt Input Card */}
        <div className="rounded-2xl bg-[#10284A] border border-white/10 p-5 space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              askQuestion(question);
            }}
            className="flex flex-col sm:flex-row gap-3"
          >
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about stockouts, surplus facilities, expiry risks, or redistribution priorities..."
              className="flex-1 px-4 py-3 rounded-xl bg-[#142E52] border border-white/10 text-sm text-[#F5F8FF] placeholder-[#A8B8D0]/60 focus:outline-none focus:border-[#3289F6]"
            />
            <button
              type="submit"
              disabled={loading || question.trim().length < 3}
              className="px-5 py-3 rounded-xl bg-[#3289F6] hover:bg-[#2574db] text-sm font-semibold text-white inline-flex items-center justify-center gap-2 transition disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              {loading ? "Analyzing..." : "Analyze"}
            </button>
          </form>

          <div className="flex flex-wrap gap-2">
            {SAMPLE_QUESTIONS.map((sq) => (
              <button
                key={sq}
                type="button"
                onClick={() => askQuestion(sq)}
                className="px-3 py-1.5 rounded-xl bg-[#142E52] hover:bg-[#1a3a66] border border-white/10 text-xs text-[#A8B8D0] hover:text-white transition"
              >
                {sq}
              </button>
            ))}
          </div>
        </div>

        {/* Structured Response */}
        {loading && (
          <div className="rounded-2xl bg-[#10284A] border border-white/10 p-8 text-center text-sm text-[#A8B8D0] animate-pulse">
            Retrieving live backend context and generating structured analysis...
          </div>
        )}

        {!loading && response && (
          <div className="rounded-2xl bg-[#10284A] border border-[#3289F6]/30 p-6 space-y-5 shadow-xl">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#39C9E8]" />
                <span className="text-sm font-semibold text-[#F5F8FF]">
                  {response.question}
                </span>
              </div>
              <span className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-[#142E52] border border-[#3289F6]/30 text-[#39C9E8]">
                Engine:{" "}
                {response.engine === "gemini"
                  ? "Gemini AI (Grounded)"
                  : "Deterministic Fallback Engine"}
              </span>
            </div>

            <div className="space-y-4 text-sm">
              <div className="rounded-xl bg-[#142E52] p-4 border border-white/5">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#F05A72] mb-1">
                  Problem Identified
                </p>
                <p className="text-[#F5F8FF]">{response.problem_identified}</p>
              </div>

              <div className="grid md:grid-cols-2 gap-4">
                <div className="rounded-xl bg-[#142E52] p-4 border border-white/5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-[#39C9E8] mb-2">
                    Relevant Evidence
                  </p>
                  <ul className="space-y-1.5 text-xs text-[#A8B8D0]">
                    {response.relevant_evidence.map((ev, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-[#19D69A] shrink-0 mt-0.5" />
                        <span>{ev}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-xl bg-[#142E52] p-4 border border-white/5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-[#39C9E8] mb-2">
                    Affected Facilities
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {response.affected_facilities.length === 0 ? (
                      <span className="text-xs text-[#A8B8D0]">
                        Network-wide
                      </span>
                    ) : (
                      response.affected_facilities.map((fac) => (
                        <span
                          key={fac}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#10284A] border border-white/10 text-xs text-[#F5F8FF]"
                        >
                          <Building2 className="h-3 w-3 text-[#39C9E8]" />
                          {fac}
                        </span>
                      ))
                    )}
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-[#19D69A]/10 p-4 border border-[#19D69A]/30">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#19D69A] mb-1">
                  Suggested Action
                </p>
                <p className="text-[#F5F8FF] font-medium">
                  {response.suggested_action}
                </p>
              </div>

              <div className="rounded-xl bg-[#142E52] p-4 border border-white/5">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#A8B8D0] mb-1">
                  Reasoning
                </p>
                <p className="text-xs text-[#A8B8D0] leading-relaxed">
                  {response.reasoning}
                </p>
              </div>

              <div className="flex items-start gap-2 text-xs text-[#A8B8D0] pt-1">
                <ShieldAlert className="h-4 w-4 text-[#F6A43A] shrink-0 mt-0.5" />
                <span>
                  <strong>Limitations &amp; Uncertainty:</strong>{" "}
                  {response.limitations_or_uncertainty}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
