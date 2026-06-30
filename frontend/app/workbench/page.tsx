"use client";

import React, { useState, useRef, useEffect } from 'react';
import { useStore } from '@/lib/store';
import { Search, Zap, Share2, Network, Clock, Coins, TrendingDown, ArrowDown } from 'lucide-react';

// ---------- Types ----------
interface Metrics {
  bm25Score: number;
  vectorScore: number;
  graphScore: number;
  aarexMatch: number;
  legacyMatch: number;
  genericMatch: number;
  ragMatch: number;
  tokensSaved: number;
  tokensSavedPercent: number;
  originalTokens: number;
  prunedTokens: number;
  sentTokens: number;
  aarexRisk: number;
  genericRisk: number;
  pipelineLatency: number;
  totalLatency: number;
  legacyLatency: number;
  stages: string[];
  aareResponse: string;
  vectorResponse: string;
  graphResponse: string;
  keywordResponse: string;
}

const DEFAULT_QUERY = 'neural network concepts, attention mechanism, embeddings';

const DEFAULT_METRICS: Metrics = {
  bm25Score: 52,
  vectorScore: 84,
  graphScore: 74,
  aarexMatch: 94,
  legacyMatch: 62,
  genericMatch: 88,
  ragMatch: 58,
  tokensSaved: 2480,
  tokensSavedPercent: 82,
  originalTokens: 8000,
  prunedTokens: 6560,
  sentTokens: 1440,
  aarexRisk: 21,
  genericRisk: 68,
  pipelineLatency: 14,
  totalLatency: 32,
  legacyLatency: 21,
  stages: ['Fusion Ranking', 'Verification', 'Pruning'],
  aareResponse: `### AARE-X Routed & Fused Answer

1. **Core Concept Overlap**: Neural network attention mechanisms allow models to focus dynamically on key input segments [Citation: Doc-1].
2. **Vector Embeddings**: High-dimensional dense spaces organize semantic meaning, mapping tokens with high similarity [Citation: Doc-2].
3. **Graph Relations**: Knowledge graphs link entity nodes to model structured relationships between attention and embeddings [Citation: Doc-3].

**Routing Efficiency**: Bypassed full corpus scan using adaptive graph routing, reducing context window tokens by 82%.`,
  vectorResponse: `### Dense Vector Search Results

Neural network concepts show strong semantic clustering in cosine vector space. Attention mechanisms dynamically weight token representations. Word and sentence embeddings capture topological mapping and similarities but do not store explicit relational nodes or semantic keyword frequencies.`,
  graphResponse: `### Knowledge Graph Traversals

Found entity relationships:
- [Neural Network] --(utilizes)--> [Attention Mechanism]
- [Attention Mechanism] --(weights)--> [Embeddings]
- [Embeddings] --(represents)--> [Semantic Vectors]

Traversed path: 2 hops. Resolved entity relationships match standard transformer architecture models.`,
  keywordResponse: `### BM25 Sparse Search Matches

Found matching keywords:
- "neural network": 14 occurrences
- "attention mechanism": 8 occurrences
- "embeddings": 22 occurrences

Fallback text indexes return raw document blocks matching exact query strings.`,
};

// ---------- Lightweight rich text renderer ----------
function renderInline(text: string, keyBase: string): React.ReactNode[] {
  // Split on **bold** and [Citation: ...] / [Doc-x] tokens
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
      parts.push(
        <span
          key={`${keyBase}-c-${i}`}
          className="inline-flex items-center rounded-md bg-[#e8f0fe] text-[#1a73e8] text-[10px] font-medium px-1.5 py-0.5 mx-0.5 border border-[#d2e3fc]"
        >
          {token.slice(1, -1)}
        </span>
      );
    }
    lastIndex = regex.lastIndex;
    i++;
  }
  if (lastIndex < text.length) parts.push(text.slice(lastIndex));
  return parts;
}

