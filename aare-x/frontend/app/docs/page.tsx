"use client";

import React from 'react';
import { FileText, BookOpen, Terminal, Shield } from 'lucide-react';

export default function DocsPage() {
  const sections = [
    {
      title: '1. RAG Multi-Index Router',
      icon: Terminal,
      content: 'AARE-X routes queries adaptively. Based on semantic complexity, the Query Intelligence layer routes queries to BM25, Vector, Graph, or Temporal databases.'
    },
    {
      title: '2. DAG Runtime Execution',
      icon: BookOpen,
      content: 'Tasks are grouped topologically and executed in parallel levels. Edge status updates are streamed in real time to the workbench via Server-Sent Events.'
    },
    {
      title: '3. Grounding & Verification',
      icon: Shield,
      content: 'Every statement generated undergoes relational verification. Key claims and entities are checked against graph schemas and contradicted statements force a pipeline retry.'
    }
  ];

  return (
    <div className="flex-1 overflow-y-auto p-6 flex flex-col gap-6 font-mono">
      <div className="flex items-center gap-2">
        <FileText className="w-5 h-5 text-accent animate-pulse" />
        <h1 className="text-sm font-bold tracking-widest uppercase">AARE-X System Documentation</h1>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {sections.map((sec) => {
          const Icon = sec.icon;
          return (
            <div key={sec.title} className="bg-darksurface border border-darkborder rounded p-5 flex flex-col gap-4">
              <div className="flex items-center gap-2 border-b border-darkborder pb-2">
                <Icon className="w-4 h-4 text-accent" />
                <span className="text-xs font-bold text-text-primary uppercase tracking-wider">{sec.title}</span>
              </div>
              <p className="text-xs text-text-secondary leading-relaxed font-sans">{sec.content}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
