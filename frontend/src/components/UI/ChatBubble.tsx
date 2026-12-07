import React from 'react';
import { AlertTriangle, Wrench, UserCheck } from 'lucide-react';
import type { LLMResponse } from '../../types/troubleshooting';
import { DiagnosisCard } from './DiagnosisCard';
import { EscalationCard } from './EscalationCard';

export interface ChatMessage {
  id?: string;
  sender: 'user' | 'assistant';
  content: string;
  response?: LLMResponse;
}

interface ChatBubbleProps {
  sender: 'user' | 'assistant';
  content: string;
  response?: LLMResponse;
}

export const ChatBubble: React.FC<ChatBubbleProps> = ({ sender, content, response }) => {
  const isUser = sender === 'user';

  if (isUser) {
    return (
      <div className="flex justify-end mb-3.5">
        <div className="flex items-start gap-2.5 max-w-xl">
          <div className="bg-[#14323c] border border-teal-500/30 text-teal-100 px-4 py-3 rounded-2xl rounded-tr-xs text-xs md:text-sm leading-relaxed shadow-md">
            <div className="text-[10px] font-mono uppercase tracking-wider text-teal-400/80 mb-1 font-semibold">
              Plant Operator
            </div>
            <div className="whitespace-pre-wrap">{content}</div>
          </div>
          <div className="w-8 h-8 rounded-lg bg-teal-900/60 border border-teal-500/40 flex items-center justify-center flex-shrink-0 text-teal-300 shadow">
            <UserCheck className="w-4 h-4" />
          </div>
        </div>
      </div>
    );
  }

  // Assistant turn
  const isDiagnose = response?.action === 'diagnose';
  const isEscalate = response?.action === 'escalate';

  return (
    <div className="flex justify-start mb-4">
      <div className="flex items-start gap-2.5 max-w-2xl w-full">
        <div className="w-8 h-8 rounded-lg bg-[#151c33] border border-blue-500/30 flex items-center justify-center flex-shrink-0 text-blue-400 shadow-md mt-0.5">
          <Wrench className="w-4 h-4 text-teal" />
        </div>

        <div className="flex-1 space-y-2.5 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-mono uppercase tracking-wider text-gray-400 font-bold">
              DICV Assistant
            </span>
            {isDiagnose && (
              <span className="text-[10px] uppercase font-mono px-1.5 py-0.2 rounded bg-teal-950/60 text-teal border border-teal-500/30">
                Evaluation Output
              </span>
            )}
            {isEscalate && (
              <span className="text-[10px] uppercase font-mono px-1.5 py-0.2 rounded bg-red-950/60 text-red-400 border border-red-500/30">
                Escalation Notice
              </span>
            )}
          </div>

          {/* Prominent Safety Warning for standard question actions */}
          {!isDiagnose && !isEscalate && response?.safety_warning && (
            <div className="p-3 bg-red-950/70 border border-red-500/50 rounded-lg text-red-200 text-xs shadow-md flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
              <div className="leading-relaxed">
                <span className="font-semibold text-red-300 uppercase tracking-wide text-[10px] font-mono block mb-0.5">
                  Precautionary Notice
                </span>
                {response.safety_warning}
              </div>
            </div>
          )}

          {/* Standard conversational response or question bubble */}
          {content && (
            <div className="bg-[#12172b] border border-gray-800 text-gray-100 px-4 py-3 rounded-2xl rounded-tl-xs text-xs md:text-sm leading-relaxed shadow-md">
              <div className="whitespace-pre-wrap">{content}</div>
            </div>
          )}

          {/* Structured Diagnosis Card */}
          {isDiagnose && response && <DiagnosisCard response={response} />}

          {/* Structured Escalation Card */}
          {isEscalate && response && <EscalationCard response={response} />}
        </div>
      </div>
    </div>
  );
};
