"use client";

import React, { useState } from 'react';
import ReactFlow, { 
  Node, 
  Edge, 
  Controls, 
  Background, 
  Handle, 
  Position, 
  NodeProps 
} from 'reactflow';
import 'reactflow/dist/style.css';
import { motion, AnimatePresence } from 'framer-motion';
import { useStore, DAGNodeStatus } from '@/lib/store';
import { RetrievalSourceTag } from '@/components/ui/RetrievalSourceTag';
import { ConfidenceBar } from '@/components/ui/ConfidenceBar';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { 
  Activity, 
  Server, 
  ShieldCheck, 
  ArrowUpRight, 
  ArrowDownRight, 
  X, 
  Database,
  Search,
  Sparkles,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  RotateCw,
  GitMerge,
  ArrowDownUp,
  Minimize2,
  FileText,
  Clock,
  Hash,
  Network
} from 'lucide-react';

// --- CUSTOM REACTFLOW NODE TEMPLATES ---
const CacheCheckNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-emerald-500 bg-emerald-50 text-emerald-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700 bg-rose-50';

  return (
    <div className={`px-4 py-2 border rounded-lg bg-white font-mono text-[10px] w-28 text-center transition-all ${borderStyle}`}>
      <div className="flex items-center justify-center gap-1.5 font-bold mb-0.5">
        <Database className="w-3.5 h-3.5" />
        <span>CACHE_CHECK</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-300" />
    </div>
  );
};

const RetrievalNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  const type = data.label || 'BM25';
  
  let Icon = FileText;
  if (type === 'Vector') Icon = Hash;
  if (type === 'Graph') Icon = Network;
  if (type === 'Temporal') Icon = Clock;

  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-purple-500 bg-purple-50 text-purple-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700';

  return (
    <div className={`w-14 h-14 rounded-full border flex flex-col items-center justify-center bg-white font-mono text-[8px] transition-all relative ${borderStyle}`}>
      <Handle type="target" position={Position.Top} className="!bg-slate-300" />
      <Icon className="w-4 h-4 mb-0.5" />
      <span className="font-bold">{type}</span>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-300" />
    </div>
  );
};

const FusionNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-orange-500 bg-orange-50 text-orange-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700';

  return (
    <div className="relative w-16 h-16 flex items-center justify-center">
      <Handle type="target" position={Position.Top} className="!bg-slate-300" />
      <div className={`absolute inset-0 rotate-45 border bg-white rounded-sm transition-all ${borderStyle}`} />
      <div className="relative flex flex-col items-center font-mono text-[8px] text-center z-10 text-current">
        <GitMerge className="w-4.5 h-4.5 mb-0.5" />
        <span className="font-bold">FUSION</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-300" />
    </div>
  );
};

const RerankingNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-teal-500 bg-teal-50 text-teal-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700';

  return (
    <div className="relative w-16 h-14 flex items-center justify-center">
      <Handle type="target" position={Position.Top} className="!bg-slate-300" />
      <div 
        className={`absolute inset-0 bg-white transition-all border ${borderStyle}`}
        style={{
          clipPath: 'polygon(25% 0%, 75% 0%, 100% 50%, 75% 100%, 25% 100%, 0% 50%)'
        }}
      />
      <div className="relative flex flex-col items-center font-mono text-[8px] text-center z-10 text-current">
        <ArrowDownUp className="w-4 h-4 mb-0.5" />
        <span className="font-bold">RERANK</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-300" />
    </div>
  );
};

const VerificationNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-amber-500 bg-amber-50 text-amber-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700';

  return (
    <div className={`px-3 py-2 border rounded-t rounded-b-[40%] bg-white font-mono text-[9px] w-24 text-center transition-all ${borderStyle}`}>
      <Handle type="target" position={Position.Top} className="!bg-slate-300" />
      <div className="flex items-center justify-center gap-1 font-bold">
        <ShieldCheck className="w-3.5 h-3.5" />
        <span>VERIFY</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-300" />
    </div>
  );
};

const CompressNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-emerald-500 bg-emerald-50 text-emerald-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700';

  return (
    <div className="relative w-16 h-14 flex items-center justify-center">
      <Handle type="target" position={Position.Top} className="!bg-slate-300" />
      <div 
        className={`absolute inset-0 bg-white transition-all border ${borderStyle}`}
        style={{
          clipPath: 'polygon(50% 0%, 0% 100%, 100% 100%)'
        }}
      />
      <div className="relative flex flex-col items-center font-mono text-[8px] text-center z-10 text-current pt-4">
        <Minimize2 className="w-3.5 h-3.5 mb-0.5" />
        <span className="font-bold">COMPRESS</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-300" />
    </div>
  );
};

const GenerateNode = ({ data }: NodeProps) => {
  const status = data.status || 'pending';
  let borderStyle = 'border-slate-200 text-slate-400';
  if (status === 'running') borderStyle = 'border-accent glow-indigo-pulse text-accent';
  if (status === 'success') borderStyle = 'border-indigo-500 bg-indigo-50 text-indigo-700 shadow-sm';
  if (status === 'failed') borderStyle = 'border-rose-500 text-rose-700';

  return (
    <div className={`px-4 py-2 border border-dashed rounded-lg bg-white font-mono text-[10px] w-28 text-center transition-all ${borderStyle}`}>
      <Handle type="target" position={Position.Top} className="!bg-slate-300" />
      <div className="flex items-center justify-center gap-1.5 font-bold mb-0.5">
        <Sparkles className="w-3.5 h-3.5 text-indigo-600 animate-pulse" />
        <span>GENERATOR</span>
      </div>
    </div>
  );
};

const nodeTypes = {
  cache_check: CacheCheckNode,
  retrieval: RetrievalNode,
  fusion: FusionNode,
  reranking: RerankingNode,
  verification: VerificationNode,
  compress: CompressNode,
  generate: GenerateNode,
};

// --- MOCK INSPECTOR DOCUMENTS DATA ---
const mockBM25Docs = [
  { id: 'bm25-1', title: 'user_activities Table Schema', score: 0.95, source: 'BM25', content: 'Table details columns: id (UUID), user_id (VARCHAR), region (VARCHAR), duration (INT), timestamp (TIMESTAMPTZ). Index on region, index on duration. Primary logs for user engagement data.' },
  { id: 'bm25-2', title: 'Session Duration Logs v2', score: 0.88, source: 'BM25', content: 'Session logs tracking duration intervals. If duration exceeds 300, system flags region for engagement thresholds. Region-wise aggregation is done nightly using celery task metrics.' },
  { id: 'bm25-3', title: 'Cognito Security Guidelines', score: 0.82, source: 'BM25', content: 'Cognito claims verify signature mapping. Check jwks endpoint key rotations. Clients must fetch token with scopes matching the resource servers.' }
];

const mockVectorDocs = [
  { id: 'vec-1', title: 'JWT Verification Middleware', score: 0.98, source: 'Vector', content: 'Middleware verify function decrypts Cognito JWTs. Decryption checks algorithm, signature, key expiration, and claims maps. If keys are missing, queries well-known endpoints.' },
  { id: 'vec-2', title: 'Relational Integrity Check Rules', score: 0.91, source: 'Vector', content: 'Verification rules assert claims against target resource server schemas. Relational graph maps Cognito client configurations to the user_activities database scopes.' },
  { id: 'vec-3', title: 'OOM Anomaly Metrics Node-A', score: 0.86, source: 'Vector', content: 'Vector embeddings representing memory anomalies in node-a. Anomalies grouped by spike characteristics: steep climb, long tail, short release. Container-4903 exhibits 92% anomaly similarity.' }
];

const mockGraphDocs = [
  { id: 'grp-1', title: 'AWS Cognito Relation Graph', score: 0.99, source: 'Graph', content: 'Graph mapping relations: (CognitoClient)-[HAS_SCOPE]->(Scope:duration_metrics)-[REQUIRES_PERMISSION]->(DatabaseTable:user_activities). Shows authorization dependencies.' },
  { id: 'grp-2', title: 'Auth Token Relational Paths', score: 0.93, source: 'Graph', content: 'Token path traces: User -> OAuth2Client -> AWS Cognito -> JWKS Public Keys -> Token Valid. System detects relational breaks if token public key changes.' }
];

