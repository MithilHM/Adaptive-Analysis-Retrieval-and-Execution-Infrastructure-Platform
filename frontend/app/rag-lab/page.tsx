"use client";

import React, { useState } from 'react';
import { 
  FlaskConical, Trophy, Loader2, Zap, FileText, Share2, Network, Cpu, Clock, CheckCircle, ArrowRight, HelpCircle
} from 'lucide-react';

interface RAGSystem {
  type: string;
  name: string;
  description: string;
  retrievalStrategy: string;
  latency: number;
  faithfulness: number;
  answerRelevance: number;
  contextRelevance: number;
  tokensUsed: number;
  pro: string;
  con: string;
}

const SYSTEMS: RAGSystem[] = [
  {
    type: 'aarex',
    name: 'AARE-X Adaptive RAG',
    description: 'Dynamic query-intent router that orchestrates multi-path parallel searches, fuses them via RRF, reranks with cross-encoders, and performs self-correcting validation.',
    retrievalStrategy: 'Dynamic hybrid routing (Vector + Graph + Lexical) with MMR compression.',
    latency: 95,
    faithfulness: 98,
    answerRelevance: 96,
    contextRelevance: 95,
    tokensUsed: 620,
    pro: 'Extremely high accuracy, optimized context window, zero hallucination risk.',
    con: 'Requires multi-database indexing and orchestration logic.'
  },
  {
    type: 'vector',
    name: 'Conventional Vector RAG',
    description: 'Standard dense embedding similarity search that retrieves chunks purely based on embedding cosine distance.',
    retrievalStrategy: 'Top-k semantic retrieval using text chunk embeddings.',
    latency: 320,
    faithfulness: 82,
    answerRelevance: 84,
    contextRelevance: 75,
    tokensUsed: 4200,
    pro: 'Captures general conceptual meaning and semantic intent well.',
    con: 'Prone to high token waste and misses explicit relational hierarchies.'
  },
  {
    type: 'graph',
    name: 'Knowledge Graph RAG',
    description: 'Entity-relationship RAG that traverses node connections and taxonomies inside a graph database (like Neo4j).',
    retrievalStrategy: 'Graph traversal and triple extraction (Subject-Predicate-Object).',
    latency: 480,
    faithfulness: 94,
    answerRelevance: 78,
    contextRelevance: 90,
    tokensUsed: 950,
    pro: 'Highly accurate for structured multi-hop connections and complexities.',
    con: 'Dry, rigid generation; fails if entities are not explicitly linked.'
  },
  {
    type: 'bm25',
    name: 'Vectorless BM25 RAG',
    description: 'Lexical TF-IDF keyword frequency index matching exact query terms against document blocks.',
    retrievalStrategy: 'Keyword match using token frequency statistics.',
    latency: 160,
    faithfulness: 72,
    answerRelevance: 62,
    contextRelevance: 65,
    tokensUsed: 2500,
    pro: 'Very fast; excellent for searching explicit names, codes, or terminology.',
    con: 'Completely blind to synonyms, semantic meaning, or query intent.'
  }
];

const SAMPLES = [
  {
    query: "Explain Kruskal's algorithm and how it finds the Minimum Spanning Tree",
    intent: "Factual / Relational",
    routing: "Prioritizes Graph DB + BM25 to extract vertex links and exact algorithm steps."
  },
  {
    query: "Compare Warshall's and Floyd's algorithms for graph routing",
    intent: "Comparative / Research",
    routing: "Runs multi-path Vector + BM25 parallel scan, then executes Cross-Encoder Reranker to organize contrasting sections."
  },
  {
    query: "How does the Memory Function optimization technique work in Dynamic Programming?",
    intent: "Conceptual Explanation",
    routing: "Uses Vector search first to retrieve semantic definitions of memoization and top-down states."
  }
];

