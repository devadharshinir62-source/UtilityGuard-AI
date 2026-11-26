import React from 'react';
import { CheckCircle2, Wrench, AlertTriangle, BookOpen, ShieldAlert } from 'lucide-react';
import type { LLMResponse } from '../../types/troubleshooting';
import { Badge } from './Badge';

interface DiagnosisCardProps {
  response: LLMResponse;
}

export const DiagnosisCard: React.FC<DiagnosisCardProps> = ({ response }) => {
  const confidencePercent = Math.round((response.confidence || 0) * 100);

  return (
    <div className="mt-3 p-4 bg-charcoal-900 border border-teal/40 rounded-lg shadow-xl text-gray-100 max-w-xl">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-gray-700/60 mb-3">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-5 h-5 text-teal flex-shrink-0" />
          <h3 className="text-base font-semibold text-teal tracking-wide">
            Fault Diagnosis Confirmed
          </h3>
        </div>
        <Badge variant={confidencePercent >= 80 ? 'success' : 'warning'}>
          {confidencePercent}% Confidence
        </Badge>
      </div>

      {/* Prominent Safety Warning if included */}
      {response.safety_warning && (
        <div className="mb-4 p-3 bg-red-950/80 border border-red-500/50 rounded-md flex items-start gap-2.5 text-red-200 text-xs">
          <ShieldAlert className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-red-300">Safety Warning: </span>
            {response.safety_warning}
          </div>
        </div>
      )}

      {/* Possible Causes */}
      {response.possible_causes && response.possible_causes.length > 0 && (
        <div className="mb-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2">
            <AlertTriangle className="w-3.5 h-3.5 text-yellow-400" />
            <span>Identified Potential Causes</span>
          </div>
          <ul className="space-y-1.5 pl-2">
            {response.possible_causes.map((cause, idx) => (
              <li key={idx} className="flex items-start gap-2 text-sm text-gray-200">
                <span className="text-teal font-bold">•</span>
                <span>{cause}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Troubleshooting Steps */}
      {response.troubleshooting_steps && response.troubleshooting_steps.length > 0 && (
        <div className="mb-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-300 uppercase tracking-wider mb-2">
            <Wrench className="w-3.5 h-3.5 text-teal" />
            <span>Step-by-Step Operator Actions</span>
          </div>
          <ol className="space-y-2 pl-1">
            {response.troubleshooting_steps.map((step, idx) => (
              <li key={idx} className="flex items-start gap-2.5 text-sm text-gray-200">
                <span className="flex items-center justify-center w-5 h-5 rounded-full bg-teal/20 text-teal font-bold text-xs flex-shrink-0 mt-0.5">
                  {idx + 1}
                </span>
                <span className="leading-relaxed">{step}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      {/* Sources & Citations */}
      {response.sources && response.sources.length > 0 && (
        <div className="pt-2 border-t border-gray-700/60 mt-3 text-xs text-gray-400">
          <div className="flex items-center gap-1.5 mb-1 text-gray-300 font-medium">
            <BookOpen className="w-3.5 h-3.5 text-blue-400" />
            <span>Technical Documentation Citations</span>
          </div>
          <ul className="list-disc list-inside space-y-0.5 pl-1">
            {response.sources.map((src, idx) => (
              <li key={idx} className="truncate">
                {src}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