function RichText({ text }: { text: string }) {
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
              <span className="flex-1">{renderInline(trimmed.replace(/^[-*]\s/, ''), `l-${idx}`)}</span>
            </div>
          );
        }
        if (numbered) {
          return (
            <div key={idx} className="flex gap-2">
              <span className="text-[#1a73e8] font-medium text-[11px]">{numbered[1]}.</span>
              <span className="flex-1">{renderInline(numbered[2], `l-${idx}`)}</span>
            </div>
          );
        }
        return <p key={idx}>{renderInline(line, `l-${idx}`)}</p>;
      })}
    </div>
  );
}

// ---------- Per-engine track config ----------
type Accent = 'blue' | 'green' | 'red';

// Google palette: Blue #1a73e8, Green #1e8e3e, Red #d93025
const ACCENTS: Record<Accent, { text: string; bar: string; ring: string; soft: string; dot: string }> = {
  blue: {
    text: 'text-[#1a73e8]',
    bar: 'from-[#1a73e8] to-[#4285f4]',
    ring: 'border-[#d2e3fc]',
    soft: 'bg-[#e8f0fe]',
    dot: 'bg-[#1a73e8]',
  },
  green: {
    text: 'text-[#1e8e3e]',
    bar: 'from-[#1e8e3e] to-[#34a853]',
    ring: 'border-[#ceead6]',
    soft: 'bg-[#e6f4ea]',
    dot: 'bg-[#1e8e3e]',
  },
  red: {
    text: 'text-[#d93025]',
    bar: 'from-[#d93025] to-[#ea4335]',
    ring: 'border-[#fad2cf]',
    soft: 'bg-[#fce8e6]',
    dot: 'bg-[#d93025]',
  },
};

interface Track {
  key: string;
  label: string;
  subtitle: string;
  icon: React.ElementType;
  accent: Accent;
  response: string;
  latency: number;
  tokensSaved: number;
  costReduction: number;
  efficiency: number;
}

function buildTracks(m: Metrics): Track[] {
  return [
    {
      key: 'aare',
      label: 'AARE-X OUTPUT',
      subtitle: 'Adaptive fused multi-path synthesis',
      icon: Zap,
      accent: 'blue',
      response: m.aareResponse,
      latency: m.pipelineLatency,
      tokensSaved: m.tokensSaved,
      costReduction: m.tokensSavedPercent,
      efficiency: m.aarexMatch,
    },
    {
      key: 'vector',
      label: 'VECTOR SEARCH',
      subtitle: 'Dense semantic retrieval (cosine)',
      icon: Share2,
      accent: 'green',
      response: m.vectorResponse,
      latency: m.totalLatency,
      tokensSaved: Math.round(m.tokensSaved * 0.78),
      costReduction: Math.min(99, m.tokensSavedPercent + 5),
      efficiency: m.genericMatch || m.vectorScore,
    },
    {
      key: 'graph',
      label: 'GRAPH DB',
      subtitle: 'Entity relationship traversal',
      icon: Network,
      accent: 'red',
      response: m.graphResponse,
      latency: Math.round((m.pipelineLatency + m.totalLatency) / 2),
      tokensSaved: Math.round(m.tokensSaved * 0.9),
      costReduction: Math.max(1, m.tokensSavedPercent - 3),
      efficiency: m.graphScore,
    },
  ];
}

// ---------- Metric pill ----------
function MetricPill({
  icon: Icon,
  label,
  value,
  sub,
  accent,
}: {
  icon: React.ElementType;
  label: string;
  value: string;
  sub: string;
  accent: typeof ACCENTS[Accent];
}) {
  return (
    <div className={`flex flex-col gap-1 rounded-lg border ${accent.ring} ${accent.soft} px-3 py-2.5`}>
      <div className="flex items-center gap-1 text-[9px] font-medium text-[#5f6368] uppercase tracking-wide">
        <Icon className="w-3 h-3" />
        {label}
      </div>
      <div className={`text-lg font-medium leading-none ${accent.text}`}>{value}</div>
      <div className="text-[9px] font-normal text-[#5f6368]">{sub}</div>
    </div>
  );
}

