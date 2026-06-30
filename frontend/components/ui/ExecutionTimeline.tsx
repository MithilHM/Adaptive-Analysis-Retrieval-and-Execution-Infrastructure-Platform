import React from 'react';
import { Check, Loader2, AlertCircle } from 'lucide-react';

export interface TimelineStage {
  id: string;
  label: string;
  status: 'pending' | 'running' | 'success' | 'failed';
  latency_ms?: number;
}

interface ExecutionTimelineProps {
  stages: TimelineStage[];
  className?: string;
}

export const ExecutionTimeline: React.FC<ExecutionTimelineProps> = ({ stages, className = '' }) => {
  return (
    <div className={`w-full bg-white border border-slate-200 rounded-lg p-4 font-sans shadow-sm ${className}`}>
      <span className="text-[10px] text-slate-400 font-bold uppercase tracking-widest block mb-4">
        Pipeline execution checkpoints
      </span>
      
      <div className="flex items-center justify-between w-full overflow-x-auto py-2">
        {stages.map((stage, idx) => {
          const isLast = idx === stages.length - 1;
          
          let circleBg = 'bg-slate-50 text-slate-400 border-slate-200';
          let textColor = 'text-slate-400';
          let lineBg = 'bg-slate-100';
          let statusIcon = <span className="text-xs font-semibold">{idx + 1}</span>;

          if (stage.status === 'success') {
            circleBg = 'bg-emerald-50 text-emerald-600 border-emerald-300 shadow-sm';
            textColor = 'text-slate-700 font-medium';
            lineBg = 'bg-emerald-500';
            statusIcon = <Check className="w-3.5 h-3.5" />;
          } else if (stage.status === 'running') {
            circleBg = 'bg-indigo-50 text-indigo-600 border-indigo-400 shadow-sm';
            textColor = 'text-indigo-600 font-bold';
            lineBg = 'bg-slate-200 border-dashed animate-pulse';
            statusIcon = <Loader2 className="w-3.5 h-3.5 animate-spin" />;
          } else if (stage.status === 'failed') {
            circleBg = 'bg-rose-50 text-rose-600 border-rose-300 shadow-sm';
            textColor = 'text-rose-600 font-medium';
            lineBg = 'bg-rose-500';
            statusIcon = <AlertCircle className="w-3.5 h-3.5" />;
          }

          return (
            <React.Fragment key={stage.id}>
              {/* Stage Node */}
              <div className="flex flex-col items-center flex-1 min-w-[80px] text-center relative z-10">
                <div className={`w-8 h-8 rounded-full border flex items-center justify-center font-bold mb-2 transition-all duration-300 ${circleBg}`}>
                  {statusIcon}
                </div>
                <span className={`text-[10px] uppercase font-bold tracking-tight truncate max-w-full ${textColor}`}>
                  {stage.label}
                </span>
                <span className="text-[9px] text-slate-400 h-3 mt-0.5 font-mono">
                  {stage.latency_ms !== undefined && stage.latency_ms > 0 ? `${stage.latency_ms}ms` : ''}
                </span>
              </div>
              
              {/* Connection segment */}
              {!isLast && (
                <div className="flex-grow h-[2px] mx-1 relative top-[-14px]">
                  <div className={`h-full w-full rounded transition-all duration-300 ${lineBg}`} />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

export default ExecutionTimeline;
