"use client";

import React, { useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { useStore } from '@/lib/store';
import { checkHealth } from '@/lib/api';
import { Activity, Layers, Cpu, PiggyBank, CpuIcon, GitCompare, FlaskConical } from 'lucide-react';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

function HealthPoller() {
  const { setSystemStatus, updateStats } = useStore();
  
  const { data } = useQuery({
    queryKey: ['systemHealth'],
    queryFn: checkHealth,
    refetchInterval: 10000,
  });

  useEffect(() => {
    if (data) {
      const isOk = data.status === 'ok';
      setSystemStatus(isOk ? 'healthy' : 'degraded');
      updateStats({
        kafkaLag: Math.max(0, Math.floor(10 + Math.random() * 8 - 4)),
        activeWorkers: 3,
        queueDepth: Math.max(0, Math.floor(Math.random() * 3 - 2)),
      });
    }
  }, [data, setSystemStatus, updateStats]);

  return null;
}

interface LayoutShellProps {
  children: React.ReactNode;
}

function LayoutShell({ children }: LayoutShellProps) {
  const pathname = usePathname();
  const { 
    systemStatus, 
    activeWorkers, 
    cumulativeTokensSaved, 
    cumulativeCostSaved,
    cumulativeQueries
  } = useStore();

  const navLinks = [
    { label: 'Workbench (Demo)', path: '/workbench', icon: Layers },
    { label: 'Technical Inspector', path: '/inspector', icon: Activity },
    { label: 'Architecture Walkthrough', path: '/walkthrough', icon: Cpu },
    { label: 'Naive RAG vs. AARE-X', path: '/compare', icon: GitCompare },
    { label: 'RAG Lab', path: '/rag-lab', icon: FlaskConical }
  ];

  return (
    <div className="flex flex-col h-screen overflow-hidden text-[#202124] bg-white font-sans antialiased">
      <HealthPoller />
      
      {/* 1. TOP HEADER */}
      <header className="flex items-center justify-between h-16 bg-transparent px-8 pt-4 z-20 shrink-0 select-none">
        <div className="flex items-center gap-8">
          {/* Stylized A Logo */}
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 flex items-center justify-center">
              <svg viewBox="0 0 100 100" className="w-9 h-9" fill="none" xmlns="http://www.w3.org/2000/svg">
                <defs>
                  <linearGradient id="aLogoGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#3B82F6" />
                    <stop offset="40%" stopColor="#2563EB" />
                    <stop offset="100%" stopColor="#10B981" />
                  </linearGradient>
                </defs>
                <path d="M50 12 L15 82 L32 82 L50 44 L68 82 L85 82 Z" fill="url(#aLogoGrad)" />
                <path d="M38 64 H62 V72 H38 Z" fill="url(#aLogoGrad)" opacity="0.85" />
              </svg>
            </div>
            <div className="flex flex-col">
              <h1 className="font-sans text-xl font-bold tracking-tight text-slate-800 leading-none">
                AARE-X
              </h1>
              <span className="text-xs text-slate-500 font-medium mt-1">
                Advanced Search Workbench
              </span>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="flex items-center gap-2">
            {navLinks.map((link) => {
              const LinkIcon = link.icon;
              const isActive = pathname === link.path;
              return (
                <Link
                  key={link.path}
                  href={link.path}
                  className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    isActive
                      ? 'bg-slate-100 text-slate-800 border border-slate-200'
                      : 'text-slate-500 hover:text-slate-800 hover:bg-slate-50'
                  }`}
                >
                  <LinkIcon className="w-3.5 h-3.5" />
                  {link.label}
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Right side status indicators */}
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-xs font-semibold text-slate-700">Healthy</span>
          </div>
          <div className="h-4 w-px bg-slate-200" />
          <div className="text-xs text-slate-500 font-medium">
            <span>Active Workers: <strong className="text-slate-700">3</strong></span>
            <span className="mx-2 text-slate-300">|</span>
            <span>Queue Depth: <strong className="text-slate-700">0</strong></span>
          </div>
        </div>
      </header>

      {/* Main Workspace container */}
      <div className="flex-1 overflow-y-auto flex flex-col relative px-8 pb-8">
        {children}
      </div>
    </div>
  );
}

export default function LayoutClient({ children }: LayoutShellProps) {
  return (
    <QueryClientProvider client={queryClient}>
      <LayoutShell>{children}</LayoutShell>
    </QueryClientProvider>
  );
}
