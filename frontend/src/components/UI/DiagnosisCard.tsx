import React from 'react';
import { CheckCircle2, Wrench, AlertTriangle, BookOpen, ShieldAlert } from 'lucide-react';
import type { LLMResponse } from '../../types/troubleshooting';
import { Badge } from './Badge';

interface DiagnosisCardProps {
  response: LLMResponse;
}

// Helper to decode HTML entities and normalize text
const cleanText = (text?: string | null): string => {
  if (!text) return '';
  let str = text;

  str = str
    .replace(/&#x([0-9a-fA-F]+);/g, (_, hex) => {
      try {
        return String.fromCharCode(parseInt(hex, 16));
      } catch {
        return '';
      }
    })
    .replace(/&#(\d+);/g, (_, dec) => {
      try {
        return String.fromCharCode(parseInt(dec, 10));
      } catch {
        return '';
      }
    })
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&nbsp;/g, ' ');

  return str.trim();
};

// Remove redundant bullets, numbers, dashes from array items when the UI renders list markers
const cleanListItem = (item: string): string => {
  let cleaned = cleanText(item);
  cleaned = cleaned.replace(/^(\d+[\.\)]\s*)+/, '');
  cleaned = cleaned.replace(/^[\-•\*\–\—\s]+/, '');
  return cleaned.trim();
};

export const DiagnosisCard: React.FC<DiagnosisCardProps> = ({ response }) => {
  const confidencePercent = Math.round((response.confidence || 0) * 100);
  const isVerified = (response.sources && response.sources.length > 0) && confidencePercent >= 60;
  const safetyWarning = cleanText(response.safety_warning);

  return (
    <div className="mt-3 p-4 bg-charcoal-900 border border-teal/40 rounded-lg shadow-xl text-gray-100 max-w-xl">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-gray-700/60 mb-3">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-5 h-5 text-teal flex-shrink-0" />
          <h3 className="text-base font-semibold text-teal tracking-wide">
            Fault Diagnosis Summary
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={isVerified ? 'success' : 'warning'}>
            {isVerified ? 'Verified Evidence' : 'Preliminary Evaluation'}
          </Badge>
          <Badge variant={confidencePercent >= 80 ? 'success' : 'primary'}>
            {confidencePercent}% Confidence
          </Badge>
        </div>
      </div>

      {/* Prominent Safety Warning if included */}
      {safetyWarning && (
        <div className="mb-4 p-3 bg-red-950/80 border border-red-500/50 rounded-md flex items-start gap-2.5 text-red-200 text-xs">
          <ShieldAlert className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <span className="font-semibold text-red-300">Safety Warning: </span>
            {safetyWarning}
          </div>
        </div>
      )}

      {/* Evidence Summary if provided */}
      {response.evidence_summary && (
        <div className="mb-3 p-3 bg-charcoal-800/80 rounded border border-gray-700/50">
          <div className="text-xs font-semibold uppercase tracking-wider text-teal mb-1">
            Problem Identification & Evidence Summary
          </div>
          <p className="text-sm text-gray-200 leading-relaxed">
            {cleanText(response.evidence_summary)}
          </p>
        </div>
      )}

      {/* Evidence Gaps / Unverified Aspects if provided */}
      {response.evidence_gaps && response.evidence_gaps.length > 0 && (
        <div className="mb-3 p-2.5 bg-yellow-950/30 rounded border border-yellow-700/40 text-xs">
          <div className="font-semibold text-yellow-400 mb-1">
            Evidence Gaps & Unverified Data
          </div>
          <ul className="space-y-1 pl-1 text-gray-300">
            {response.evidence_gaps.map((gap, idx) => (
              <li key={idx} className="flex items-start gap-1.5">
                <span className="text-yellow-400 font-bold">•</span>
                <span>{cleanListItem(gap)}</span>
              </li>
            ))}
          </ul>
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
            {response.possible_causes.map((cause, idx) => {
              const text = cleanListItem(cause);
              if (!text) return null;
              return (
                <li key={idx} className="flex items-start gap-2 text-sm text-gray-200">
                  <span className="text-teal font-bold select-none">•</span>
                  <span className="leading-relaxed">{text}</span>
                </li>
              );
            })}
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
            {response.troubleshooting_steps.map((step, idx) => {
              const text = cleanListItem(step);
              if (!text) return null;
              return (
                <li key={idx} className="flex items-start gap-2.5 text-sm text-gray-200">
                  <span className="flex items-center justify-center w-5 h-5 rounded-full bg-teal/20 text-teal font-bold text-xs flex-shrink-0 mt-0.5 select-none">
                    {idx + 1}
                  </span>
                  <span className="leading-relaxed">{text}</span>
                </li>
              );
            })}
          </ol>
        </div>
      )}

      {/* Sources & Citations */}
      {response.sources && response.sources.length > 0 && (
        <div className="pt-2 border-t border-gray-700/60 mt-3 text-xs text-gray-400">
          <div className="flex items-center gap-1.5 mb-1.5 text-gray-300 font-medium">
            <BookOpen className="w-3.5 h-3.5 text-blue-400" />
            <span>Technical Documentation Citations</span>
          </div>
          <ul className="space-y-1 pl-1">
            {response.sources.map((src, idx) => {
              let label = src;
              try {
                const parsed = new URL(src);
                const pathParts = parsed.pathname.split('/').filter(Boolean);
                const lastPart = pathParts[pathParts.length - 1];
                label = lastPart ? `${parsed.hostname} (${decodeURIComponent(lastPart)})` : parsed.hostname;
              } catch {
                label = src;
              }

              const isLink = src.startsWith('http://') || src.startsWith('https://');

              return (
                <li key={idx} className="flex items-start gap-1.5 text-[11px]">
                  <span className="text-blue-400 font-bold">•</span>
                  {isLink ? (
                    <a
                      href={src}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-teal-400 hover:text-teal-300 underline underline-offset-2 break-all transition"
                      title={src}
                    >
                      {label}
                    </a>
                  ) : (
                    <span className="text-gray-300">{src}</span>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
};
