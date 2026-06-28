"use client";

import React from 'react';
import { GitCompare, X, Check, RefreshCw, ShieldCheck } from 'lucide-react';

/* ------------------------------------------------------------------ */
/*  Reusable SVG primitives                                            */
/* ------------------------------------------------------------------ */

interface BoxProps {
  x: number;
  y: number;
  w: number;
  h: number;
  title: string;
  sub?: string;
  fill?: string;
  stroke?: string;
  titleColor?: string;
  accent?: string;
  fontSize?: number;
}

function BoxNode({
  x, y, w, h, title, sub,
  fill = '#ffffff',
  stroke = '#cbd5e1',
  titleColor = '#1e293b',
  accent,
  fontSize = 14,
}: BoxProps) {
  const cx = x + w / 2;
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={10} fill={fill} stroke={stroke} strokeWidth={1.5} />
      {accent && <rect x={x} y={y} width={6} height={h} rx={3} fill={accent} />}
      <text
        x={cx}
        y={sub ? y + h / 2 - 7 : y + h / 2}
        textAnchor="middle"
        dominantBaseline="middle"
        fontSize={fontSize}
        fontWeight={600}
        fill={titleColor}
      >
        {title}
      </text>
      {sub && (
        <text x={cx} y={y + h / 2 + 11} textAnchor="middle" dominantBaseline="middle" fontSize={11} fill="#64748b">
          {sub}
        </text>
      )}
    </g>
  );
}

function VArrow({ x, y1, y2, color = '#94a3b8' }: { x: number; y1: number; y2: number; color?: string }) {
  return <line x1={x} y1={y1} x2={x} y2={y2} stroke={color} strokeWidth={1.75} markerEnd="url(#arrow)" />;
}

/* ------------------------------------------------------------------ */
/*  Diagram data                                                       */
/* ------------------------------------------------------------------ */

const RETRIEVERS = [
  { label: 'BM25', x: 716 },
  { label: 'Vector', x: 832 },
  { label: 'Graph', x: 948 },
  { label: 'Temporal', x: 1064 },
];
const CHIP_W = 100;
const CHIP_Y = 374;
const CHIP_H = 46;

