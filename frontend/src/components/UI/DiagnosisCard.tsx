import React, { useState } from 'react';
import {
  CheckCircle2,
  Wrench,
  AlertTriangle,
  BookOpen,
  ShieldAlert,
  ChevronDown,
  ChevronUp,
  FileText,
  Activity,
  Layers,
} from 'lucide-react';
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

  // Collapsible section state for long diagnostic lists
  const [causesExpanded, setCausesExpanded] = useState<boolean>(true);
  const [stepsExpanded, setStepsExpanded] = useState<boolean>(true);
  const [sourcesExpanded, setSourcesExpanded] = useState<boolean>(false);

  return (
    <div className="mt-3 p-4 md:p-5 bg-[#0f1426] border border-teal-500/40 rounded-xl shadow-2xl text-gray-100 max-w-2xl w-full">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between pb-3.5 border-b border-gray-800 mb-4 gap-2">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-md bg-teal-500/10 border border-teal-500/30 flex items-center justify-center text-teal">
            <CheckCircle2 className="w-4 h-4 text-teal" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-gray-100 uppercase tracking-wide font-mono">
              Fault Diagnosis Summary
            </h3>
            <span className="text-[10px] text-gray-400">
              Evidence-based preliminary mechanical evaluation
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Badge variant={isVerified ? 'success' : 'warning'} className="font-mono uppercase text-[10px] tracking-wider">
            {isVerified ? 'Verified Evidence' : 'Preliminary Evaluation'}
          </Badge>
          <Badge
            variant={confidencePercent >= 80 ? 'success' : 'primary'}
            className="font-mono font-bold text-[10px]"
          >
            {confidencePercent}% Confidence
          </Badge>
        </div>
      </div>

      {/* Prominent Safety Notice if included */}
      {safetyWarning && (
        <div className="mb-4 p-3 bg-red-950/70 border border-red-500/50 rounded-lg flex items-start gap-2.5 text-red-200 text-xs shadow-inner">
          <ShieldAlert className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <span className="font-semibold text-red-300 uppercase tracking-wider text-[10px] font-mono block mb-0.5">
              Safety Boundary Reminder
            </span>
            {safetyWarning}
          </div>
        </div>
      )}

      {/* Problem Identification & Evidence Summary */}
      {response.evidence_summary && (
        <div className="mb-3.5 p-3.5 bg-[#141b33] rounded-lg border border-gray-800">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-teal font-mono mb-1.5">
            <Activity className="w-3.5 h-3.5" />
            <span>Problem Summary & Technical Evidence</span>
          </div>
          <p className="text-xs md:text-sm text-gray-200 leading-relaxed">
            {cleanText(response.evidence_summary)}
          </p>
        </div>
      )}

      {/* Evidence Gaps / Unverified Aspects */}
      {response.evidence_gaps && response.evidence_gaps.length > 0 && (
        <div className="mb-3.5 p-3 bg-amber-950/30 rounded-lg border border-amber-700/40 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-amber-400 uppercase tracking-wider text-[11px] font-mono mb-1.5">
            <Layers className="w-3.5 h-3.5" />
            <span>Evidence Gaps & Unverified Aspects</span>
          </div>
          <ul className="space-y-1.5 pl-1 text-gray-300">
            {response.evidence_gaps.map((gap, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="text-amber-400 font-bold select-none">•</span>
                <span className="leading-relaxed">{cleanListItem(gap)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Potential Causes (Collapsible) */}
      {response.possible_causes && response.possible_causes.length > 0 && (
        <div className="mb-3.5 bg-[#12172b] rounded-lg border border-gray-800 overflow-hidden">
          <button
            type="button"
            onClick={() => setCausesExpanded(!causesExpanded)}
            className="w-full flex items-center justify-between p-3 text-left hover:bg-gray-800/40 transition cursor-pointer"
          >
            <div className="flex items-center gap-2 text-xs font-bold text-gray-200 uppercase tracking-wider font-mono">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
              <span>Identified Potential Causes ({response.possible_causes.length})</span>
            </div>
            {causesExpanded ? (
              <ChevronUp className="w-4 h-4 text-gray-400" />
            ) : (
              <ChevronDown className="w-4 h-4 text-gray-400" />
            )}
          </button>

          {causesExpanded && (
            <div className="px-3.5 pb-3.5 pt-1 border-t border-gray-800/60">
              <ul className="space-y-2">
                {response.possible_causes.map((cause, idx) => {
                  const text = cleanListItem(cause);
                  if (!text) return null;
                  return (
                    <li key={idx} className="flex items-start gap-2.5 text-xs md:text-sm text-gray-200">
                      <span className="w-1.5 h-1.5 rounded-full bg-teal mt-2 flex-shrink-0" />
                      <span className="leading-relaxed">{text}</span>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Recommended Next Steps / Safe Operator Actions (Collapsible) */}
      {response.troubleshooting_steps && response.troubleshooting_steps.length > 0 && (
        <div className="mb-3.5 bg-[#12172b] rounded-lg border border-gray-800 overflow-hidden">
          <button
            type="button"
            onClick={() => setStepsExpanded(!stepsExpanded)}
            className="w-full flex items-center justify-between p-3 text-left hover:bg-gray-800/40 transition cursor-pointer"
          >
            <div className="flex items-center gap-2 text-xs font-bold text-teal uppercase tracking-wider font-mono">
              <Wrench className="w-3.5 h-3.5 text-teal" />
              <span>Safe Operator Observation Steps ({response.troubleshooting_steps.length})</span>
            </div>
            {stepsExpanded ? (
              <ChevronUp className="w-4 h-4 text-gray-400" />
            ) : (
              <ChevronDown className="w-4 h-4 text-gray-400" />
            )}
          </button>

          {stepsExpanded && (
            <div className="px-3.5 pb-3.5 pt-1 border-t border-gray-800/60">
              <ol className="space-y-2.5">
                {response.troubleshooting_steps.map((step, idx) => {
                  const text = cleanListItem(step);
                  if (!text) return null;
                  return (
                    <li key={idx} className="flex items-start gap-3 text-xs md:text-sm text-gray-200">
                      <span className="flex items-center justify-center w-5 h-5 rounded-full bg-teal-500/15 border border-teal-500/30 text-teal font-mono font-bold text-[11px] flex-shrink-0 mt-0.5 select-none">
                        {idx + 1}
                      </span>
                      <span className="leading-relaxed">{text}</span>
                    </li>
                  );
                })}
              </ol>
            </div>
          )}
        </div>
      )}

      {/* Sources & Citations (Collapsible) */}
      {response.sources && response.sources.length > 0 && (
        <div className="bg-[#101424] rounded-lg border border-gray-800/80 overflow-hidden text-xs">
          <button
            type="button"
            onClick={() => setSourcesExpanded(!sourcesExpanded)}
            className="w-full flex items-center justify-between p-2.5 text-left hover:bg-gray-800/40 transition cursor-pointer text-gray-400"
          >
            <div className="flex items-center gap-1.5 font-medium">
              <BookOpen className="w-3.5 h-3.5 text-blue-400" />
              <span>Consulted Technical Sources ({response.sources.length})</span>
            </div>
            {sourcesExpanded ? (
              <ChevronUp className="w-3.5 h-3.5 text-gray-500" />
            ) : (
              <ChevronDown className="w-3.5 h-3.5 text-gray-500" />
            )}
          </button>

          {sourcesExpanded && (
            <div className="px-3 pb-3 pt-1 border-t border-gray-800/60">
              <ul className="space-y-1.5">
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
                    <li key={idx} className="flex items-start gap-2 text-[11px]">
                      <FileText className="w-3 h-3 text-blue-400 flex-shrink-0 mt-0.5" />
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
      )}
    </div>
  );
};
