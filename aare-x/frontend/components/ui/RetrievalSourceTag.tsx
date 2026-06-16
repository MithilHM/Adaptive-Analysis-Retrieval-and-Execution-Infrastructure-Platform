import React from 'react';

interface RetrievalSourceTagProps {
  source: 'BM25' | 'Vector' | 'Graph' | 'Temporal' | string;
  className?: string;
}

export const RetrievalSourceTag: React.FC<RetrievalSourceTagProps> = ({ source, className = '' }) => {
  const normSource = source.toUpperCase();
  
  let colorClass = 'bg-slate-50 text-slate-500 border-slate-200';

  if (normSource.includes('BM25')) {
    colorClass = 'bg-indigo-50 text-indigo-600 border-indigo-200';
  } else if (normSource.includes('VECTOR')) {
    colorClass = 'bg-purple-50 text-purple-600 border-purple-200';
  } else if (normSource.includes('GRAPH')) {
    colorClass = 'bg-orange-50 text-orange-600 border-orange-200';
  } else if (normSource.includes('TEMPORAL')) {
    colorClass = 'bg-emerald-50 text-emerald-600 border-emerald-200';
  }

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded border text-[9px] font-sans font-bold tracking-wider ${colorClass} ${className}`}>
      {normSource}
    </span>
  );
};

export default RetrievalSourceTag;
