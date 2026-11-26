import React from 'react';
import { AlertOctagon, ShieldAlert, Users, FileCheck } from 'lucide-react';
import type { LLMResponse } from '../../types/troubleshooting';
import { Badge } from './Badge';

interface EscalationCardProps {
  response: LLMResponse;
}

export const EscalationCard: React.FC<EscalationCardProps> = ({ response }) => {
  return (
    <div className="mt-3 p-4 bg-charcoal-900 border border-red-600/60 rounded-lg shadow-xl text-gray-100 max-w-xl">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-gray-700/60 mb-3">
        <div className="flex items-center gap-2">
          <AlertOctagon className="w-5 h-5 text-red-500 flex-shrink-0 animate-pulse" />
          <h3 className="text-base font-semibold text-red-400 tracking-wide">
            Technician Escalation Required
          </h3>
        </div>
        <Badge variant="danger">Escalated</Badge>
      </div>

      {/* Prominent Safety Warning if included */}
      {response.safety_warning && (
        <div className="mb-4 p-3 bg-red-950/90 border border-red-500 rounded-md flex items-start gap-2.5 text-red-200 text-xs">
          <ShieldAlert className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-red-300">Hazard Warning: </span>
            {response.safety_warning}
          </div>
        </div>
      )}

      {/* Escalation Reason */}
      <div className="mb-3 bg-charcoal-800/80 p-3 rounded border border-gray-700/40">
        <div className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-1">
          Escalation Reason
        </div>
        <p className="text-sm text-gray-200 leading-relaxed font-medium">
          {response.escalation_reason ||
            'The issue exceeds safe operator troubleshooting limits or requires certified technician intervention.'}
        </p>
      </div>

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
