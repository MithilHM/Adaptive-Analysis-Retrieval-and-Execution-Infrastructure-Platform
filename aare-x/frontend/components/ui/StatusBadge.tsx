import React from 'react';

interface StatusBadgeProps {
  status: 'pending' | 'running' | 'success' | 'done' | 'failed' | 'retrying' | string;
  className?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, className = '' }) => {
  const normStatus = status.toLowerCase();
  
  let bgClass = 'bg-slate-100 text-slate-600 border-slate-200';
  let dotClass = 'bg-slate-400';
  let label = 'PENDING';
  let isPulsing = false;

  if (normStatus === 'running') {
    bgClass = 'bg-indigo-50 text-indigo-700 border-indigo-200';
    dotClass = 'bg-indigo-600 animate-pulse-fast shadow-[0_0_6px_rgba(79,70,229,0.4)]';
    label = 'RUNNING';
    isPulsing = true;
  } else if (normStatus === 'success' || normStatus === 'done' || normStatus === 'completed') {
    bgClass = 'bg-emerald-50 text-emerald-700 border-emerald-200';
    dotClass = 'bg-emerald-600';
    label = 'COMPLETE';
  } else if (normStatus === 'failed' || normStatus === 'error') {
    bgClass = 'bg-rose-50 text-rose-700 border-rose-200';
    dotClass = 'bg-rose-600';
    label = 'FAILED';
  } else if (normStatus === 'retrying') {
    bgClass = 'bg-amber-50 text-amber-700 border-amber-200';
    dotClass = 'bg-amber-600';
    label = 'RETRYING';
    isPulsing = true;
  }

  return (
    <div className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-[10px] font-sans tracking-wide font-semibold ${bgClass} ${className}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dotClass} ${isPulsing ? 'scale-110' : ''}`} />
      <span>{label}</span>
    </div>
  );
};

export default StatusBadge;