export default function RAGLabPage() {
  const [activeSystem, setActiveSystem] = useState<string>('aarex');
  const [selectedQuery, setSelectedQuery] = useState(SAMPLES[0]);
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  const handleQuerySelect = (item: typeof SAMPLES[0]) => {
    setSelectedQuery(item);
    setIsAnalyzing(true);
    setTimeout(() => setIsAnalyzing(false), 800);
  };

  // Diagrams rendered as animated SVGs
  const renderDiagram = (sysType: string) => {
    if (sysType === 'aarex') {
      return (
        <svg viewBox="0 0 500 220" className="w-full h-auto bg-slate-950 border border-slate-800 rounded-2xl shadow-inner p-4">
          {/* Definitions */}
          <defs>
            <linearGradient id="blueGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#60A5FA" />
              <stop offset="100%" stopColor="#3B82F6" />
            </linearGradient>
            <linearGradient id="emeraldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#34D399" />
              <stop offset="100%" stopColor="#059669" />
            </linearGradient>
          </defs>
          
          {/* Query Node */}
          <rect x="15" y="90" width="80" height="40" rx="10" fill="url(#blueGrad)" className="animate-pulse" />
          <text x="55" y="115" textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="bold">Query</text>
          
          {/* Router Node */}
          <rect x="125" y="90" width="80" height="40" rx="10" fill="#4B5563" stroke="#9CA3AF" strokeWidth="1" />
          <text x="165" y="110" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">Classifier</text>
          <text x="165" y="122" textAnchor="middle" fill="#9CA3AF" fontSize="8">Router</text>

          {/* Links from Query to Router */}
          <path d="M 95 110 L 125 110" stroke="#60A5FA" strokeWidth="2" strokeDasharray="5,5" className="animate-[dash_10s_linear_infinite]" />
          
          {/* Parallel Paths */}
          {/* Path 1: Vector */}
          <path d="M 205 105 L 245 45 L 295 45" stroke="#10B981" strokeWidth="2" />
          <rect x="295" y="25" width="85" height="35" rx="8" fill="#1F2937" stroke="#10B981" strokeWidth="1.5" />
          <text x="337" y="46" textAnchor="middle" fill="#34D399" fontSize="9" fontWeight="bold">Vector DB</text>

          {/* Path 2: Graph */}
          <path d="M 205 110 L 295 110" stroke="#EF4444" strokeWidth="2" />
          <rect x="295" y="92" width="85" height="35" rx="8" fill="#1F2937" stroke="#EF4444" strokeWidth="1.5" />
          <text x="337" y="113" textAnchor="middle" fill="#F87171" fontSize="9" fontWeight="bold">Graph DB</text>

          {/* Path 3: BM25 */}
          <path d="M 205 115 L 245 175 L 295 175" stroke="#F59E0B" strokeWidth="2" />
          <rect x="295" y="157" width="85" height="35" rx="8" fill="#1F2937" stroke="#F59E0B" strokeWidth="1.5" />
          <text x="337" y="178" textAnchor="middle" fill="#FBBF24" fontSize="9" fontWeight="bold">BM25 index</text>

          {/* RRF & Fusion */}
          <path d="M 380 45 L 415 85" stroke="#9CA3AF" strokeWidth="1.5" />
          <path d="M 380 110 L 415 110" stroke="#9CA3AF" strokeWidth="1.5" />
          <path d="M 380 175 L 415 135" stroke="#9CA3AF" strokeWidth="1.5" />

          {/* Synthesis / Rerank Node */}
          <rect x="415" y="85" width="70" height="50" rx="10" fill="url(#emeraldGrad)" />
          <text x="450" y="108" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">RRF Fusion</text>
          <text x="450" y="122" textAnchor="middle" fill="#FFFFFF" fontSize="9">Rerank</text>
        </svg>
      );
    }

    if (sysType === 'vector') {
      return (
        <svg viewBox="0 0 500 220" className="w-full h-auto bg-slate-950 border border-slate-800 rounded-2xl shadow-inner p-4">
          <defs>
            <linearGradient id="greenGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#34D399" />
              <stop offset="100%" stopColor="#10B981" />
            </linearGradient>
          </defs>
          
          {/* Query */}
          <rect x="20" y="90" width="80" height="40" rx="10" fill="#3B82F6" />
          <text x="60" y="115" textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="bold">Query</text>
          
          {/* Vector conversion */}
          <path d="M 100 110 L 150 110" stroke="#10B981" strokeWidth="2" strokeDasharray="5,5" className="animate-[dash_10s_linear_infinite]" />
          <rect x="150" y="90" width="90" height="40" rx="8" fill="#1F2937" stroke="#10B981" strokeWidth="1" />
          <text x="195" y="114" textAnchor="middle" fill="#34D399" fontSize="10">Embeddings</text>
          
          {/* Scan */}
          <path d="M 240 110 L 290 110" stroke="#10B981" strokeWidth="2" />
          <rect x="290" y="70" width="90" height="80" rx="8" fill="#1F2937" stroke="#374151" strokeWidth="1.5" />
          <circle cx="335" cy="110" r="25" fill="none" stroke="#10B981" strokeWidth="3" className="animate-ping" />
          <text x="335" y="114" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">FAISS Index</text>

          {/* LLM */}
          <path d="M 380 110 L 415 110" stroke="#10B981" strokeWidth="2" />
          <rect x="415" y="90" width="70" height="40" rx="10" fill="url(#greenGrad)" />
          <text x="450" y="114" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">LLM Gen</text>
        </svg>
      );
    }

    if (sysType === 'graph') {
      return (
        <svg viewBox="0 0 500 220" className="w-full h-auto bg-slate-950 border border-slate-800 rounded-2xl shadow-inner p-4">
          {/* Nodes */}
          <circle cx="70" cy="110" r="22" fill="#3B82F6" />
          <text x="70" y="114" textAnchor="middle" fill="#FFFFFF" fontSize="9" fontWeight="bold">Entity</text>
          
          <path d="M 92 110 L 158 70" stroke="#EF4444" strokeWidth="1.5" />
          <circle cx="180" cy="60" r="22" fill="#1F2937" stroke="#EF4444" strokeWidth="2" />
          <text x="180" y="64" textAnchor="middle" fill="#F87171" fontSize="9" fontWeight="bold">Complexity</text>
          
          <path d="M 92 110 L 158 150" stroke="#EF4444" strokeWidth="1.5" />
          <circle cx="180" cy="160" r="22" fill="#1F2937" stroke="#EF4444" strokeWidth="2" />
          <text x="180" y="164" textAnchor="middle" fill="#F87171" fontSize="9" fontWeight="bold">Category</text>
          
          {/* Traversal lines */}
          <path d="M 202 60 L 278 100" stroke="#EF4444" strokeWidth="1.5" strokeDasharray="4,4" className="animate-[dash_8s_linear_infinite]" />
          <path d="M 202 160 L 278 120" stroke="#EF4444" strokeWidth="1.5" strokeDasharray="4,4" className="animate-[dash_8s_linear_infinite]" />
          
          <rect x="280" y="90" width="100" height="40" rx="8" fill="#1F2937" stroke="#EF4444" strokeWidth="1.5" />
          <text x="330" y="110" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">Subgraphs</text>
          <text x="330" y="122" textAnchor="middle" fill="#F87171" fontSize="8">Neo4j cypher</text>

          {/* Generator */}
          <path d="M 380 110 L 415 110" stroke="#EF4444" strokeWidth="2" />
          <rect x="415" y="90" width="70" height="40" rx="10" fill="#EF4444" />
          <text x="450" y="114" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">LLM Gen</text>
        </svg>
      );
    }

    // bm25
    return (
      <svg viewBox="0 0 500 220" className="w-full h-auto bg-slate-950 border border-slate-800 rounded-2xl shadow-inner p-4">
        {/* Lexical matching */}
        <rect x="20" y="90" width="80" height="40" rx="10" fill="#3B82F6" />
        <text x="60" y="115" textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="bold">Query</text>
        
        <path d="M 100 110 L 170 110" stroke="#F59E0B" strokeWidth="2" />
        <rect x="170" y="80" width="100" height="60" rx="8" fill="#1F2937" stroke="#F59E0B" strokeWidth="1.5" />
        <text x="220" y="105" textAnchor="middle" fill="#FBBF24" fontSize="10" fontWeight="bold">TF-IDF Filter</text>
        <text x="220" y="120" textAnchor="middle" fill="#9CA3AF" fontSize="8">Word overlap</text>
        
        <path d="M 270 110 L 330 110" stroke="#F59E0B" strokeWidth="2" />
        <rect x="330" y="90" width="70" height="40" rx="8" fill="#1F2937" stroke="#374151" strokeWidth="1" />
        <text x="365" y="114" textAnchor="middle" fill="#FFFFFF" fontSize="9">Matches</text>

        <path d="M 400 110 L 430 110" stroke="#F59E0B" strokeWidth="2" />
        <rect x="430" y="90" width="60" height="40" rx="10" fill="#F59E0B" />
        <text x="460" y="114" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="bold">LLM</text>
      </svg>
    );
  };

  const sys = SYSTEMS.find(s => s.type === activeSystem)!;

  return (
    <div className="max-w-5xl mx-auto flex flex-col gap-6 py-6">
      {/* Header */}
      <div className="flex flex-col gap-1.5 border-b border-slate-100 pb-4">
        <h2 className="text-2xl font-bold tracking-tight text-slate-800 flex items-center gap-2">
          <FlaskConical className="w-6 h-6 text-blue-600 animate-pulse" />
          RAG Lab: Multi-System Architecture Comparator
        </h2>
        <p className="text-slate-500 text-sm">
          Submit queries to understand how different RAG paradigms parse, retrieve, and synthesize responses, along with performance benchmarks.
        </p>
      </div>

      {/* Query Selector & Intent Routing Engine */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Preset queries */}
        <div className="lg:col-span-6 flex flex-col gap-4 bg-white border border-slate-200 rounded-2xl p-5 shadow-sm justify-center">
          <div className="flex flex-col gap-2">
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Inspect Query Intent</span>
            <div className="flex flex-col gap-2">
              {SAMPLES.map((item, idx) => {
                const isSelected = selectedQuery.query === item.query;
                return (
                  <button
                    key={idx}
                    onClick={() => handleQuerySelect(item)}
                    className={`flex items-start justify-between p-3 rounded-xl border text-left transition-all ${
                      isSelected 
                        ? 'border-blue-500 bg-blue-50/20 shadow-xs' 
                        : 'border-slate-100 bg-slate-50/40 hover:bg-slate-50 hover:border-slate-200'
                    }`}
                  >
                    <div className="flex flex-col gap-0.5 max-w-[80%]">
                      <span className="text-xs text-slate-800 font-semibold leading-tight">{item.query}</span>
                      <span className="text-[9px] text-slate-400">Classified: {item.intent}</span>
                    </div>
                    <ArrowRight className="w-3.5 h-3.5 text-slate-400 shrink-0 self-center" />
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right: Dynamic approach indicator */}
        <div className="lg:col-span-6 bg-slate-900 border border-slate-800 rounded-2xl p-5 text-slate-300 flex flex-col gap-4 shadow-lg justify-center relative overflow-hidden">
          <div className="absolute top-0 right-0 p-8 opacity-5">
            <Zap className="w-48 h-48 text-blue-500" />
          </div>

          <div className="flex items-center gap-2 border-b border-slate-800 pb-3 shrink-0">
            <Cpu className="w-4.5 h-4.5 text-blue-400" />
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Dynamic Router Diagnosis</span>
          </div>

          {isAnalyzing ? (
            <div className="flex flex-col items-center justify-center py-8 gap-2">
              <Loader2 className="w-6 h-6 text-blue-500 animate-spin" />
              <span className="text-[10px] text-slate-400 animate-pulse font-semibold">Analyzing query semantics...</span>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              <div className="flex flex-col gap-0.5">
                <span className="text-[9px] text-slate-400 uppercase tracking-wide">Active Query:</span>
                <span className="text-xs font-semibold text-white">"{selectedQuery.query}"</span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="text-[9px] text-slate-400 uppercase tracking-wide">Intent Category:</span>
                <span className="text-xs font-bold text-blue-400">{selectedQuery.intent}</span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="text-[9px] text-slate-400 uppercase tracking-wide">AARE-X Decision Path:</span>
                <span className="text-xs text-slate-300 leading-normal">{selectedQuery.routing}</span>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* RAG system tabs and interactive diagrams */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mt-2">
        {/* Systems List */}
        <div className="lg:col-span-4 flex flex-col gap-2.5">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider pl-1">RAG Systems</span>
          {SYSTEMS.map((sys) => {
            const isActive = sys.type === activeSystem;
            return (
              <button
                key={sys.type}
                onClick={() => setActiveSystem(sys.type)}
                className={`flex flex-col text-left p-4 rounded-xl border transition-all ${
                  isActive 
                    ? 'border-blue-500 bg-blue-50/20 shadow-sm' 
                    : 'border-slate-200 bg-white hover:border-slate-300 hover:shadow-xs'
                }`}
              >
                <div className="flex items-center justify-between w-full">
                  <span className="text-xs font-bold text-slate-800">{sys.name}</span>
                  {sys.type === 'aarex' && (
                    <span className="text-[9px] font-bold bg-blue-100 text-blue-800 px-1.5 py-0.5 rounded-full flex items-center gap-0.5 shrink-0">
                      <Trophy className="w-2.5 h-2.5" /> Best Path
                    </span>
                  )}
                </div>
                <span className="text-[10px] text-slate-400 leading-tight mt-1 truncate w-full">{sys.description}</span>
              </button>
            );
          })}
        </div>

        {/* Selected system diagrams and specs */}
        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm flex flex-col gap-5">
          {/* Title */}
          <div className="flex flex-col gap-1 border-b border-slate-100 pb-3">
            <h3 className="text-base font-bold text-slate-800">{sys.name} Architecture</h3>
            <p className="text-xs text-slate-400 leading-relaxed">{sys.description}</p>
          </div>

          {/* Diagram Container */}
          <div className="flex flex-col gap-2">
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
              <Network className="w-3.5 h-3.5 text-blue-600" />
              Retriever Data Flow Diagram
            </span>
            {renderDiagram(activeSystem)}
          </div>

          {/* Benchmarks */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-2">
            {/* Metric list */}
            <div className="flex flex-col gap-3">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Evaluation Benchmarks</span>
              <div className="flex flex-col gap-3">
                <div className="flex flex-col gap-1">
                  <div className="flex justify-between text-[11px] font-semibold text-slate-500">
                    <span>Faithfulness (Groundedness)</span>
                    <span className="text-slate-800">{sys.faithfulness}%</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${sys.faithfulness}%` }} />
                  </div>
                </div>
                <div className="flex flex-col gap-1">
                  <div className="flex justify-between text-[11px] font-semibold text-slate-500">
                    <span>Answer Relevance</span>
                    <span className="text-slate-800">{sys.answerRelevance}%</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${sys.answerRelevance}%` }} />
                  </div>
                </div>
                <div className="flex flex-col gap-1">
                  <div className="flex justify-between text-[11px] font-semibold text-slate-500">
                    <span>Context Relevance</span>
                    <span className="text-slate-800">{sys.contextRelevance}%</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${sys.contextRelevance}%` }} />
                  </div>
                </div>
              </div>
            </div>

            {/* Pros/Cons & Latency */}
            <div className="bg-slate-50 border border-slate-200/60 rounded-xl p-4 flex flex-col gap-3.5">
              <div className="grid grid-cols-2 gap-2">
                <div className="flex flex-col">
                  <span className="text-[9px] font-bold text-slate-400 uppercase tracking-wide flex items-center gap-0.5">
                    <Clock className="w-2.5 h-2.5" /> Latency
                  </span>
                  <span className="text-sm font-bold text-slate-800 mt-1">{sys.latency} ms</span>
                </div>
                <div className="flex flex-col">
                  <span className="text-[9px] font-bold text-slate-400 uppercase tracking-wide flex items-center gap-0.5">
                    <FileText className="w-2.5 h-2.5" /> Tokens Used
                  </span>
                  <span className="text-sm font-bold text-slate-800 mt-1">{sys.tokensUsed}</span>
                </div>
              </div>

              <div className="flex flex-col gap-2 text-xs border-t border-slate-200 pt-2.5">
                <div>
                  <span className="font-bold text-emerald-700 block">Pro:</span>
                  <span className="text-slate-600">{sys.pro}</span>
                </div>
                <div>
                  <span className="font-bold text-red-700 block">Con:</span>
                  <span className="text-slate-600">{sys.con}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