const mockTemporalDocs = [
  { id: 'tmp-1', title: 'Memory spikes temporal sequence', score: 0.97, source: 'Temporal', content: 'Spike sequence captured at 2026-06-15T10:00:00Z. Mem usage rose from 200MB to 500MB within 10 seconds. Correlates with container-4903 batch job execution.' },
  { id: 'tmp-2', title: 'Key Rotation Timestamp log', score: 0.92, source: 'Temporal', content: 'Last JWKS rotation timestamp: 2026-06-15T12:30:00Z. Next rotation scheduled in 24 hours. Cognito client signature verification failures peaked at 12:31:00Z.' }
];

const mockFusedDocs = [
  {
    id: 'fused-1',
    title: 'JWT Verification Middleware',
    rrfScore: 0.033,
    sources: [
      { source: 'Vector', rank: 1, score: 0.98 },
      { source: 'BM25', rank: 8, score: 0.58 }
    ],
    content: 'Middleware verify function decrypts Cognito JWTs. Decryption checks algorithm, signature, key expiration, and claims maps. If keys are missing, queries well-known endpoints.'
  },
  {
    id: 'fused-2',
    title: 'user_activities Table Schema',
    rrfScore: 0.029,
    sources: [
      { source: 'BM25', rank: 1, score: 0.95 },
      { source: 'Graph', rank: 4, score: 0.78 }
    ],
    content: 'Table details columns: id (UUID), user_id (VARCHAR), region (VARCHAR), duration (INT), timestamp (TIMESTAMPTZ).'
  }
];

const mockRerankedDocs = [
  { id: 'fused-4', title: 'Memory spikes temporal sequence', source: 'Temporal + Vector', beforeIndex: 4, afterIndex: 1, content: 'Spike sequence captured at 2026-06-15T10:00:00Z. Mem usage rose from 200MB to 500MB within 10 seconds. Correlates with container-4903 batch job execution.' },
  { id: 'fused-1', title: 'JWT Verification Middleware', source: 'Vector + BM25', beforeIndex: 1, afterIndex: 2, content: 'Middleware verify function decrypts Cognito JWTs. Decryption checks algorithm, signature, key expiration, and claims maps.' }
];

const mockEntities = [
  { name: 'user_activities', present: true },
  { name: 'region', present: true },
  { name: 'OOM anomalies', present: true },
  { name: 'Verification keys', present: false }
];

