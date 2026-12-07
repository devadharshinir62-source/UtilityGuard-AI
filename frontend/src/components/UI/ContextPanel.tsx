import React, { useState } from 'react';
import {
  Cpu,
  HelpCircle,
  Activity,
  Info,
  Tag,
  AlertTriangle,
  Layers,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import type { CollectedInfo, EquipmentType } from '../../types/troubleshooting';
import { Badge } from './Badge';

interface ContextPanelProps {
  equipmentType?: EquipmentType | null;
  collectedInfo?: CollectedInfo | null;
  sessionId?: string | null;
}

/**
 * Defensively check if a symptom string duplicates or explicitly identifies the error code.
 */
const isErrorCodeDuplicate = (symptom: string, errorCode?: string | null): boolean => {
  if (!errorCode || !symptom) return false;
  const sNorm = symptom.trim().toLowerCase();
  const eNorm = errorCode.trim().toLowerCase();
  if (!eNorm) return false;
  if (sNorm === eNorm) return true;

  const escaped = eNorm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const pattern = new RegExp(
    `^(?:(?:the\\s+)?(?:control\\s+panel\\s+)?(?:displays\\s+|shows\\s+)?)?(?:error|fault|alarm|code)?[\\s:–-]*(?:code[\\s:–-]*)?${escaped}$`,
    'i',
  );
  return pattern.test(sNorm);
};

export const ContextPanel: React.FC<ContextPanelProps> = ({
  equipmentType,
  collectedInfo,
  sessionId,
}) => {
  const [symptomsExpanded, setSymptomsExpanded] = useState<boolean>(true);

  const sanitizedSymptoms = (collectedInfo?.symptoms || []).filter(
    (s) => !isErrorCodeDuplicate(s, collectedInfo?.error_code),
  );

  const hasInfo =
    equipmentType ||
    collectedInfo?.equipment_model ||
    collectedInfo?.error_code ||
    sanitizedSymptoms.length > 0 ||
    collectedInfo?.operating_conditions ||
    (collectedInfo?.unknown_fields && collectedInfo.unknown_fields.length > 0);

  return (
    <div className="p-3.5 md:p-4 bg-[#0d1222] border border-gray-800/90 rounded-xl shadow-xl flex flex-col min-h-0 lg:flex-1">
      <div className="flex-shrink-0 flex items-center justify-between pb-2.5 border-b border-gray-800/80 mb-2.5">
        <div className="flex items-center gap-2">
          <Info className="w-3.5 h-3.5 text-teal" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-gray-200 font-mono">
            Diagnostic Dossier
          </h2>
        </div>
        {sessionId && (
          <span className="text-[10px] font-mono text-teal-400/90 bg-teal-950/40 px-2 py-0.5 rounded border border-teal-800/40">
            ID: {sessionId.slice(0, 8)}
          </span>
        )}
      </div>

      {!hasInfo ? (
        <div className="flex-1 flex flex-col items-center justify-center text-center py-6 text-gray-400 text-xs space-y-1">
          <Layers className="w-5 h-5 text-gray-600 mx-auto mb-1.5" />
          <p className="font-medium text-gray-300">No machinery selected</p>
          <p className="text-[11px] text-gray-500">Telemetry and context update dynamically.</p>
        </div>
      ) : (
        <div className="flex-1 min-h-0 overflow-y-auto pr-0.5 space-y-2.5 text-xs">
          {/* Equipment Type */}
          <div className="flex items-center justify-between pb-2 border-b border-gray-800/50">
            <span className="text-gray-400 flex items-center gap-1.5 font-medium">
              <Cpu className="w-3.5 h-3.5 text-teal" />
              <span>Equipment:</span>
            </span>
            <span className="font-semibold text-gray-100">
              {equipmentType ? (
                <Badge variant="success" className="font-mono uppercase text-[10px] px-1.5 py-0.5">
                  {equipmentType}
                </Badge>
              ) : (
                <span className="text-gray-500 italic">Pending</span>
              )}
            </span>
          </div>

          {/* Equipment Model */}
          <div className="flex items-center justify-between pb-2 border-b border-gray-800/50">
            <span className="text-gray-400 flex items-center gap-1.5 font-medium">
              <Tag className="w-3.5 h-3.5 text-blue-400" />
              <span>Model / Series:</span>
            </span>
            <span className="font-mono text-gray-200 font-semibold text-[11px]">
              {collectedInfo?.equipment_model || (
                <span className="text-gray-500 italic font-sans font-normal">Pending</span>
              )}
            </span>
          </div>

          {/* Alarm Code */}
          <div className="flex items-center justify-between pb-2 border-b border-gray-800/50">
            <span className="text-gray-400 flex items-center gap-1.5 font-medium">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
              <span>Alarm Code:</span>
            </span>
            <span className="font-mono font-bold text-amber-300">
              {collectedInfo?.error_code ? (
                <span className="px-1.5 py-0.5 rounded bg-amber-950/60 border border-amber-700/50 text-[10px]">
                  {collectedInfo.error_code}
                </span>
              ) : (
                <span className="text-gray-500 italic font-sans font-normal">None reported</span>
              )}
            </span>
          </div>

          {/* Symptoms List (Expandable) */}
          <div className="pt-0.5">
            <button
              type="button"
              onClick={() => setSymptomsExpanded(!symptomsExpanded)}
              className="w-full flex items-center justify-between text-gray-400 hover:text-gray-200 font-medium transition cursor-pointer mb-1.5"
            >
              <span className="flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-teal" />
                <span>Observed Symptoms ({sanitizedSymptoms.length}):</span>
              </span>
              {sanitizedSymptoms.length > 0 && (
                symptomsExpanded ? <ChevronUp className="w-3.5 h-3.5 text-gray-500" /> : <ChevronDown className="w-3.5 h-3.5 text-gray-500" />
              )}
            </button>

            {sanitizedSymptoms.length > 0 ? (
              symptomsExpanded && (
                <ul className="space-y-1.5 pl-0.5 text-[11px]">
                  {sanitizedSymptoms.map((s, idx) => (
                    <li key={idx} className="flex items-start gap-2 bg-[#121626] p-1.5 rounded border border-gray-800">
                      <span className="w-1.5 h-1.5 rounded-full bg-teal mt-1.5 flex-shrink-0" />
                      <span className="text-gray-200 leading-tight">{s}</span>
                    </li>
                  ))}
                </ul>
              )
            ) : (
              <p className="text-gray-500 italic pl-1 text-[11px]">No symptoms reported yet</p>
            )}
          </div>

          {/* Operating Conditions */}
          {collectedInfo?.operating_conditions && (
            <div className="pt-2 border-t border-gray-800/50">
              <span className="text-gray-400 block mb-1 font-medium text-[11px]">Operating Conditions:</span>
              <p className="text-gray-200 bg-[#121626] p-2 rounded border border-gray-800 text-[11px] leading-relaxed">
                {collectedInfo.operating_conditions}
              </p>
            </div>
          )}

          {/* Unknown Fields */}
          {collectedInfo?.unknown_fields && collectedInfo.unknown_fields.length > 0 && (
            <div className="pt-2 border-t border-gray-800/50">
              <div className="flex items-center gap-1 text-[11px] text-gray-400 mb-1 font-medium">
                <HelpCircle className="w-3 h-3 text-gray-500" />
                <span>Unknown / Pending Fields:</span>
              </div>
              <div className="flex flex-wrap gap-1">
                {collectedInfo.unknown_fields.map((f, idx) => (
                  <span
                    key={idx}
                    className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-[#151a2d] text-gray-300 border border-gray-800"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
