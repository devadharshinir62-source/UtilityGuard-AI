import React from 'react';
import { Cpu, AlertCircle, HelpCircle, Activity, Info, Tag } from 'lucide-react';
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
    <div className="p-4 bg-charcoal-800 border border-gray-700/60 rounded-lg shadow-lg">
      <div className="flex items-center justify-between pb-3 border-b border-gray-700/60 mb-3">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 text-teal" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-teal">
            Diagnostic Dossier
          </h2>
        </div>
        {sessionId && (
          <span className="text-[11px] font-mono text-gray-400 bg-charcoal-900 px-2 py-0.5 rounded border border-gray-700/50">
            ID: {sessionId.slice(0, 8)}...
          </span>
        )}
      </div>

      {!hasInfo ? (
        <div className="text-center py-6 text-gray-400 text-xs">
          <p>No equipment selected.</p>
          <p className="text-gray-500 mt-1">Information will populate live as the interview progresses.</p>
        </div>
      ) : (
        <div className="space-y-3 text-xs">
          {/* Equipment Type */}
          <div className="flex items-center justify-between">
            <span className="text-gray-400 flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5 text-teal" />
              <span>Equipment:</span>
            </span>
            <span className="font-medium text-gray-100">
              {equipmentType ? (
                <Badge variant="primary">{equipmentType}</Badge>
              ) : (
                <span className="text-gray-500 italic">Not selected</span>
              )}
            </span>
          </div>

          {/* Equipment Model */}
          <div className="flex items-center justify-between">
            <span className="text-gray-400 flex items-center gap-1.5">
              <Tag className="w-3.5 h-3.5 text-blue-400" />
              <span>Model / Series:</span>
            </span>
            <span className="font-medium text-gray-200">
              {collectedInfo?.equipment_model || (
                <span className="text-gray-500 italic">Pending</span>
              )}
            </span>
          </div>

          {/* Error Code */}
          <div className="flex items-center justify-between">
            <span className="text-gray-400 flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5 text-yellow-400" />
              <span>Error Code:</span>
            </span>
            <span>
              {collectedInfo?.error_code ? (
                <span className="font-mono font-bold bg-yellow-950/80 text-yellow-300 border border-yellow-600/40 px-2 py-0.5 rounded">
                  {collectedInfo.error_code}
                </span>
              ) : (
                <span className="text-gray-500 italic">None reported</span>
              )}
            </span>
          </div>

          {/* Operating Conditions */}
          {collectedInfo?.operating_conditions && (
            <div className="pt-2 border-t border-gray-700/40">
              <span className="text-gray-400 font-medium block mb-1">Operating Conditions:</span>
              <p className="text-gray-200 bg-charcoal-900 p-2 rounded border border-gray-700/40 text-[11px] leading-relaxed">
                {collectedInfo.operating_conditions}
              </p>
            </div>
          )}

          {/* Symptoms */}
          {sanitizedSymptoms.length > 0 && (
            <div className="pt-2 border-t border-gray-700/40">
              <span className="text-gray-400 font-medium flex items-center gap-1 mb-1.5">
                <Activity className="w-3.5 h-3.5 text-teal" />
                <span>Observed Symptoms ({sanitizedSymptoms.length}):</span>
              </span>
              <div className="flex flex-wrap gap-1.5">
                {sanitizedSymptoms.map((symptom, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center px-2 py-0.5 rounded text-[11px] bg-teal-950/80 text-teal-300 border border-teal-700/40"
                  >
                    {symptom}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Unknown Fields */}
          {collectedInfo?.unknown_fields && collectedInfo.unknown_fields.length > 0 && (
            <div className="pt-2 border-t border-gray-700/40">
              <span className="text-gray-400 font-medium flex items-center gap-1 mb-1.5 text-gray-400">
                <HelpCircle className="w-3.5 h-3.5 text-gray-400" />
                <span>Marked Unknown ({collectedInfo.unknown_fields.length}):</span>
              </span>
              <div className="flex flex-wrap gap-1.5">
                {collectedInfo.unknown_fields.map((field, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center px-2 py-0.5 rounded text-[11px] bg-gray-800 text-gray-400 border border-gray-700"
                  >
                    {field}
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
