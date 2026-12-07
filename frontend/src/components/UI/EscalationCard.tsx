import React, { useState } from 'react';
import {
  AlertOctagon,
  ShieldAlert,
  Users,
  FileCheck,
  AlertTriangle,
  Wrench,
  BookOpen,
  ChevronDown,
  ChevronUp,
  FileText,
  Lock,
} from 'lucide-react';
import type { LLMResponse } from '../../types/troubleshooting';
import { Badge } from './Badge';

interface EscalationCardProps {
  response: LLMResponse;
}

// Helper to decode HTML entities and strip leading bullet/number prefixes
const cleanText = (text?: string | null): string => {
  if (!text) return '';
  let str = text;

  // Replace common named and hex HTML entities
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

export const EscalationCard: React.FC<EscalationCardProps> = ({ response }) => {
  const hasPossibleCauses = response.possible_causes && response.possible_causes.length > 0;
  const hasTroubleshootingSteps = response.troubleshooting_steps && response.troubleshooting_steps.length > 0;
  const hasSources = response.sources && response.sources.length > 0;

  const safetyWarning = cleanText(response.safety_warning);
  const escalationReason = cleanText(response.escalation_reason);

  // Distinguish emergency hazard vs technician maintenance escalation
  const isEmergency = Boolean(
    safetyWarning &&
    /smoke|fire|burn|shock|spark|arc|leak|explosion|blast/i.test(
      `${safetyWarning} ${escalationReason}`
    )
  );

  const [handoffExpanded, setHandoffExpanded] = useState<boolean>(true);
  const [sourcesExpanded, setSourcesExpanded] = useState<boolean>(false);

  return (
    <div
      className={`mt-3 p-4 md:p-5 rounded-xl shadow-2xl text-gray-100 max-w-2xl w-full border ${
        isEmergency
          ? 'bg-[#180a0d] border-red-600/80 ring-1 ring-red-500/40'
          : 'bg-[#18150c] border-amber-600/70 ring-1 ring-amber-500/30'
      }`}
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between pb-3.5 border-b border-gray-800 mb-4 gap-2">
        <div className="flex items-center gap-2.5">
          <div
            className={`w-7 h-7 rounded-md flex items-center justify-center ${
              isEmergency
                ? 'bg-red-500/20 text-red-400 border border-red-500/40'
                : 'bg-amber-500/20 text-amber-400 border border-amber-500/40'
            }`}
          >
            <AlertOctagon className={`w-4 h-4 ${isEmergency ? 'animate-pulse' : ''}`} />
          </div>
          <div>
            <h3
              className={`text-sm font-bold uppercase tracking-wider font-mono ${
                isEmergency ? 'text-red-400' : 'text-amber-400'
              }`}
            >
              {isEmergency ? 'Emergency Hazard Escalation' : 'Technician Review Recommended'}
            </h3>
            <span className="text-[10px] text-gray-400">
              {isEmergency ? 'Safety boundary lockout active' : 'Maintenance engineering intervention required'}
            </span>
          </div>
        </div>

        <Badge variant={isEmergency ? 'danger' : 'warning'} className="font-mono uppercase text-[10px] tracking-wider">
          {isEmergency ? 'Hazard Lockout' : 'Technician Review'}
        </Badge>
      </div>

      {/* Prominent Safety Warning */}
      {safetyWarning && (
        <div
          className={`mb-4 p-3.5 rounded-lg border flex items-start gap-2.5 text-xs shadow-inner ${
            isEmergency
              ? 'bg-red-950/90 border-red-500/80 text-red-100'
              : 'bg-amber-950/70 border-amber-500/60 text-amber-100'
          }`}
        >
          <ShieldAlert className={`w-4 h-4 flex-shrink-0 mt-0.5 ${isEmergency ? 'text-red-400' : 'text-amber-400'}`} />
          <div className="leading-relaxed">
            <span
              className={`font-semibold uppercase tracking-wider text-[10px] font-mono block mb-0.5 ${
                isEmergency ? 'text-red-300' : 'text-amber-300'
              }`}
            >
              Safety Mandate
            </span>
            {safetyWarning}
          </div>
        </div>
      )}

      {/* Escalation Reason */}
      <div className="mb-3.5 bg-[#121626] p-3.5 rounded-lg border border-gray-800">
        <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-gray-400 mb-1">
          Escalation Justification
        </div>
        <p className="text-xs md:text-sm text-gray-200 leading-relaxed font-medium">
          {escalationReason ||
            'The issue exceeds safe operator troubleshooting limits or requires certified technician intervention.'}
        </p>
      </div>

      {/* Preserved Potential Causes */}
      {hasPossibleCauses && (
        <div className="mb-3.5 p-3.5 bg-[#121626] rounded-lg border border-gray-800">
          <div className="flex items-center gap-2 text-xs font-bold text-amber-300 uppercase tracking-wider font-mono mb-2">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
            <span>Identified Potential Causes for Technician Review ({response.possible_causes.length})</span>
          </div>
          <ul className="space-y-2 pl-1">
            {response.possible_causes.map((cause, idx) => {
              const text = cleanListItem(cause);
              if (!text) return null;
              return (
                <li key={idx} className="flex items-start gap-2 text-xs md:text-sm text-gray-200">
                  <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mt-2 flex-shrink-0 select-none" />
                  <span className="leading-relaxed">{text}</span>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* Safe Operator Checks / Technician Handoff Notes */}
      {hasTroubleshootingSteps && (
        <div className="mb-3.5 bg-[#121626] rounded-lg border border-gray-800 overflow-hidden">
          <button
            type="button"
            onClick={() => setHandoffExpanded(!handoffExpanded)}
            className="w-full flex items-center justify-between p-3 text-left hover:bg-gray-800/40 transition cursor-pointer"
          >
            <div className="flex items-center gap-2 text-xs font-bold text-teal uppercase tracking-wider font-mono">
              <Wrench className="w-3.5 h-3.5 text-teal" />
              <span>Diagnostic Observations / Handoff Notes ({response.troubleshooting_steps.length})</span>
            </div>
            {handoffExpanded ? (
              <ChevronUp className="w-4 h-4 text-gray-400" />
            ) : (
              <ChevronDown className="w-4 h-4 text-gray-400" />
            )}
          </button>

          {handoffExpanded && (
            <div className="px-3.5 pb-3.5 pt-1 border-t border-gray-800/60">
              <ol className="space-y-2">
                {response.troubleshooting_steps.map((step, idx) => {
                  const text = cleanListItem(step);
                  if (!text) return null;
                  return (
                    <li key={idx} className="flex items-start gap-2.5 text-xs md:text-sm text-gray-200">
                      <span className="flex items-center justify-center w-4 h-4 rounded-full bg-teal-500/15 border border-teal-500/30 text-teal font-mono font-bold text-[10px] flex-shrink-0 mt-0.5 select-none">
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

      {/* Documentation / Source Citations */}
      {hasSources && (
        <div className="mb-3.5 bg-[#101424] rounded-lg border border-gray-800/80 overflow-hidden text-xs">
          <button
            type="button"
            onClick={() => setSourcesExpanded(!sourcesExpanded)}
            className="w-full flex items-center justify-between p-2.5 text-left hover:bg-gray-800/40 transition cursor-pointer text-gray-400"
          >
            <div className="flex items-center gap-1.5 font-medium">
              <BookOpen className="w-3.5 h-3.5 text-blue-400" />
              <span>Consulted Technical Documentation ({response.sources.length})</span>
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

      {/* Guidance to Qualified Personnel & Facility Safety Procedures */}
      <div className="bg-[#101424] p-3.5 rounded-lg border border-gray-800 text-xs text-gray-300 space-y-2">
        <div className="flex items-start gap-2.5 text-gray-200">
          <Users className="w-4 h-4 text-teal flex-shrink-0 mt-0.5" />
          <span>
            Please refer this issue directly to <strong>qualified and authorized maintenance personnel</strong> for physical inspection and intervention.
          </span>
        </div>
        <div className="flex items-start gap-2.5 text-gray-300">
          <FileCheck className="w-4 h-4 text-blue-400 flex-shrink-0 mt-0.5" />
          <span>
            Adhere strictly to the <strong>facility's approved safety procedures</strong> and standard operating guidelines before servicing this equipment.
          </span>
        </div>
        {isEmergency && (
          <div className="flex items-start gap-2.5 text-red-300 pt-1 border-t border-red-950">
            <Lock className="w-3.5 h-3.5 text-red-400 flex-shrink-0 mt-0.5" />
            <span className="text-[11px]">
              Active emergency lock engaged. Communication disabled to prevent hazardous equipment operation.
            </span>
          </div>
        )}
      </div>
    </div>
  );
};
