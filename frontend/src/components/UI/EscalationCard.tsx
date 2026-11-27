import React from 'react';
import { AlertOctagon, ShieldAlert, Users, FileCheck, AlertTriangle, Wrench, BookOpen } from 'lucide-react';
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
  // Strip leading list markers like "1. ", "1) ", "- ", "• ", "* "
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

  return (
    <div className="mt-3 p-4 bg-charcoal-900 border border-red-600/60 rounded-lg shadow-xl text-gray-100 max-w-xl">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-gray-700/60 mb-3">
        <div className="flex items-center gap-2">
          <AlertOctagon className={`w-5 h-5 ${isEmergency ? 'text-red-500 animate-pulse' : 'text-yellow-500'} flex-shrink-0`} />
          <h3 className="text-base font-semibold text-red-400 tracking-wide">
            {isEmergency ? 'Emergency Hazard Escalation' : 'Technician Review Recommended'}
          </h3>
        </div>
        <Badge variant={isEmergency ? 'danger' : 'warning'}>
          {isEmergency ? 'Emergency' : 'Technician Review'}
        </Badge>
      </div>

      {/* Prominent Safety Warning if included and distinct from escalation reason */}
      {safetyWarning && safetyWarning !== escalationReason && (
        <div className="mb-4 p-3 bg-red-950/90 border border-red-500 rounded-md flex items-start gap-2.5 text-red-200 text-xs">
          <ShieldAlert className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <span className="font-semibold text-red-300">Safety Notice: </span>
            {safetyWarning}
          </div>
        </div>
      )}

      {/* Escalation Reason */}
      <div className="mb-3 bg-charcoal-800/80 p-3 rounded border border-gray-700/40">
        <div className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-1">
          Escalation Reason
        </div>
        <p className="text-sm text-gray-200 leading-relaxed font-medium">
          {escalationReason ||
            'The issue exceeds safe operator troubleshooting limits or requires certified technician intervention.'}
        </p>
      </div>

      {/* Preserved Potential Causes (if identified during troubleshooting) */}
      {hasPossibleCauses && (
        <div className="mb-3 p-3 bg-charcoal-800/60 rounded border border-gray-700/40">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-yellow-300 uppercase tracking-wider mb-2">
            <AlertTriangle className="w-3.5 h-3.5 text-yellow-400" />
            <span>Identified Potential Causes for Technician Review</span>
          </div>
          <ul className="space-y-1.5 pl-1 text-xs text-gray-200">
            {response.possible_causes.map((cause, idx) => {
              const text = cleanListItem(cause);
              if (!text) return null;
              return (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-yellow-400 font-bold select-none">•</span>
                  <span className="leading-relaxed">{text}</span>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* Safe Operator Steps / Technician Inspection Items */}
      {hasTroubleshootingSteps && (
        <div className="mb-3 p-3 bg-charcoal-800/60 rounded border border-gray-700/40">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-teal uppercase tracking-wider mb-2">
            <Wrench className="w-3.5 h-3.5 text-teal" />
            <span>Preliminary Diagnostic Checks / Handoff Notes</span>
          </div>
          <ol className="space-y-1.5 pl-1 text-xs text-gray-200">
            {response.troubleshooting_steps.map((step, idx) => {
              const text = cleanListItem(step);
              if (!text) return null;
              return (
                <li key={idx} className="flex items-start gap-2">
                  <span className="flex items-center justify-center w-4 h-4 rounded-full bg-teal/20 text-teal font-bold text-[10px] flex-shrink-0 mt-0.5 select-none">
                    {idx + 1}
                  </span>
                  <span className="leading-relaxed">{text}</span>
                </li>
              );
            })}
          </ol>
        </div>
      )}

      {/* Documentation / Source Citations */}
      {hasSources && (
        <div className="mb-3 p-3 bg-charcoal-800/40 rounded border border-gray-700/30 text-xs text-gray-400">
          <div className="flex items-center gap-1.5 mb-1.5 text-gray-300 font-medium">
            <BookOpen className="w-3.5 h-3.5 text-blue-400" />
            <span>Consulted Technical Documentation</span>
          </div>
          <ul className="space-y-1 pl-1">
            {response.sources.map((src, idx) => {
              // Parse URL for clean human-readable domain or filename
              let label = src;
              try {
                const parsed = new URL(src);
                const pathParts = parsed.pathname.split('/').filter(Boolean);
                const lastPart = pathParts[pathParts.length - 1];
                label = lastPart ? `${parsed.hostname} (${decodeURIComponent(lastPart)})` : parsed.hostname;
              } catch {
                // If not a full URL, display as text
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

      {/* Guidance to Qualified Personnel & Facility Safety Procedures */}
      <div className="bg-charcoal-800/50 p-3 rounded border border-gray-700/30 text-xs text-gray-300 space-y-2">
        <div className="flex items-start gap-2 text-gray-200">
          <Users className="w-4 h-4 text-teal flex-shrink-0 mt-0.5" />
          <span>
            Please refer this issue directly to <strong>qualified and authorized maintenance personnel</strong> for inspection and intervention.
          </span>
        </div>
        <div className="flex items-start gap-2 text-gray-300">
          <FileCheck className="w-4 h-4 text-blue-400 flex-shrink-0 mt-0.5" />
          <span>
            Adhere strictly to the <strong>facility's approved safety procedures</strong> and standard operating guidelines before approaching or servicing this equipment.
          </span>
        </div>
      </div>
    </div>
  );
};