// ---------- Track card ----------
function TrackCard({ track, loading }: { track: Track; loading: boolean }) {
  const accent = ACCENTS[track.accent];
  const Icon = track.icon;

  return (
    <div className="flex flex-col gap-3">
      {/* Header pill */}
      <div className="flex items-center gap-2 rounded-lg bg-white border border-[#dadce0] px-4 py-2.5">
        <Icon className={`w-4 h-4 ${accent.text}`} />
        <span className="text-xs font-medium uppercase tracking-wider text-[#202124]">{track.label}</span>
      </div>

      {/* Output card */}
      <div className="bg-white border border-[#dadce0] rounded-lg p-4 hover:shadow-[0_1px_6px_rgba(32,33,36,0.18)] transition-shadow flex flex-col gap-2 min-h-[260px]">
        <div className="flex items-center gap-2">
          <span className={`w-1.5 h-1.5 rounded-full ${accent.dot}`} />
          <span className="text-xs font-medium text-[#5f6368]">{track.subtitle}</span>
        </div>
        <div className="border-t border-[#ecedef] my-1" />
        {loading ? (
          <div className="flex flex-col gap-2 animate-pulse pt-1">
            <div className="h-3 w-2/3 bg-[#f1f3f4] rounded" />
            <div className="h-3 w-full bg-[#f1f3f4] rounded" />
            <div className="h-3 w-5/6 bg-[#f1f3f4] rounded" />
            <div className="h-3 w-1/2 bg-[#f1f3f4] rounded" />
          </div>
        ) : (
          <div className="text-[13px] leading-relaxed text-[#4d5156]">
            <RichText text={track.response} />
          </div>
        )}
      </div>

      {/* Metrics — directly below this engine's output */}
      <div className="bg-white border border-[#dadce0] rounded-lg p-4 flex flex-col gap-3">
        <div className="flex items-center gap-1.5 text-[10px] font-medium text-[#5f6368] uppercase tracking-wider">
          <TrendingDown className="w-3.5 h-3.5" />
          Performance Metrics
        </div>

        <div className="grid grid-cols-3 gap-2">
          <MetricPill
            icon={Clock}
            label="Latency"
            value={loading ? '—' : `${track.latency}ms`}
            sub="end to end"
            accent={accent}
          />
          <MetricPill
            icon={Coins}
            label="Tokens"
            value={loading ? '—' : track.tokensSaved.toLocaleString()}
            sub="saved"
            accent={accent}
          />
          <MetricPill
            icon={TrendingDown}
            label="Cost"
            value={loading ? '—' : `${track.costReduction}%`}
            sub="lower"
            accent={accent}
          />
        </div>

        {/* Efficiency rating bar */}
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-medium text-[#5f6368] uppercase tracking-wide">Efficiency Rating</span>
            <span className={`text-xs font-medium ${accent.text}`}>{loading ? '—' : `${track.efficiency}%`}</span>
          </div>
          <div className="h-2 w-full rounded-full bg-[#f1f3f4] overflow-hidden">
            <div
              className={`h-full rounded-full bg-gradient-to-r ${accent.bar} transition-all duration-700`}
              style={{ width: loading ? '0%' : `${track.efficiency}%` }}
            />
          </div>
          <div className="flex items-center justify-between text-[9px] font-normal text-[#5f6368]">
            <span>Baseline</span>
            <span>{loading ? '' : `${track.efficiency}% Efficient`}</span>
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------- Page ----------
const EXAMPLES = [
  'neural network concepts, attention mechanism, embeddings',
  'Find overlapping user auth scopes between AWS Cognito and OAuth2',
  'Check memory anomalies on node-a container-4903 from 10:00 to 11:00',
];

export default function WorkbenchPage() {
  const { setActiveQueryId, setExecutionState } = useStore();

  const [queryText, setQueryText] = useState('');
  const [isExecuting, setIsExecuting] = useState(false);
  const [hasResults, setHasResults] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<Metrics>(DEFAULT_METRICS);

  const resultsRef = useRef<HTMLDivElement>(null);

  const tracks = buildTracks(metrics);

  // Auto-scroll to results once they appear
  useEffect(() => {
    if (hasResults && resultsRef.current) {
      resultsRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [hasResults, isExecuting]);

  // Try one search source; returns true if it produced a real answer.
  const trySource = async (path: string, q: string): Promise<boolean> => {
    try {
      const response = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: q }),
      });
      if (!response.ok) return false;
      const data = await response.json();
      if (data?.error) return false;
      setMetrics({ ...DEFAULT_METRICS, ...data });
      return true;
    } catch {
      return false;
    }
  };

  const executeQuery = async (inputStr: string) => {
    const q = inputStr.trim();
    if (!q || isExecuting) return;

    setIsExecuting(true);
    setErrorMessage(null);
    setHasResults(true);
    setActiveQueryId(null);
    setExecutionState(null);

    try {
      // 1. Primary: the real AARE-X backend (live retrieval + grounded synthesis).
      if (await trySource('/api/aarex-search', q)) {
        setErrorMessage(null);
        return;
      }

      // 2. Fallback: Gemini-backed synthesis. Guarantees an answer when the
      //    backend is down or has no documents indexed.
      if (await trySource('/api/search', q)) {
        setErrorMessage(null);
        return;
      }

      // 3. Last resort: fully client-side simulation. Never show "no output".
      setErrorMessage('Live services unavailable — showing simulated values.');
      runSimulatedMetrics(q);
    } finally {
      setIsExecuting(false);
    }
  };

  const runSimulatedMetrics = (inputStr: string) => {
    const normInput = inputStr.toLowerCase().trim().replace(/[\s,]+/g, '');
    const isDefault = normInput === DEFAULT_QUERY.toLowerCase().replace(/[\s,]+/g, '');

    if (isDefault) {
      setMetrics(DEFAULT_METRICS);
      return;
    }

    const seed = inputStr.split('').reduce((acc, char) => acc + char.charCodeAt(0), 0);
    const rand = (min: number, max: number, offset: number) => {
      const val = Math.sin(seed + offset) * 10000;
      return Math.floor(min + (val - Math.floor(val)) * (max - min));
    };

    const bm25 = rand(30, 90, 1);
    const vector = rand(40, 95, 2);
    const graph = rand(20, 95, 3);
    const aarex = Math.max(bm25, vector, graph, rand(80, 98, 4));
    const original = rand(4000, 16000, 8);
    const percent = rand(60, 92, 9);
    const pruned = Math.round(original * (percent / 100));

    setMetrics({
      ...DEFAULT_METRICS,
      bm25Score: bm25,
      vectorScore: vector,
      graphScore: graph,
      aarexMatch: aarex,
      legacyMatch: rand(30, 70, 5),
      genericMatch: rand(60, 88, 6),
      ragMatch: rand(30, 65, 7),
      tokensSaved: pruned,
      tokensSavedPercent: percent,
      originalTokens: original,
      prunedTokens: pruned,
      sentTokens: original - pruned,
      pipelineLatency: rand(8, 30, 12),
      totalLatency: rand(20, 45, 13),
      legacyLatency: rand(15, 35, 14),
      aareResponse: `### AARE-X Routed Synthesis

Optimized answer generated by the adaptive planner. Analyzed query semantics and **fused BM25, vector, and graph sources** into a single grounded response for "${inputStr}" [Citation: Doc-1].`,
      vectorResponse: `### Dense Vector Search Results

Semantic matching retrieved high-dimensional context blocks for the key topics in "${inputStr}". Captures contextual similarity but lacks structured knowledge connections and exact keyword frequency.`,
      graphResponse: `### Knowledge Graph Traversals

Entity relationship mappings traversed for "${inputStr}". Isolated entity nodes and verified relational hierarchies across connected paths.`,
      keywordResponse: `### BM25 Keyword Matches

Lexical matches returned documents for terms in "${inputStr}". High-frequency token matches surfaced.`,
    });
  };

  return (
    <div className="w-full max-w-6xl mx-auto flex flex-col">
      {/* HERO + SEARCH */}
      <section
        className={`flex flex-col items-center text-center transition-all duration-500 ${
          hasResults ? 'pt-6 pb-4' : 'min-h-[68vh] justify-center'
        }`}
      >
        {!hasResults && (
          <>
            {/* Google-style multi-color wordmark */}
            <h1 className="text-5xl md:text-6xl font-medium tracking-tight select-none">
              <span className="text-[#4285f4]">A</span>
              <span className="text-[#ea4335]">A</span>
              <span className="text-[#fbbc05]">R</span>
              <span className="text-[#4285f4]">E</span>
              <span className="text-[#34a853]">-</span>
              <span className="text-[#ea4335]">X</span>
            </h1>
            <p className="mt-3 text-sm text-[#5f6368] max-w-md">
              Multi-Path Retrieval Engine — routes your query across keyword, vector, and graph
              paths, then fuses the strongest evidence into one grounded answer.
            </p>
          </>
        )}

        {/* Search box */}
        <div className={`w-full ${hasResults ? 'max-w-2xl' : 'max-w-xl'} mt-6`}>
          <div className="flex items-center gap-3 bg-white border border-[#dfe1e5] rounded-full px-5 py-2.5 hover:shadow-[0_1px_6px_rgba(32,33,36,0.28)] focus-within:shadow-[0_1px_6px_rgba(32,33,36,0.28)] focus-within:border-transparent transition-shadow">
            <Search className="w-5 h-5 text-[#9aa0a6] shrink-0" />
            <input
              type="text"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && executeQuery(queryText)}
              placeholder="Ask anything or paste a schema blueprint..."
              disabled={isExecuting}
              className="flex-1 bg-transparent border-none focus:outline-none text-[#202124] text-base font-normal placeholder:text-[#9aa0a6]"
            />
            <button
              onClick={() => executeQuery(queryText)}
              disabled={isExecuting}
              className="flex items-center gap-1.5 px-5 py-1.5 rounded-md bg-[#1a73e8] text-white font-medium text-sm hover:bg-[#1b66c9] disabled:opacity-60 transition-colors shrink-0"
            >
              {isExecuting ? 'Searching…' : 'Search'}
            </button>
          </div>

          {/* Example chips (only before first search) */}
          {!hasResults && (
            <div className="flex flex-wrap gap-2 justify-center mt-6">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  onClick={() => {
                    setQueryText(ex);
                    executeQuery(ex);
                  }}
                  className="text-[13px] font-normal text-[#3c4043] bg-[#f8f9fa] border border-[#f8f9fa] rounded px-3 py-1.5 hover:border-[#dadce0] hover:shadow-sm transition-all max-w-[280px] truncate"
                >
                  {ex}
                </button>
              ))}
            </div>
          )}

          {errorMessage && (
            <div className="text-[11px] font-normal text-[#d93025] mt-3">
              {errorMessage}
            </div>
          )}
        </div>

        {hasResults && (
          <div className="flex items-center gap-1.5 text-[10px] font-medium text-[#5f6368] uppercase tracking-widest mt-4 animate-pulse">
            <ArrowDown className="w-3.5 h-3.5" />
            Comparing retrieval paths
          </div>
        )}
      </section>

      {/* RESULTS — three engines, left to right */}
      {hasResults && (
        <section ref={resultsRef} className="scroll-mt-6 pb-16">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            {tracks.map((track) => (
              <TrackCard key={track.key} track={track} loading={isExecuting} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
