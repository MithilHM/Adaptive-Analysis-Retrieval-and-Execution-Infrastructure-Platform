"use client";

import React, { useState } from 'react';
import { FlaskConical, Trophy, Loader2, Zap, FileText, Hash, AlertTriangle } from 'lucide-react';

interface ArmMetrics {
  faithfulness?: number | null;
  answer_relevance?: number | null;
  context_relevance?: number | null;
  triad_avg?: number | null;
  skipped?: boolean;
}
interface ArmResult {
  arm: string;
  label: string;
  answer: string;
  error?: string | null;
  num_contexts: number;
  total_latency_ms: number;
  retrieval_latency_ms: number;
  generation_latency_ms: number;
  input_tokens: number;
  output_tokens: number;
  citations: string[];
  extra: Record<string, any>;
  metrics: ArmMetrics;
  contexts?: {
    doc_id: string;
    content: string;
    title: string;
    source: string;
    score: number;
  }[];
}
interface CompareResponse {
  query_text: string;
  arms: ArmResult[];
  winner: string | null;
  metric_framework: string;
  error?: string;
}

const SAMPLES = [
  "How does Dijkstra's algorithm find shortest paths?",
  'Explain the divide-and-conquer strategy used in mergesort',
  'What is the time-complexity analysis of quicksort?',
  'How does branch and bound solve the knapsack problem?',
];

const TRIAD = [
  { key: 'faithfulness', label: 'Faithfulness' },
  { key: 'answer_relevance', label: 'Answer Relevance' },
  { key: 'context_relevance', label: 'Context Relevance' },
] as const;

function pct(v?: number | null): string {
  return v === null || v === undefined ? '—' : `${Math.round(v * 100)}%`;
}
function barColor(v?: number | null): string {
  if (v === null || v === undefined) return 'bg-slate-200';
  if (v >= 0.75) return 'bg-emerald-500';
  if (v >= 0.5) return 'bg-amber-500';
  return 'bg-red-400';
}

function MetricBar({ label, value }: { label: string; value?: number | null }) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex justify-between text-[11px] text-slate-500">
        <span>{label}</span>
        <span className="font-semibold text-slate-700">{pct(value)}</span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
        <div className={`h-full rounded-full ${barColor(value)}`} style={{ width: value ? `${value * 100}%` : '0%' }} />
      </div>
    </div>
  );
}

// ---------- Lightweight rich text renderer with citation tooltips ----------
function renderInline(text: string, keyBase: string, citationsMap?: Record<string, string>): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  const regex = /(\*\*[^*]+\*\*)|(\[(?:Citation:\s*)?[A-Za-z0-9\-_ .]+\])/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let i = 0;
  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith('**')) {
      parts.push(
        <strong key={`${keyBase}-b-${i}`} className="font-medium text-[#202124]">
          {token.slice(2, -2)}
        </strong>
      );
    } else {
      const cleanToken = token.replace(/[\[\]]/g, '').trim();
      const citationKey = cleanToken.replace(/^Citation:\s*/i, '').trim();
      const docTitle = (citationsMap && citationsMap[citationKey]) || 'Reference Document';
      parts.push(
        <span
          key={`${keyBase}-c-${i}`}
          className="relative group inline-flex items-center rounded-md bg-[#e8f0fe] text-[#1a73e8] text-[10px] font-medium px-1.5 py-0.5 mx-0.5 border border-[#d2e3fc] cursor-help"
        >
          {cleanToken}
          <span className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-2 hidden group-hover:block z-50 w-64 bg-slate-900 text-white text-[11.5px] rounded-lg p-2.5 shadow-xl border border-slate-700 leading-normal text-left font-normal normal-case">
            <span className="font-semibold border-b border-slate-700 pb-1 mb-1 text-blue-400 flex items-center gap-1">
              <FileText className="w-3.5 h-3.5 shrink-0" /> Grounded Source
            </span>
            <span className="text-white font-medium block break-words max-h-12 overflow-y-auto mb-0.5">{docTitle}</span>
            <span className="text-[9px] text-slate-400 block mt-1">AARE-X Authentic Reference</span>
            <span className="absolute top-full left-1/2 -translate-x-1/2 border-[6px] border-transparent border-t-slate-900" />
          </span>
        </span>
      );
    }
    lastIndex = regex.lastIndex;
    i++;
  }
  if (lastIndex < text.length) parts.push(text.slice(lastIndex));
  return parts;
}

function RichText({ text, citationsMap }: { text: string; citationsMap?: Record<string, string> }) {
  const lines = text.split('\n');
  return (
    <div className="flex flex-col gap-1.5">
      {lines.map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={idx} className="h-1" />;
        if (trimmed.startsWith('### ')) {
          return (
            <div key={idx} className="text-[15px] font-normal text-[#1a0dab] mt-1">
              {trimmed.slice(4)}
            </div>
          );
        }
        const isBullet = /^[-*]\s/.test(trimmed);
        const numbered = trimmed.match(/^(\d+)\.\s(.*)/);
        if (isBullet) {
          return (
            <div key={idx} className="flex gap-2 pl-1">
              <span className="text-[#1a73e8] mt-[3px] text-[8px]">●</span>
              <span className="flex-1">{renderInline(trimmed.replace(/^[-*]\s/, ''), `l-${idx}`, citationsMap)}</span>
            </div>
          );
        }
        if (numbered) {
          return (
            <div key={idx} className="flex gap-2">
              <span className="text-[#1a73e8] font-medium text-[11px]">{numbered[1]}.</span>
              <span className="flex-1">{renderInline(numbered[2], `l-${idx}`, citationsMap)}</span>
            </div>
          );
        }
        return <p key={idx}>{renderInline(line, `l-${idx}`, citationsMap)}</p>;
      })}
    </div>
  );
}

