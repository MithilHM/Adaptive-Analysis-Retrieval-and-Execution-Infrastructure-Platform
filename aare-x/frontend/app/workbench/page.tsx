"use client";

import React, { useState } from 'react';
import { useStore } from '@/lib/store';

export default function WorkbenchPage() {
  const { 
    setActiveQueryId, 
    setExecutionState 
  } = useStore();

  const [queryText, setQueryText] = useState('neural network concepts, attention mechanism, embeddings');
  const [isExecuting, setIsExecuting] = useState(false);
  const [activeTab, setActiveTab] = useState<'aare' | 'vector' | 'graph' | 'keyword'>('aare');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Default initial mock state to display exactly the screenshot's values on load
  const [metrics, setMetrics] = useState({
    // Multi-engine scores
    bm25Score: 52,
    vectorScore: 84,
    graphScore: 74,
    // Bar chart comparison
    aarexMatch: 84,
    legacyMatch: 62,
    genericMatch: 71,
    ragMatch: 58,
    // Tokens saved
    tokensSaved: 6560,
    tokensSavedPercent: 82,
    originalTokens: 8000,
    prunedTokens: 6560,
    sentTokens: 1440,
    // Hallucination Risk
    aarexRisk: 21,
    genericRisk: 68,
    // Latency
    pipelineLatency: 140,
    totalLatency: 480,
    legacyLatency: 340,
    stages: ['Fusion Ranking', 'Verification', 'Pruning'],
    // Dynamic search outputs
    aareResponse: `### AARE-X Routed & Fused Answer\n\n1. **Core Concept Overlap**: Neural network attention mechanisms allow models to focus dynamically on key input segments [Citation: Doc-1].\n2. **Vector Embeddings**: High-dimensional dense spaces organize semantic meaning, mapping tokens with high similarity [Citation: Doc-2].\n3. **Graph Relations**: Knowledge graphs link entity nodes to model structured relationships between attention and embeddings [Citation: Doc-3].\n\n**Routing Efficiency**: Bypassed full corpus scan using adaptive graph routing, reducing context window tokens by 82%.`,
    vectorResponse: `### Dense Vector Search Results\n\nNeural network concepts show strong semantic clustering in cosine vector space. Attention mechanisms dynamically weight token representations. Word and sentence embeddings capture topological mapping and similarities but do not store explicit relational nodes or semantic keyword frequencies.`,
    graphResponse: `### Knowledge Graph Traversals\n\nFound entity relationships:\n- [Neural Network] --(utilizes)--> [Attention Mechanism]\n- [Attention Mechanism] --(weights)--> [Embeddings]\n- [Embeddings] --(represents)--> [Semantic Vectors]\n\nTraversed path: 2 hops. Resolved entity relationships match standard transformer architecture models.`,
    keywordResponse: `### BM25 Sparse Search Matches\n\nFound matching keywords:\n- "neural network": 14 occurrences\n- "attention mechanism": 8 occurrences\n- "embeddings": 22 occurrences\n\nFallback text indexes return raw document blocks matching exact query strings.`
  });

  // Handle preset query click or execution
  const executeQuery = async (inputStr: string) => {
    if (!inputStr.trim() || isExecuting) return;

    setIsExecuting(true);
    setErrorMessage(null);
    setActiveQueryId(null);
    setExecutionState(null);

    try {
      // 1. Try to fetch from Next.js API route
      const response = await fetch('/api/search', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ query: inputStr }),
      });

      if (response.ok) {
        const data = await response.json();
        setMetrics(data);
      } else {
        // Fallback to local pseudo-random simulation if API key is missing
        const errorData = await response.json();
        setErrorMessage(errorData.error || 'API call failed');
        runSimulatedMetrics(inputStr);
      }
    } catch (err) {
      setErrorMessage('Could not connect to search API. Showing simulated values.');
      runSimulatedMetrics(inputStr);
    } finally {
      setIsExecuting(false);
    }
  };

  // Local deterministic simulator fallback
  const runSimulatedMetrics = (inputStr: string) => {
    const normInput = inputStr.toLowerCase().trim().replace(/[\s,]+/g, '');
    const isDefault = normInput === 'neuralnetworkconceptsattentionmechanismembeddings';
    
    if (isDefault) {
      setMetrics({
        bm25Score: 52,
        vectorScore: 84,
        graphScore: 74,
        aarexMatch: 84,
        legacyMatch: 62,
        genericMatch: 71,
        ragMatch: 58,
        tokensSaved: 6560,
        tokensSavedPercent: 82,
        originalTokens: 8000,
        prunedTokens: 6560,
        sentTokens: 1440,
        aarexRisk: 21,
        genericRisk: 68,
        pipelineLatency: 140,
        totalLatency: 480,
        legacyLatency: 340,
        stages: ['Fusion Ranking', 'Verification', 'Pruning'],
        aareResponse: `### AARE-X Routed & Fused Answer\n\n1. **Core Concept Overlap**: Neural network attention mechanisms allow models to focus dynamically on key input segments [Citation: Doc-1].\n2. **Vector Embeddings**: High-dimensional dense spaces organize semantic meaning, mapping tokens with high similarity [Citation: Doc-2].\n3. **Graph Relations**: Knowledge graphs link entity nodes to model structured relationships between attention and embeddings [Citation: Doc-3].\n\n**Routing Efficiency**: Bypassed full corpus scan using adaptive graph routing, reducing context window tokens by 82%.`,
        vectorResponse: `### Dense Vector Search Results\n\nNeural network concepts show strong semantic clustering in cosine vector space. Attention mechanisms dynamically weight token representations. Word and sentence embeddings capture topological mapping and similarities but do not store explicit relational nodes or semantic keyword frequencies.`,
        graphResponse: `### Knowledge Graph Traversals\n\nFound entity relationships:\n- [Neural Network] --(utilizes)--> [Attention Mechanism]\n- [Attention Mechanism] --(weights)--> [Embeddings]\n- [Embeddings] --(represents)--> [Semantic Vectors]\n\nTraversed path: 2 hops. Resolved entity relationships match standard transformer architecture models.`,
        keywordResponse: `### BM25 Sparse Search Matches\n\nFound matching keywords:\n- "neural network": 14 occurrences\n- "attention mechanism": 8 occurrences\n- "embeddings": 22 occurrences\n\nFallback text indexes return raw document blocks matching exact query strings.`
      });
    } else {
      const seed = inputStr.split('').reduce((acc, char) => acc + char.charCodeAt(0), 0);
      const rand = (min: number, max: number, offset: number) => {
        const val = Math.sin(seed + offset) * 10000;
        return Math.floor(min + (val - Math.floor(val)) * (max - min));
      };

      const bm25 = rand(30, 90, 1);
      const vector = rand(40, 95, 2);
      const graph = rand(20, 95, 3);
      const aarex = Math.max(bm25, vector, graph, rand(70, 98, 4));
      const legacy = rand(30, 70, 5);
      const generic = rand(40, 80, 6);
      const rag = rand(30, 65, 7);

      const original = rand(4000, 16000, 8);
      const percent = rand(50, 96, 9);
      const pruned = Math.round(original * (percent / 100));
      const sent = original - pruned;

      const aarexR = rand(5, 35, 10);
      const genericR = rand(45, 85, 11);

      const pipeline = rand(50, 220, 12);
      const legacyL = rand(150, 400, 13);
      const total = legacyL + pipeline;

      setMetrics({
        bm25Score: bm25,
        vectorScore: vector,
        graphScore: graph,
        aarexMatch: aarex,
        legacyMatch: legacy,
        genericMatch: generic,
        ragMatch: rag,
        tokensSaved: pruned,
        tokensSavedPercent: percent,
        originalTokens: original,
        prunedTokens: pruned,
        sentTokens: sent,
        aarexRisk: aarexR,
        genericRisk: genericR,
        pipelineLatency: pipeline,
        totalLatency: total,
        legacyLatency: legacyL,
        stages: rand(0, 10, 14) > 5 ? ['Fusion Ranking', 'Verification', 'Pruning'] : ['Vector Search', 'Rerank', 'Verification'],
        aareResponse: `### AARE-X Routed Synthesis\n\nOptimized answer generated by adaptive planner routing. Analyzed semantics and fused BM25 and vector sources. Grounded search response resolved for "${inputStr}".`,
        vectorResponse: `### Vector Search Answer\n\nStandard semantic matching retrieved high-dimensional context blocks matching key topics in "${inputStr}". Captures context similarity but lacks structured knowledge connections.`,
        graphResponse: `### Knowledge Graph Answer\n\nEntity relationship mappings traversed for "${inputStr}". Isolated entity nodes and verified relational hierarchies.`,
        keywordResponse: `### BM25 Keyword Matches\n\nLexical matches returned matching documents for terms in "${inputStr}". High frequency token matches returned.`
      });
    }
  };

  // Helper to render rating block sequences (10 blocks total)
  const renderRatingBlocks = (percentage: number, colorClass: string) => {
    const activeBlocks = Math.round(percentage / 10);
    return (
      <div className="flex gap-1 items-center">
        {Array.from({ length: 10 }).map((_, idx) => {
          const isActive = idx < activeBlocks;
          return (
            <div
              key={idx}
              className={`w-3.5 h-3.5 rounded-[2px] transition-all duration-300 ${
                isActive ? colorClass : 'bg-slate-200'
              }`}
            />
          );
        })}
      </div>
    );
  };

  return (
    <div className="flex-grow flex items-center justify-center p-4">
      {/* Main dashboard glass container */}
      <div className="backdrop-blur-md bg-white/40 border border-white/70 rounded-3xl p-8 shadow-[0_8px_32px_rgba(15,23,42,0.04)] w-full max-w-4xl flex flex-col gap-6">
        
        {/* SECTION 1: INPUT QUERY ANALYSIS */}
        <div className="flex flex-col gap-2">
          <div className="text-sm font-bold text-slate-700 uppercase tracking-wide">
            INPUT QUERY Analysis (vs Alternatives)
          </div>
          <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-[inset_0_2px_4px_rgba(0,0,0,0.02)] flex items-center gap-3">
            <input
              type="text"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && executeQuery(queryText)}
              placeholder="Enter search query..."
              disabled={isExecuting}
              className="flex-1 bg-transparent border-none focus:outline-none text-slate-800 text-base font-medium"
            />
            <button
              onClick={() => executeQuery(queryText)}
              disabled={isExecuting}
              className="px-4 py-2 rounded-xl bg-gradient-to-r from-blue-500 to-teal-500 text-white font-semibold text-sm hover:opacity-90 shadow-sm transition-all"
            >
              {isExecuting ? 'Running...' : 'Analyze'}
            </button>
          </div>
          {errorMessage && (
            <div className="text-[10px] font-bold text-rose-500 mt-1 uppercase tracking-wider">
              {errorMessage}
            </div>
          )}
        </div>

        {/* FLOW CONNECTIONS WRAPPER */}
        <div className="flex gap-6 relative">
          
          {/* Vertical flow connector line with down arrows */}
          <div className="flex flex-col items-center shrink-0 w-8 select-none">
            {/* Top arrow below input card */}
            <div className="h-6 flex flex-col items-center justify-start">
              <svg className="w-4 h-4 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
              </svg>
            </div>
            
            {/* Connector line to results matching */}
            <div className="w-0.5 flex-1 bg-slate-300 relative min-h-[400px]">
              {/* Mid-point arrow */}
              <div className="absolute top-[40%] left-1/2 -translate-x-1/2 -translate-y-1/2 bg-transparent">
                <svg className="w-4 h-4 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
                </svg>
              </div>

              {/* Lower-point arrow */}
              <div className="absolute top-[85%] left-1/2 -translate-x-1/2 -translate-y-1/2 bg-transparent">
                <svg className="w-4 h-4 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
                </svg>
              </div>
            </div>
          </div>

          {/* MAIN CONTENT PANELS CONTAINER */}
          <div className="flex-grow flex flex-col gap-6">
            
            {/* SECTION 2: SEARCH RESULTS MATCHING */}
            <div className="bg-slate-50/70 border border-slate-100 rounded-2xl p-5 shadow-sm flex flex-col gap-4">
              <h2 className="text-sm font-bold text-slate-700 uppercase tracking-wide">
                Search Results Matching (AARE-X v2)
              </h2>

              {/* SELECTED SEARCH ENGINE INFO */}
              <div className="bg-white border border-slate-200/50 rounded-xl p-4 shadow-sm flex flex-col gap-3">
                <div className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
                  SELECTED SEARCH ENGINE (AARE-X)
                </div>
                <div className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                  MULTI-ENGINE (Keyword, Vector, Graph)
                </div>

                <div className="flex flex-col gap-2.5 mt-1">
                  {/* BM25 rating row */}
                  <div className="flex items-center justify-between text-xs font-medium text-slate-600">
                    <span className="w-44 truncate">Keyword Search (BM25)</span>
                    <div className="flex items-center gap-4 flex-1 justify-end">
                      {renderRatingBlocks(metrics.bm25Score, 'bg-gradient-to-b from-blue-400 to-blue-500')}
                      <span className="w-10 font-bold text-slate-800 text-right">{metrics.bm25Score}%</span>
                      <span className="text-[10px] text-slate-400 font-semibold font-mono w-64 truncate">
                        [Inverted Index Tree, BM25 Formula]
                      </span>
                    </div>
                  </div>

                  {/* Dense vector rating row */}
                  <div className="flex items-center justify-between text-xs font-medium text-slate-600">
                    <span className="w-44 truncate">Vector Search (Dense)</span>
                    <div className="flex items-center gap-4 flex-1 justify-end">
                      {renderRatingBlocks(metrics.vectorScore, 'bg-gradient-to-b from-teal-400 to-teal-500')}
                      <span className="w-10 font-bold text-slate-800 text-right">{metrics.vectorScore}%</span>
                      <span className="text-[10px] text-slate-400 font-semibold font-mono w-64 truncate">
                        [Vector Space Visualization, Cosine Sim]
                      </span>
                    </div>
                  </div>

                  {/* Knowledge graph rating row */}
                  <div className="flex items-center justify-between text-xs font-medium text-slate-600">
                    <span className="w-44 truncate">Graph Search (Knowledge)</span>
                    <div className="flex items-center gap-4 flex-1 justify-end">
                      {renderRatingBlocks(metrics.graphScore, 'bg-gradient-to-b from-teal-400 to-cyan-500')}
                      <span className="w-10 font-bold text-slate-800 text-right">{metrics.graphScore}%</span>
                      <span className="text-[10px] text-slate-400 font-semibold font-mono w-64 truncate">
                        [Entity Relationship Graph, Entity nodes]
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* VERTICAL COMPARISON BAR CHART */}
              <div className="bg-white border border-slate-200/50 rounded-xl p-4 shadow-sm flex flex-col items-center">
                <div className="w-full flex justify-around items-end h-32 pt-4 px-8 border-b border-slate-100">
                  {/* AARE-X Bar */}
                  <div className="flex flex-col items-center justify-end h-full w-20">
                    <span className="text-xs font-bold text-slate-700 mb-2">{metrics.aarexMatch}%</span>
                    <div 
                      style={{ height: `${metrics.aarexMatch}%` }} 
                      className="w-16 bg-gradient-to-t from-blue-500 to-blue-400 rounded-t-md shadow-sm transition-all duration-500"
                    />
                  </div>

                  {/* Legacy Keyword Bar */}
                  <div className="flex flex-col items-center justify-end h-full w-20">
                    <span className="text-xs font-bold text-slate-500 mb-2">{metrics.legacyMatch}%</span>
                    <div 
                      style={{ height: `${metrics.legacyMatch}%` }} 
                      className="w-16 bg-slate-300 rounded-t-md shadow-sm transition-all duration-500"
                    />
                  </div>

                  {/* Generic Vector Bar */}
                  <div className="flex flex-col items-center justify-end h-full w-20">
                    <span className="text-xs font-bold text-teal-600 mb-2">{metrics.genericMatch}%</span>
                    <div 
                      style={{ height: `${metrics.genericMatch}%` }} 
                      className="w-16 bg-gradient-to-t from-teal-400 to-teal-300 rounded-t-md shadow-sm transition-all duration-500"
                    />
                  </div>

                  {/* Standard RAG LLM Bar */}
                  <div className="flex flex-col items-center justify-end h-full w-20">
                    <span className="text-xs font-bold text-slate-500 mb-2">{metrics.ragMatch}%</span>
                    <div 
                      style={{ height: `${metrics.ragMatch}%` }} 
                      className="w-16 bg-slate-300 rounded-t-md shadow-sm transition-all duration-500"
                    />
                  </div>
                </div>

                {/* X Axis labels */}
                <div className="w-full flex justify-around text-[10px] font-bold text-slate-600 pt-2 px-8">
                  <span className="w-20 text-center uppercase tracking-wide">AARE-X</span>
                  <span className="w-20 text-center uppercase tracking-wide">Legacy Keyword</span>
                  <span className="w-20 text-center uppercase tracking-wide">Generic Vector</span>
                  <span className="w-20 text-center uppercase tracking-wide">Standard RAG LLM</span>
                </div>
              </div>
            </div>

            {/* NEW SECTION: COMPARATIVE RETRIEVAL OUTPUTS */}
            <div className="bg-slate-50/70 border border-slate-100 rounded-2xl p-5 shadow-sm flex flex-col gap-4">
              <h2 className="text-sm font-bold text-slate-700 uppercase tracking-wide">
                Comparative Retrieval Output Inspector
              </h2>

              <div className="bg-white border border-slate-200/50 rounded-xl overflow-hidden shadow-sm flex flex-col">
                {/* Tabs */}
                <div className="flex border-b border-slate-100 bg-slate-50 text-[10px] font-bold">
                  <button
                    onClick={() => setActiveTab('aare')}
                    className={`flex-1 py-3 px-2 border-r border-slate-100 uppercase tracking-wider transition-all ${
                      activeTab === 'aare' ? 'bg-white text-blue-600 border-b-2 border-b-blue-500' : 'text-slate-500 hover:bg-slate-100/50'
                    }`}
                  >
                    AARE-X Routed (Fused)
                  </button>
                  <button
                    onClick={() => setActiveTab('vector')}
                    className={`flex-1 py-3 px-2 border-r border-slate-100 uppercase tracking-wider transition-all ${
                      activeTab === 'vector' ? 'bg-white text-teal-600 border-b-2 border-b-teal-500' : 'text-slate-500 hover:bg-slate-100/50'
                    }`}
                  >
                    Vector Only
                  </button>
                  <button
                    onClick={() => setActiveTab('graph')}
                    className={`flex-1 py-3 px-2 border-r border-slate-100 uppercase tracking-wider transition-all ${
                      activeTab === 'graph' ? 'bg-white text-cyan-600 border-b-2 border-b-cyan-500' : 'text-slate-500 hover:bg-slate-100/50'
                    }`}
                  >
                    Graph Only
                  </button>
                  <button
                    onClick={() => setActiveTab('keyword')}
                    className={`flex-1 py-3 px-2 uppercase tracking-wider transition-all ${
                      activeTab === 'keyword' ? 'bg-white text-slate-700 border-b-2 border-b-slate-600' : 'text-slate-500 hover:bg-slate-100/50'
                    }`}
                  >
                    Keyword Only
                  </button>
                </div>

                {/* Tab content area */}
                <div className="p-5 min-h-[160px] text-xs leading-relaxed text-slate-700 font-sans whitespace-pre-wrap">
                  {activeTab === 'aare' && metrics.aareResponse}
                  {activeTab === 'vector' && metrics.vectorResponse}
                  {activeTab === 'graph' && metrics.graphResponse}
                  {activeTab === 'keyword' && metrics.keywordResponse}
                </div>
              </div>
            </div>

            {/* SECTION 3: PERFORMANCE COMPARISON */}
            <div className="bg-slate-50/70 border border-slate-100 rounded-2xl p-5 shadow-sm flex flex-col gap-4">
              <h2 className="text-sm font-bold text-slate-700 uppercase tracking-wide">
                PERFORMANCE COMPARISON (For This Specific Query)
              </h2>

              {/* TOKENS SAVED */}
              <div className="bg-white border border-slate-200/50 rounded-xl p-4 shadow-sm flex flex-col gap-2">
                <div className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
                  <span>⚡</span> TOKENS SAVED (vs Raw LLM Generation)
                </div>

                <div className="grid grid-cols-2 gap-4 items-center">
                  {/* Semi circle gauge */}
                  <div className="flex items-center gap-4">
                    <div className="relative w-28 h-16 flex items-end justify-center overflow-hidden">
                      {/* Arc Track */}
                      <svg className="w-28 h-28 absolute top-0" viewBox="0 0 100 100">
                        <circle
                          cx="50"
                          cy="50"
                          r="40"
                          stroke="#E2E8F0"
                          strokeWidth="8"
                          fill="transparent"
                          strokeDasharray="125.6 251.2"
                          strokeLinecap="round"
                          transform="rotate(-180 50 50)"
                        />
                        {/* Shaded gauge progress */}
                        <circle
                          cx="50"
                          cy="50"
                          r="40"
                          stroke="url(#gaugeGrad)"
                          strokeWidth="8"
                          fill="transparent"
                          strokeDasharray={`${(metrics.tokensSavedPercent / 100) * 125.6} 251.2`}
                          strokeLinecap="round"
                          transform="rotate(-180 50 50)"
                        />
                        <defs>
                          <linearGradient id="gaugeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                            <stop offset="0%" stopColor="#3B82F6" />
                            <stop offset="100%" stopColor="#10B981" />
                          </linearGradient>
                        </defs>
                      </svg>
                      {/* Needle */}
                      <div 
                        style={{ transform: `rotate(${(metrics.tokensSavedPercent / 100) * 180 - 90}deg)` }} 
                        className="w-1 h-12 bg-slate-700 origin-bottom rounded-full transition-transform duration-700 ease-out z-10"
                      />
                      <div className="absolute w-3 h-3 rounded-full bg-slate-800 bottom-0" />
                    </div>

                    <div className="flex flex-col">
                      <span className="text-sm font-extrabold text-slate-800">
                        {metrics.tokensSaved.toLocaleString()} Tokens Saved ({metrics.tokensSavedPercent}%)
                      </span>
                      <span className="text-[10px] text-slate-400 font-bold font-mono tracking-tight mt-1">
                        [Original: {metrics.originalTokens.toLocaleString()} | Pruned: {metrics.prunedTokens.toLocaleString()} | Sent: {metrics.sentTokens.toLocaleString()}]
                      </span>
                    </div>
                  </div>

                  {/* Sparkline wave */}
                  <div className="w-full h-14 flex items-center justify-end pr-2 select-none">
                    <svg viewBox="0 0 160 50" className="w-full max-w-[200px] h-12">
                      <defs>
                        <linearGradient id="sparkGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#3B82F6" stopOpacity="0.25" />
                          <stop offset="100%" stopColor="#3B82F6" stopOpacity="0.0" />
                        </linearGradient>
                      </defs>
                      <path
                        d="M0 40 Q20 10 40 35 T80 15 T120 42 T160 10"
                        fill="none"
                        stroke="#3B82F6"
                        strokeWidth="2"
                      />
                      <path
                        d="M0 40 Q20 10 40 35 T80 15 T120 42 T160 10 L160 50 L0 50 Z"
                        fill="url(#sparkGrad)"
                      />
                    </svg>
                  </div>
                </div>
              </div>

              {/* HALLUCINATION RISK */}
              <div className="bg-white border border-slate-200/50 rounded-xl p-4 shadow-sm flex flex-col gap-2">
                <div className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
                  <span>🛡️</span> HALLUCINATION RISK (vs Standard Vector RAG)
                </div>

                <div className="grid grid-cols-2 gap-4 items-center">
                  {/* Left: progress comparison */}
                  <div className="flex flex-col gap-3">
                    {/* Comparative Progress Bar */}
                    <div className="h-6 w-full bg-slate-100 rounded-lg overflow-hidden flex border border-slate-200/50">
                      {/* AARE-X */}
                      <div 
                        style={{ width: `${metrics.aarexRisk}%` }} 
                        className="bg-blue-500/80 h-full transition-all duration-500"
                      />
                      {/* Generic Vector */}
                      <div 
                        style={{ width: `${metrics.genericRisk - metrics.aarexRisk}%` }} 
                        className="bg-teal-400/80 h-full transition-all duration-500"
                      />
                      {/* Remainder */}
                      <div 
                        style={{ width: `${100 - metrics.genericRisk}%` }} 
                        className="bg-slate-100 h-full"
                      />
                    </div>

                    {/* Legend */}
                    <div className="flex gap-4 text-[10px] font-bold text-slate-600">
                      <div className="flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-full bg-blue-500/80" />
                        <span>AARE-X ({metrics.aarexRisk}%)</span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-full bg-teal-400/80" />
                        <span>Generic Vector ({metrics.genericRisk}%)</span>
                      </div>
                    </div>
                  </div>

                  {/* Right: Gaussian normal curve curve */}
                  <div className="flex flex-col items-center">
                    <svg viewBox="0 0 100 40" className="w-full max-w-[150px] h-10 select-none">
                      <defs>
                        <linearGradient id="bellGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                          <stop offset="0%" stopColor="#14B8A6" stopOpacity="0.4" />
                          <stop offset="100%" stopColor="#14B8A6" stopOpacity="0.0" />
                        </linearGradient>
                      </defs>
                      {/* Bell curve shading */}
                      <path
                        d="M 5 38 Q 25 38 35 25 T 50 5 T 65 25 T 95 38 Z"
                        fill="url(#bellGrad)"
                      />
                      {/* Outline path */}
                      <path
                        d="M 5 38 Q 25 38 35 25 T 50 5 T 65 25 T 95 38"
                        fill="none"
                        stroke="#14B8A6"
                        strokeWidth="1.5"
                      />
                      {/* Marker vertical line */}
                      <line x1="42" y1="5" x2="42" y2="38" stroke="#3B82F6" strokeWidth="1" strokeDasharray="2 2" />
                    </svg>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-widest mt-1">
                      Risk Probability
                    </span>
                  </div>
                </div>
              </div>

              {/* LATENCY PENALTY */}
              <div className="bg-white border border-slate-200/50 rounded-xl p-4 shadow-sm flex flex-col gap-2">
                <div className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
                  <span>⏳</span> LATENCY PENALTY (vs Minimal Legacy Keyword)
                </div>

                <div className="flex flex-col gap-1.5">
                  <div className="text-sm font-bold text-rose-500 flex items-center gap-1">
                    <span>Pipeline:</span>
                    <span>+{metrics.pipelineLatency}ms</span>
                  </div>
                  <div className="text-[10px] text-slate-500 font-bold font-mono tracking-tight">
                    [Total: {metrics.totalLatency}ms vs {metrics.legacyLatency}ms]
                  </div>
                  {/* Tags capsule */}
                  <div className="text-[10px] text-slate-500 font-bold bg-slate-100 border border-slate-200/50 rounded-full px-3 py-1 mt-1 w-fit">
                    {metrics.stages.join(', ')}
                  </div>
                </div>
              </div>

            </div>

          </div>
        </div>

      </div>
    </div>
  );
}
