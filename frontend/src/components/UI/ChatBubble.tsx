import React from 'react';
import { AlertTriangle, Bot, User } from 'lucide-react';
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
      <div className="flex justify-end mb-3">
        <div className="flex items-start gap-2 max-w-lg">
          <div className="bg-teal-600 text-gray-100 px-4 py-2.5 rounded-2xl rounded-tr-sm text-sm leading-relaxed shadow">
            {content}
          </div>
          <div className="w-7 h-7 rounded-full bg-teal-800 border border-teal-500/30 flex items-center justify-center flex-shrink-0 text-teal-200">
            <User className="w-4 h-4" />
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
      <div className="flex items-start gap-2.5 max-w-2xl">
        <div className="w-8 h-8 rounded-full bg-navy border border-teal/40 flex items-center justify-center flex-shrink-0 text-teal shadow-md mt-0.5">
          <Bot className="w-4 h-4" />
        </div>

        <div className="flex-1 space-y-2">
          {/* Prominent Safety Warning for standard question actions */}
          {!isDiagnose && !isEscalate && response?.safety_warning && (
            <div className="p-3 bg-red-950/80 border border-red-500/60 rounded-lg text-red-200 text-xs shadow-md flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
              <div>
                <span className="font-semibold text-red-300">Safety Notice: </span>
                {response.safety_warning}
              </div>
            </div>
          )}

          {/* Standard conversational response or question bubble */}
          {content && (
            <div className="bg-charcoal-800 border border-gray-700/60 text-gray-100 px-4 py-3 rounded-2xl rounded-tl-sm text-sm leading-relaxed shadow-md">
              {content}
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