export default function ComparePage() {
  const cxL = 310; // left column centre (naive)
  const cxR = 940; // right column centre (AARE-X)
  const wL = 280;
  const wR = 300;

  return (
    <div className="max-w-6xl mx-auto flex flex-col gap-6 py-6">
      {/* Header */}
      <div className="flex flex-col gap-1.5 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2">
          <GitCompare className="w-5 h-5 text-blue-600" />
          <h2 className="text-2xl font-bold tracking-tight text-slate-800">
            Naive RAG vs. AARE-X
          </h2>
        </div>
        <p className="text-slate-500 text-sm">
          Most retrieval systems are a straight line: embed, search, stuff into a prompt, answer.
          AARE-X is a control system — it plans a custom path per query, retrieves four ways at once,
          and checks its own answer before returning it.
        </p>
      </div>

      {/* Diagram */}
      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-4 overflow-x-auto">
        <svg viewBox="0 0 1280 880" className="font-sans w-full min-w-[1000px] h-auto" role="img" aria-label="Architecture comparison diagram">
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill="#94a3b8" />
            </marker>
            <marker id="arrowAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill="#d97706" />
            </marker>
            <marker id="arrowGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" fill="#10b981" />
            </marker>
          </defs>

          {/* Divider */}
          <line x1={600} y1={40} x2={600} y2={840} stroke="#e2e8f0" strokeWidth={1.5} strokeDasharray="4 6" />

          {/* Panel titles */}
          <text x={cxL} y={40} textAnchor="middle" fontSize={16} fontWeight={700} fill="#64748b">
            Naive / Vanilla RAG
          </text>
          <text x={cxR} y={40} textAnchor="middle" fontSize={16} fontWeight={700} fill="#2563eb">
            AARE-X Adaptive Engine
          </text>

          {/* ===================== LEFT: NAIVE ===================== */}
          <BoxNode x={cxL - wL / 2} y={110} w={wL} h={56} title="User Query" fill="#f8fafc" stroke="#e2e8f0" titleColor="#475569" />
          <VArrow x={cxL} y1={166} y2={240} />
          <BoxNode x={cxL - wL / 2} y={240} w={wL} h={56} title="Vector Search" sub="single embedding lookup" fill="#f1f5f9" stroke="#cbd5e1" titleColor="#475569" />
          <VArrow x={cxL} y1={296} y2={370} />
          <BoxNode x={cxL - wL / 2} y={370} w={wL} h={56} title="LLM" sub="stuff all chunks into the prompt" fill="#f1f5f9" stroke="#cbd5e1" titleColor="#475569" />
          <VArrow x={cxL} y1={426} y2={500} />
          <BoxNode x={cxL - wL / 2} y={500} w={wL} h={56} title="Answer" sub="returned as-is, no grounding check" fill="#f1f5f9" stroke="#cbd5e1" titleColor="#475569" />

          {/* Limitations card */}
          <rect x={cxL - 200} y={600} width={400} height={222} rx={12} fill="#fafafa" stroke="#e2e8f0" />
          <text x={cxL - 178} y={628} fontSize={13} fontWeight={700} fill="#64748b">WHERE IT FALLS SHORT</text>
          {[
            'One fixed path for every query',
            'Vector-only recall — misses keywords & entities',
            'No contradiction or confidence check',
            'No retry — wrong context = wrong answer',
            'No fallback if the LLM API fails',
            'Single process — collapses under load',
          ].map((t, i) => (
            <g key={i}>
              <text x={cxL - 178} y={662 + i * 27} fontSize={13} fill="#dc2626" fontWeight={700}>✕</text>
              <text x={cxL - 158} y={662 + i * 27} fontSize={12.5} fill="#475569">{t}</text>
            </g>
          ))}

          {/* ===================== RIGHT: AARE-X ===================== */}
          {/* Resilience banner */}
          <rect x={700} y={78} width={480} height={40} rx={10} fill="#eff6ff" stroke="#bfdbfe" />
          <text x={940} y={98} textAnchor="middle" fontSize={12} fontWeight={700} fill="#1d4ed8">RESILIENCE LAYER</text>
          <text x={940} y={111} textAnchor="middle" fontSize={10.5} fill="#3b82f6">
            JWT · sliding-window rate-limit · load-shed @429 · semantic cache (KNN, &lt;20ms)
          </text>

          <BoxNode x={cxR - wR / 2} y={140} w={wR} h={52} title="User Query" stroke="#bfdbfe" />
          <VArrow x={cxR} y1={192} y2={218} />
          <BoxNode x={cxR - wR / 2} y={218} w={wR} h={52} title="Query Intelligence" sub="classify intent · spaCy NER" stroke="#bfdbfe" accent="#3b82f6" />
          <VArrow x={cxR} y1={270} y2={296} />
          <BoxNode x={cxR - wR / 2} y={296} w={wR} h={52} title="Adaptive DAG Planner" sub="builds a per-query NetworkX graph" stroke="#93c5fd" accent="#2563eb" />

          {/* fan-out lines: planner -> retrievers */}
          {RETRIEVERS.map((r) => (
            <line key={`d-${r.label}`} x1={cxR} y1={348} x2={r.x + CHIP_W / 2} y2={CHIP_Y} stroke="#94a3b8" strokeWidth={1.5} markerEnd="url(#arrow)" />
          ))}
          {/* retriever chips */}
          {RETRIEVERS.map((r) => (
            <BoxNode key={r.label} x={r.x} y={CHIP_Y} w={CHIP_W} h={CHIP_H} title={r.label} fill="#ecfdf5" stroke="#6ee7b7" titleColor="#047857" fontSize={13} />
          ))}
          <text x={940} y={362} textAnchor="middle" fontSize={10} fill="#64748b" fontStyle="italic">parallel · async fan-out · per-retriever SLA timeout</text>
          {/* converge lines: retrievers -> fusion */}
          {RETRIEVERS.map((r) => (
            <line key={`c-${r.label}`} x1={r.x + CHIP_W / 2} y1={CHIP_Y + CHIP_H} x2={cxR} y2={452} stroke="#94a3b8" strokeWidth={1.5} markerEnd="url(#arrow)" />
          ))}

          <BoxNode x={cxR - wR / 2} y={452} w={wR} h={52} title="RRF Fusion + Rerank" sub="reciprocal rank fusion · cross-encoder" stroke="#bfdbfe" accent="#3b82f6" />
          <VArrow x={cxR} y1={504} y2={530} />
          <BoxNode x={cxR - wR / 2} y={530} w={wR} h={52} title="Verification" sub="NLI contradiction · confidence score" stroke="#fcd34d" accent="#d97706" />
          <VArrow x={cxR} y1={582} y2={608} />
          <BoxNode x={cxR - wR / 2} y={608} w={wR} h={52} title="Context Optimizer" sub="MMR token budgeting (~80% prune)" stroke="#bfdbfe" accent="#3b82f6" />
          <VArrow x={cxR} y1={660} y2={686} />
          <BoxNode x={cxR - wR / 2} y={686} w={wR} h={52} title="LLM Gateway" sub="circuit breaker → graceful fallback" stroke="#bfdbfe" accent="#3b82f6" />
          <VArrow x={cxR} y1={738} y2={764} />
          <BoxNode x={cxR - wR / 2} y={764} w={wR} h={52} title="Grounded, Cited Answer" stroke="#6ee7b7" fill="#ecfdf5" titleColor="#047857" accent="#10b981" />

          {/* Feedback loop: Verify -> back to retrieval */}
          <path
            d="M1090,556 H1218 V397 H1170"
            fill="none"
            stroke="#d97706"
            strokeWidth={1.75}
            strokeDasharray="5 5"
            markerEnd="url(#arrowAmber)"
          />
          <text x={1234} y={477} textAnchor="middle" fontSize={11} fontWeight={600} fill="#b45309" transform="rotate(90 1234 477)">
            ↺ low confidence → expand retrieval &amp; retry
          </text>

          {/* Circuit-breaker fallback branch */}
          <rect x={612} y={690} width={172} height={44} rx={9} fill="#fffbeb" stroke="#fcd34d" />
          <text x={698} y={708} textAnchor="middle" fontSize={11.5} fontWeight={600} fill="#b45309">mock fallback</text>
          <text x={698} y={722} textAnchor="middle" fontSize={10} fill="#92400e">local, grounded — no API</text>
          <line x1={790} y1={712} x2={784} y2={712} stroke="#d97706" strokeWidth={1.75} strokeDasharray="5 5" markerEnd="url(#arrowAmber)" />
          <text x={788} y={680} textAnchor="end" fontSize={10} fill="#b45309" fontStyle="italic">if API down / breaker open</text>
        </svg>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-500 px-1">
        <span className="flex items-center gap-1.5"><span className="inline-block w-3 h-3 rounded-sm bg-emerald-100 border border-emerald-300" /> Parallel retrieval strategy</span>
        <span className="flex items-center gap-1.5"><span className="inline-block w-6 border-t-2 border-dashed border-amber-500" /> Self-correction / fallback path</span>
        <span className="flex items-center gap-1.5"><RefreshCw className="w-3.5 h-3.5 text-amber-600" /> Verification can re-trigger retrieval</span>
      </div>

      {/* Differentiator callouts */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="border border-slate-200 rounded-2xl p-5 bg-slate-50/50">
          <div className="flex items-center gap-2 mb-3">
            <div className="p-1.5 bg-slate-200 rounded-lg"><X className="w-4 h-4 text-slate-500" /></div>
            <h3 className="font-bold text-slate-700 text-sm">What everyone else ships</h3>
          </div>
          <ul className="flex flex-col gap-2 text-sm text-slate-600">
            {[
              'A single linear chain, identical for every query',
              'Vector search only',
              'No self-verification — hallucinations pass through',
              'One shot — no retry on weak evidence',
              'A notebook or monolith that breaks under load',
            ].map((t) => (
              <li key={t} className="flex items-start gap-2">
                <X className="w-4 h-4 text-red-400 mt-0.5 shrink-0" />
                <span>{t}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="border border-blue-200 rounded-2xl p-5 bg-blue-50/40">
          <div className="flex items-center gap-2 mb-3">
            <div className="p-1.5 bg-blue-100 rounded-lg"><ShieldCheck className="w-4 h-4 text-blue-600" /></div>
            <h3 className="font-bold text-blue-800 text-sm">What AARE-X does differently</h3>
          </div>
          <ul className="flex flex-col gap-2 text-sm text-slate-700">
            {[
              'Classifies each query and plans a custom execution DAG',
              'BM25 + Vector + Graph + Temporal, fused and reranked',
              'NLI contradiction & confidence check before answering',
              'Re-retrieves with an expanded graph when confidence is low',
              '9 microservices, Celery, K8s + HPA, circuit breakers, semantic cache',
            ].map((t) => (
              <li key={t} className="flex items-start gap-2">
                <Check className="w-4 h-4 text-emerald-500 mt-0.5 shrink-0" />
                <span>{t}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Takeaway */}
      <div className="rounded-2xl bg-slate-900 text-slate-100 p-5 flex items-center gap-4">
        <div className="p-2.5 bg-blue-600/20 rounded-xl border border-blue-500/30">
          <GitCompare className="w-5 h-5 text-blue-400" />
        </div>
        <p className="text-sm leading-relaxed">
          <span className="font-bold text-white">The one-line pitch:</span>{' '}
          Naive RAG runs the same pipeline once and hopes it&apos;s right. AARE-X plans a path per query,
          retrieves four ways in parallel, and <span className="text-emerald-400 font-semibold">verifies its own answer — re-retrieving if it isn&apos;t confident</span>,
          all behind production-grade resilience.
        </p>
      </div>
    </div>
  );
}
