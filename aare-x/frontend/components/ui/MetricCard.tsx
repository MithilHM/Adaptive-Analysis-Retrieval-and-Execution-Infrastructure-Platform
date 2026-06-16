"use client";

import React from 'react';
import { LineChart, Line, ResponsiveContainer } from 'recharts';
import { ArrowUpRight, ArrowDownRight, Minus } from 'lucide-react';

interface MetricCardProps {
  title: string;
  value: string | number;
  trend?: string | number;
  trendDirection?: 'up' | 'down' | 'neutral';
  sparklineData?: number[];
  className?: string;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  trend,
  trendDirection = 'neutral',
  sparklineData = [30, 40, 35, 50, 49, 60, 55, 70, 68, 80],
  className = ''
}) => {
  const chartData = sparklineData.map((val, idx) => ({ id: idx, value: val }));
  
  let trendColor = 'text-slate-500';
  let TrendIcon = Minus;

  if (trendDirection === 'up') {
    trendColor = 'text-emerald-600 bg-emerald-50 border-emerald-100';
  } else if (trendDirection === 'down') {
    trendColor = 'text-rose-600 bg-rose-50 border-rose-100';
  }

  return (
    <div className={`bg-white border border-slate-200 rounded-lg p-4 font-sans select-none shadow-sm ${className}`}>
      <div className="flex justify-between items-start mb-2">
        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">{title}</span>
        {trend !== undefined && (
          <div className={`flex items-center text-[10px] font-bold px-1.5 py-0.5 rounded border ${trendColor}`}>
            <TrendIcon className="w-3 h-3 mr-0.5" />
            <span>{trend}</span>
          </div>
        )}
      </div>
      
      <div className="flex justify-between items-end">
        <span className="text-2xl font-bold text-slate-800 tracking-tight">{value}</span>
        <div className="w-20 h-8 opacity-60">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <Line 
                type="monotone" 
                dataKey="value" 
                stroke={trendDirection === 'up' ? '#10B981' : trendDirection === 'down' ? '#EF4444' : '#4F46E5'} 
                strokeWidth={2} 
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};

export default MetricCard;