export default function InspectorPage() {
  const { currentExecution } = useStore();
  const [hoveredDoc, setHoveredDoc] = useState<{ title: string; content: string; source: string; score: number } | null>(null);

  // --- BUILD REACTFLOW GRAPH LAYOUT ---
  const flowNodes: Node[] = [];
  const flowEdges: Edge[] = [];

  // Provide a default execution graph if none is active
  const activeNodes = currentExecution?.nodes || {
    n_cache_check: { node_id: 'n_cache_check', node_type: 'cache_check', status: 'success' },
    n_retrieve_vector: { node_id: 'n_retrieve_vector', node_type: 'Vector', status: 'success' },
    n_retrieve_graph: { node_id: 'n_retrieve_graph', node_type: 'Graph', status: 'success' },
    n_fusion: { node_id: 'n_fusion', node_type: 'fusion', status: 'success' },
    n_reranking: { node_id: 'n_reranking', node_type: 'reranking', status: 'success' },
    n_verification: { node_id: 'n_verification', node_type: 'verification', status: 'success' },
    n_compress: { node_id: 'n_compress', node_type: 'compress', status: 'success' },
    n_generate: { node_id: 'n_generate', node_type: 'generate', status: 'success' }
  };

  // 1. Root Cache Check node
  flowNodes.push({
    id: 'n_cache_check',
    type: 'cache_check',
    position: { x: 140, y: 15 },
    data: { status: activeNodes['n_cache_check']?.status || 'success' }
  });

  // 2. Retrieval Level
  const retrievers = [
    { id: 'n_retrieve_bm25', type: 'BM25', x: 20 },
    { id: 'n_retrieve_vector', type: 'Vector', x: 100 },
    { id: 'n_retrieve_graph', type: 'Graph', x: 180 },
    { id: 'n_retrieve_temporal', type: 'Temporal', x: 260 }
  ];

  retrievers.forEach(ret => {
    const activeNode = activeNodes[ret.id];
    // If running, or if it is part of default node set
    if (activeNode || (!currentExecution && (ret.id === 'n_retrieve_vector' || ret.id === 'n_retrieve_graph'))) {
      flowNodes.push({
        id: ret.id,
        type: 'retrieval',
        position: { x: ret.x, y: 95 },
        data: { status: activeNode?.status || 'success', label: ret.type }
      });

      flowEdges.push({
        id: `edge-cache-${ret.id}`,
        source: 'n_cache_check',
        target: ret.id,
        className: (activeNodes['n_cache_check']?.status === 'running') ? 'running' : '',
        style: { 
          stroke: (activeNodes['n_cache_check']?.status === 'success') ? '#10B981' : '#E5E7EB',
          strokeWidth: 1.5
        }
      });
    }
  });

  // 3. Fusion level
  if (activeNodes['n_fusion'] || !currentExecution) {
    flowNodes.push({
      id: 'n_fusion',
      type: 'fusion',
      position: { x: 140, y: 175 },
      data: { status: activeNodes['n_fusion']?.status || 'success' }
    });

    retrievers.forEach(ret => {
      const activeNode = activeNodes[ret.id];
      if (activeNode || (!currentExecution && (ret.id === 'n_retrieve_vector' || ret.id === 'n_retrieve_graph'))) {
        flowEdges.push({
          id: `edge-${ret.id}-fusion`,
          source: ret.id,
          target: 'n_fusion',
          style: { 
            stroke: (activeNode?.status === 'success' || !currentExecution) ? '#10B981' : '#E5E7EB',
            strokeWidth: 1.5
          }
        });
      }
    });
  }

  // 4. Reranking
  if (activeNodes['n_reranking'] || !currentExecution) {
    flowNodes.push({
      id: 'n_reranking',
      type: 'reranking',
      position: { x: 140, y: 255 },
      data: { status: activeNodes['n_reranking']?.status || 'success' }
    });

    flowEdges.push({
      id: 'edge-fusion-rerank',
      source: 'n_fusion',
      target: 'n_reranking',
      style: { 
        stroke: (activeNodes['n_fusion']?.status === 'success' || !currentExecution) ? '#10B981' : '#E5E7EB',
        strokeWidth: 1.5
      }
    });
  }

  // 5. Verification
  let prevNode = 'n_reranking';
  if (activeNodes['n_verification'] || !currentExecution) {
    flowNodes.push({
      id: 'n_verification',
      type: 'verification',
      position: { x: 125, y: 335 },
      data: { status: activeNodes['n_verification']?.status || 'success' }
    });

    flowEdges.push({
      id: 'edge-rerank-verify',
      source: 'n_reranking',
      target: 'n_verification',
      style: { 
        stroke: (activeNodes['n_reranking']?.status === 'success' || !currentExecution) ? '#10B981' : '#E5E7EB',
        strokeWidth: 1.5
      }
    });
    prevNode = 'n_verification';
  }

  // 6. Compress
  if (activeNodes['n_compress'] || !currentExecution) {
    flowNodes.push({
      id: 'n_compress',
      type: 'compress',
      position: { x: 140, y: 415 },
      data: { status: activeNodes['n_compress']?.status || 'success' }
    });

    flowEdges.push({
      id: `edge-${prevNode}-compress`,
      source: prevNode,
      target: 'n_compress',
      style: { 
        stroke: (activeNodes[prevNode]?.status === 'success' || !currentExecution) ? '#10B981' : '#E5E7EB',
        strokeWidth: 1.5
      }
    });
  }

  // 7. Generate
  if (activeNodes['n_generate'] || !currentExecution) {
    flowNodes.push({
      id: 'n_generate',
      type: 'generate',
      position: { x: 120, y: 495 },
      data: { status: activeNodes['n_generate']?.status || 'success' }
    });

    flowEdges.push({
      id: 'edge-compress-generate',
      source: 'n_compress',
      target: 'n_generate',
      style: { 
        stroke: (activeNodes['n_compress']?.status === 'success' || !currentExecution) ? '#10B981' : '#E5E7EB',
        strokeWidth: 1.5
      }
    });
  }

  return (
    <div className="flex-grow overflow-y-auto p-6 flex flex-col gap-6">
      
      {/* HEADER SECTION */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-4 shrink-0 font-sans">
        <div className="flex items-center gap-2">
          <Activity className="w-5 h-5 text-indigo-500 animate-pulse" />
          <h1 className="text-base font-extrabold tracking-tight text-slate-800 uppercase">
            Technical Inspector telemetry
          </h1>
        </div>
        {currentExecution && (
          <div className="flex items-center gap-2 font-mono text-xs">
            <span className="text-slate-400">PLANNER STRATEGY:</span>
            <span className="font-bold text-indigo-600 bg-indigo-50 border border-indigo-100 px-2 py-0.5 rounded">
              {currentExecution.planner_strategy}
            </span>
          </div>
        )}
      </div>

      {/* TOP ROW: ReactFlow DAG (60%) & Grounding Checklists (40%) */}
      <div className="grid grid-cols-5 gap-6">
        
        {/* ReactFlow Canvas container */}
        <div className="col-span-3 bg-white border border-slate-200 rounded-2xl overflow-hidden h-[420px] flex flex-col shadow-sm">
          <div className="px-4 py-2 border-b border-slate-200 bg-slate-50 flex justify-between items-center text-[10px] font-bold text-slate-400 uppercase tracking-widest">
            <span>Execution DAG Topological Graph</span>
            <span className="text-indigo-600 bg-indigo-50 px-1.5 py-0.2 rounded border border-indigo-100">Live Telemetry</span>
          </div>
          <div className="flex-1 relative">
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              nodeTypes={nodeTypes}
              fitView
              fitViewOptions={{ padding: 0.1 }}
              minZoom={0.5}
              maxZoom={1.5}
              nodesDraggable={false}
              connectOnClick={false}
              zoomOnDoubleClick={false}
              zoomOnPinch={false}
              zoomOnScroll={false}
            >
              <Background color="#94A3B8" gap={12} size={0.5} />
              <Controls showInteractive={false} className="!bg-white !border-slate-200 !shadow-sm [&>button]:!bg-white [&>button]:!border-slate-200 [&>button]:!text-slate-400" />
            </ReactFlow>
          </div>
        </div>

        {/* Grounding & Verification Panel */}
        <div className="col-span-2 bg-white border border-slate-200 rounded-2xl p-5 flex flex-col gap-4 shadow-sm font-sans h-[420px] overflow-y-auto">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest border-b border-slate-100 pb-2">
            Verification & Grounding Metrics
          </span>

          {/* Confidence indicators */}
          <div className="flex flex-col gap-3">
            <ConfidenceBar label="Overall Pipeline Grounding" value={0.88} />
            <ConfidenceBar label="Multi-Source Consensus" value={0.74} />
          </div>

          {/* Entity grid checklist */}
          <div className="flex flex-col gap-1.5 mt-2">
            <span className="text-[9px] font-bold text-slate-400 uppercase tracking-wider block mb-1">Entity Grounding checklist</span>
            <div className="grid grid-cols-2 gap-2">
              {mockEntities.map((ent) => (
                <div key={ent.name} className="p-2 border border-slate-200 rounded-xl bg-slate-50 flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-700 truncate max-w-[80px]">{ent.name}</span>
                  {ent.present ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-500 shrink-0" />
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Retry log notification */}
          <div className="border border-amber-100 bg-amber-50/50 rounded-xl p-3 flex gap-2 items-start text-[10px] text-slate-500 mt-2 leading-relaxed font-sans">
            <RotateCw className="w-4 h-4 text-amber-500 shrink-0 animate-spin-slow mt-0.5" />
            <div>
              <span className="font-bold text-slate-700 uppercase block mb-0.5">Verification retry status</span>
              Cognito key rotation alignment finished in-process retry sequence at L4 execution level. Saved transaction logs are loaded inside database.
            </div>
          </div>
        </div>

      </div>

      {/* BOTTOM SECTION: Document Index Lists, Fusion & Reranking */}
      <div className="grid grid-cols-5 gap-6">
        
        {/* Quad column index lists (3 columns width - spans 3 columns) */}
        <div className="col-span-3 bg-white border border-slate-200 rounded-2xl p-5 flex flex-col gap-4 shadow-sm">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest border-b border-slate-100 pb-2">
            Multi-Source Index Retrieval outputs (Top 3 Documents)
          </span>

          <div className="grid grid-cols-4 gap-3">
            {/* BM25 */}
            <div className="flex flex-col gap-2">
              <span className="text-[9px] font-bold text-indigo-600 uppercase">BM25 Sparse</span>
              {mockBM25Docs.map(doc => (
                <div 
                  key={doc.id}
                  onMouseEnter={() => setHoveredDoc({ title: doc.title, content: doc.content, source: doc.source, score: doc.score })}
                  className="p-2 border border-slate-100 rounded-xl bg-slate-50/50 hover:border-indigo-400 hover:bg-white transition-all cursor-help"
                >
                  <p className="text-[10px] font-bold text-slate-700 truncate mb-1">{doc.title}</p>
                  <div className="flex justify-between items-center text-[8px] font-mono text-slate-400">
                    <RetrievalSourceTag source={doc.source} />
                    <span>S: {doc.score.toFixed(2)}</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Vector */}
            <div className="flex flex-col gap-2">
              <span className="text-[9px] font-bold text-purple-600 uppercase">Vector Dense</span>
              {mockVectorDocs.map(doc => (
                <div 
                  key={doc.id}
                  onMouseEnter={() => setHoveredDoc({ title: doc.title, content: doc.content, source: doc.source, score: doc.score })}
                  className="p-2 border border-slate-100 rounded-xl bg-slate-50/50 hover:border-purple-400 hover:bg-white transition-all cursor-help"
                >
                  <p className="text-[10px] font-bold text-slate-700 truncate mb-1">{doc.title}</p>
                  <div className="flex justify-between items-center text-[8px] font-mono text-slate-400">
                    <RetrievalSourceTag source={doc.source} />
                    <span>S: {doc.score.toFixed(2)}</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Graph */}
            <div className="flex flex-col gap-2">
              <span className="text-[9px] font-bold text-orange-600 uppercase">Graph Schema</span>
              {mockGraphDocs.map(doc => (
                <div 
                  key={doc.id}
                  onMouseEnter={() => setHoveredDoc({ title: doc.title, content: doc.content, source: doc.source, score: doc.score })}
                  className="p-2 border border-slate-100 rounded-xl bg-slate-50/50 hover:border-orange-400 hover:bg-white transition-all cursor-help"
                >
                  <p className="text-[10px] font-bold text-slate-700 truncate mb-1">{doc.title}</p>
                  <div className="flex justify-between items-center text-[8px] font-mono text-slate-400">
                    <RetrievalSourceTag source={doc.source} />
                    <span>S: {doc.score.toFixed(2)}</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Temporal */}
            <div className="flex flex-col gap-2">
              <span className="text-[9px] font-bold text-emerald-600 uppercase">Temporal logs</span>
              {mockTemporalDocs.map(doc => (
                <div 
                  key={doc.id}
                  onMouseEnter={() => setHoveredDoc({ title: doc.title, content: doc.content, source: doc.source, score: doc.score })}
                  className="p-2 border border-slate-100 rounded-xl bg-slate-50/50 hover:border-emerald-400 hover:bg-white transition-all cursor-help"
                >
                  <p className="text-[10px] font-bold text-slate-700 truncate mb-1">{doc.title}</p>
                  <div className="flex justify-between items-center text-[8px] font-mono text-slate-400">
                    <RetrievalSourceTag source={doc.source} />
                    <span>S: {doc.score.toFixed(2)}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Fused ranking list & Reranker diff (2 columns width - spans 2 columns) */}
        <div className="col-span-2 bg-white border border-slate-200 rounded-2xl p-5 flex flex-col gap-4 shadow-sm font-sans">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest border-b border-slate-100 pb-2">
            RRF Fusion Rankings & Delta Rerank
          </span>

          <div className="flex flex-col gap-2.5">
            {mockFusedDocs.map((doc, idx) => (
              <div 
                key={doc.id}
                onMouseEnter={() => setHoveredDoc({ title: doc.title, content: doc.content, source: doc.sources.map(s => s.source).join(' + '), score: doc.rrfScore })}
                className="p-2 border border-slate-100 rounded-xl bg-slate-50 flex items-center justify-between text-xs hover:border-indigo-400 cursor-help transition-all"
              >
                <div className="flex flex-col">
                  <span className="font-bold text-slate-700 truncate max-w-[150px]">{doc.title}</span>
                  <span className="text-[8px] text-slate-400 font-mono">RRF Score: {doc.rrfScore.toFixed(3)}</span>
                </div>
                {idx === 0 ? (
                  <span className="flex items-center gap-0.5 px-1 py-0.2 rounded border border-emerald-200 bg-emerald-50 text-emerald-600 font-bold text-[8px]">
                    <ArrowUpRight className="w-2.5 h-2.5" />
                    <span>▲2 Rank</span>
                  </span>
                ) : (
                  <span className="flex items-center gap-0.5 px-1 py-0.2 rounded border border-slate-200 bg-slate-50 text-slate-400 font-bold text-[8px]">
                    <ArrowDownRight className="w-2.5 h-2.5" />
                    <span>▼1 Rank</span>
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>

      </div>

      {/* DETAILED OVERLAY DRAWER: slides from right */}
      <AnimatePresence>
        {hoveredDoc && (
          <motion.div 
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-slate-900/10 backdrop-blur-sm z-30 flex justify-end select-none"
            onClick={() => setHoveredDoc(null)}
          >
            <motion.div 
              initial={{ x: 350 }}
              animate={{ x: 0 }}
              exit={{ x: 350 }}
              transition={{ type: "tween", duration: 0.2 }}
              className="w-96 h-full bg-white border-l border-slate-200 p-6 flex flex-col gap-5 font-sans z-40"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex justify-between items-start border-b border-slate-100 pb-3">
                <div className="flex flex-col">
                  <span className="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Inspect Source Record</span>
                  <h2 className="text-xs font-bold text-slate-800 mt-1 leading-tight">{hoveredDoc.title}</h2>
                </div>
                <button 
                  onClick={() => setHoveredDoc(null)}
                  className="p-1 rounded hover:bg-slate-50 transition-colors"
                >
                  <X className="w-4 h-4 text-slate-400 hover:text-slate-600" />
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3 bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs">
                <div>
                  <span className="text-[9px] text-slate-400 uppercase font-bold block mb-1">Index type</span>
                  <RetrievalSourceTag source={hoveredDoc.source} />
                </div>
                <div>
                  <span className="text-[9px] text-slate-400 uppercase font-bold block mb-1">Relative Score</span>
                  <span className="font-bold text-indigo-600">{hoveredDoc.score > 0 ? hoveredDoc.score.toFixed(3) : 'Reranked'}</span>
                </div>
              </div>

              <div className="flex-1 overflow-y-auto">
                <span className="text-[9px] text-slate-400 uppercase font-bold block mb-1.5">Document Excerpt Text</span>
                <p className="p-4 border border-slate-200 rounded-xl bg-slate-50 text-xs leading-relaxed text-slate-600 font-sans whitespace-pre-wrap">
                  {hoveredDoc.content}
                </p>
              </div>

              <div className="text-[9px] text-slate-400 text-center font-mono">
                Click outside to close this drawer.
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

    </div>
  );
}
