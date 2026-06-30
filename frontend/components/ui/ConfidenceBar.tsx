"use client";

import React from 'react';
import { motion } from 'framer-motion';

interface ConfidenceBarProps {
  value: number; // float between 0.0 and 1.0
  label: string;
  className?: string;
}

export const ConfidenceBar: React.FC<ConfidenceBarProps> = ({ value, label, className = '' }) => {
  const clampedValue = Math.min(Math.max(value, 0), 1);
  const percentage = clampedValue * 100;

  let colorClass = 'bg-rose-500 shadow-[0_0_6px_rgba(239,68,68,0.2)]';
  let textClass = 'text-rose-600 border-rose-200 bg-rose-50';
  let level = 'LOW';

  if (clampedValue >= 0.75) {
    colorClass = 'bg-emerald-500 shadow-[0_0_6px_rgba(16,185,129,0.2)]';
    textClass = 'text-emerald-600 border-emerald-200 bg-emerald-50';
    level = 'EXCELLENT';
  } else if (clampedValue >= 0.65) {
    colorClass = 'bg-amber-500 shadow-[0_0_6px_rgba(245,158,11,0.2)]';
    textClass = 'text-amber-600 border-amber-200 bg-amber-50';
    level = 'WARNING';
  }

  return (
    <div className={`font-sans text-xs w-full ${className}`}>
      <div className="flex justify-between items-center mb-1.5">
        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">{label}</span>
        <div className="flex items-center gap-2">
          <span className={`text-[9px] font-bold px-1.5 py-0.2 rounded border ${textClass}`}>
            {level}
          </span>
          <span className="font-bold text-slate-800">{(clampedValue * 100).toFixed(0)}%</span>
        </div>
      </div>
      
      {/* Tracker background */}
      <div className="h-1.5 w-full bg-slate-100 border border-slate-200/50 rounded-full overflow-hidden">
        <motion.div 
          className={`h-full rounded-full ${colorClass}`}
          initial={{ width: 0 }}
          animate={{ width: `${percentage}%` }}
          transition={{ duration: 0.8, ease: "easeOut" }}
        />
      </div>
    </div>
  );
};

export default ConfidenceBar;