function ArmCard({ res, isWinner }: { res: ArmResult; isWinner: boolean }) {
  const m = res.metrics || {};
  const citationsMap: Record<string, string> = {};
  if (res.contexts) {
    res.contexts.forEach((c, idx) => {
      const title = c.title || c.source || `Document ${idx + 1}`;
      citationsMap[`Doc-${idx + 1}`] = title;
      citationsMap[`Doc ${idx + 1}`] = title;
    });
  }

  return (
    <div
      className={`flex flex-col gap-3 rounded-2xl border p-4 bg-white ${
        isWinner ? 'border-emerald-400 shadow-md ring-1 ring-emerald-200' : 'border-slate-200'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-800 leading-tight">{res.label}</h3>
        {isWinner && (
          <span className="flex items-center gap-1 text-[10px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full shrink-0">
            <Trophy className="w-3 h-3" /> WINNER
          </span>
        )}
      </div>

      {res.error ? (
        <div className="flex items-center gap-2 text-xs text-red-600 bg-red-50 border border-red-200 rounded-lg p-2">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" /> {res.error}
        </div>
      ) : (
        <>
          {/* RAG triad metrics */}
          <div className="flex flex-col gap-2">
            {TRIAD.map((t) => (
              <MetricBar key={t.key} label={t.label} value={(m as any)[t.key]} />
            ))}
            {m.skipped && <span className="text-[10px] text-slate-400 italic">judge skipped (no Gemini key)</span>}
          </div>

          {/* ops chips */}
          <div className="flex flex-wrap gap-2 text-[10px] text-slate-600">
            <span className="flex items-center gap-1 bg-slate-50 border border-slate-200 rounded px-1.5 py-0.5">
              <Zap className="w-3 h-3 text-amber-500" /> {Math.round(res.total_latency_ms)} ms
            </span>
            <span className="flex items-center gap-1 bg-slate-50 border border-slate-200 rounded px-1.5 py-0.5">
              <Hash className="w-3 h-3 text-blue-500" /> {res.input_tokens + res.output_tokens} tok
            </span>
            <span className="flex items-center gap-1 bg-slate-50 border border-slate-200 rounded px-1.5 py-0.5">
              <FileText className="w-3 h-3 text-slate-400" /> {res.num_contexts} ctx
            </span>
          </div>

          {/* arm-specific note */}
          {res.extra?.selected_sections && (
            <div className="text-[10px] text-slate-500">
              <span className="font-semibold">Reasoned to:</span> {res.extra.selected_sections.join(', ') || '—'}
            </div>
          )}
          {res.extra?.entities && (
            <div className="text-[10px] text-slate-500">
              <span className="font-semibold">Entities:</span> {res.extra.entities.join(', ') || '—'}
            </div>
          )}

          {/* answer */}
          <div className="text-xs text-slate-700 whitespace-pre-wrap leading-relaxed max-h-64 overflow-y-auto border-t border-slate-100 pt-2">
            {res.answer ? (
              <RichText text={res.answer} citationsMap={citationsMap} />
            ) : (
              <span className="text-slate-400 italic">no answer produced</span>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export default function RagLabPage() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<CompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (q: string) => {
    const text = q.trim();
    if (!text || loading) return;
    setLoading(true);
    setError(null);
    setData(null);
    try {
      const res = await fetch('/api/rag-compare', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: text }),
      });
      const json = await res.json();
      if (!res.ok || json.error) throw new Error(json.error || `request failed (${res.status})`);
      setData(json);
    } catch (e: any) {
      setError(e?.message || 'Comparison failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto flex flex-col gap-6 py-6">
      {/* Header */}
      <div className="flex flex-col gap-1.5 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2">
          <FlaskConical className="w-5 h-5 text-blue-600" />
          <h2 className="text-2xl font-bold tracking-tight text-slate-800">RAG Lab — Architecture Comparison</h2>
        </div>
        <p className="text-slate-500 text-sm">
          Run one query across four RAG architectures and score each with the reference-free{' '}
          <span className="font-semibold text-slate-700">RAG triad</span> (faithfulness · answer-relevance ·
          context-relevance, via LLM-as-judge) plus latency and tokens. The winner is the highest triad average.
        </p>
      </div>

      {/* Query input */}
      <div className="flex flex-col gap-3">
        <div className="flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && run(query)}
            placeholder="Ask something about your indexed documents…"
            className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-300"
          />
          <button
            onClick={() => run(query)}
            disabled={loading || !query.trim()}
            className="flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50 hover:bg-blue-700 transition"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FlaskConical className="w-4 h-4" />}
            {loading ? 'Comparing…' : 'Compare'}
          </button>
        </div>
        <div className="flex flex-wrap gap-2">
          {SAMPLES.map((s) => (
            <button
              key={s}
              onClick={() => {
                setQuery(s);
                run(s);
              }}
              disabled={loading}
              className="text-[11px] text-slate-500 bg-slate-50 border border-slate-200 rounded-full px-3 py-1 hover:bg-slate-100 disabled:opacity-50"
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 text-sm text-red-600 bg-red-50 border border-red-200 rounded-xl p-3">
          <AlertTriangle className="w-4 h-4 shrink-0" /> {error}
        </div>
      )}

      {loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-64 rounded-2xl border border-slate-200 bg-slate-50 animate-pulse" />
          ))}
        </div>
      )}

      {data && !loading && (
        <div className="flex flex-col gap-3">
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
            {data.arms.map((res) => (
              <ArmCard key={res.arm} res={res} isWinner={data.winner === res.arm} />
            ))}
          </div>
          <p className="text-[11px] text-slate-400 px-1">{data.metric_framework}</p>
        </div>
      )}
    </div>
  );
}
