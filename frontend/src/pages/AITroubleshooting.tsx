import React, { useState } from 'react';
import {
  RotateCcw,
  HelpCircle,
  Cpu,
  ThermometerSnowflake,
  Snowflake,
  Loader2,
  AlertCircle,
  Languages,
} from 'lucide-react';
import { ChatWindow } from '../components/UI/ChatWindow';
import type { ChatMessage } from '../components/UI/ChatBubble';
import { MessageInput } from '../components/UI/MessageInput';
import { ContextPanel } from '../components/UI/ContextPanel';
import { Badge } from '../components/UI/Badge';
import {
  startTroubleshootingSession,
  sendTroubleshootingMessage,
} from '../services/api';
import type {
  EquipmentType,
  SupportedLanguage,
  CollectedInfo,
  ActionType,
} from '../types/troubleshooting';

const AITroubleshooting: React.FC = () => {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [selectedEquipment, setSelectedEquipment] = useState<EquipmentType | null>(null);
  const [selectedLanguage, setSelectedLanguage] = useState<SupportedLanguage>('English');
  const [collectedInfo, setCollectedInfo] = useState<CollectedInfo | null>(null);
  const [currentAction, setCurrentAction] = useState<ActionType | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  /**
   * Handle starting a new troubleshooting session.
   * Calls POST /start with the chosen equipment type and selected language.
   */
  const handleStartSession = async (equipmentType: EquipmentType, lang?: SupportedLanguage) => {
    if (loading) return;
    const languageToUse = lang || selectedLanguage;
    setLoading(true);
    setError(null);

    try {
      const data = await startTroubleshootingSession(equipmentType, languageToUse);
      setSessionId(data.session_id);
      setSelectedEquipment(equipmentType);
      setSelectedLanguage(languageToUse);
      setCollectedInfo(data.response.collected_info);
      setCurrentAction(data.response.action);

      // Display the initial AI question from backend
      const initialMessage: ChatMessage = {
        id: 'msg-start',
        sender: 'assistant',
        content: data.response.question || `Session initialized for ${equipmentType}.`,
        response: data.response,
      };

      setMessages([initialMessage]);
    } catch (err: any) {
      console.error('Failed to start troubleshooting session:', err);
      setError(err?.message || 'Could not connect to the troubleshooting backend service.');
    } finally {
      setLoading(false);
    }
  };

  /**
   * Send a user message to the active session.
   * Calls POST /chat with the session_id and user text.
   */
  const handleSend = async (text: string) => {
    if (!text.trim() || loading || !sessionId) return;

    setLoading(true);
    setError(null);

    // Append user message immediately
    const userMsg: ChatMessage = {
      id: `msg-user-${Date.now()}`,
      sender: 'user',
      content: text,
    };
    setMessages((prev) => [...prev, userMsg]);

    try {
      const data = await sendTroubleshootingMessage(sessionId, text);

      setCollectedInfo(data.response.collected_info);
      setCurrentAction(data.response.action);

      // Assistant message with full LLM response
      const assistantMsg: ChatMessage = {
        id: `msg-ai-${Date.now()}`,
        sender: 'assistant',
        content:
          data.response.question ||
          (data.response.action === 'diagnose'
            ? 'Root cause diagnosis established based on reported evidence.'
            : 'Specialist escalation recommended due to safety or diagnostic boundaries.'),
        response: data.response,
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      console.error('Failed to send troubleshooting message:', err);
      setError(err?.message || 'Failed to communicate with troubleshooting backend.');
    } finally {
      setLoading(false);
    }
  };

  /**
   * Reset state and prompt the user to select language and equipment type again.
   */
  const handleResetSession = () => {
    setSessionId(null);
    setSelectedEquipment(null);
    setSelectedLanguage('English');
    setCollectedInfo(null);
    setCurrentAction(null);
    setMessages([]);
    setError(null);
  };

  // Only truly lock the chat input if an active terminal safety escalation occurs
  const isSafetyLocked = currentAction === 'escalate';

  return (
    <div className="w-full max-w-7xl mx-auto px-3 py-2.5 md:px-5 md:py-3 lg:h-full lg:min-h-0 flex flex-col gap-2.5">
      {/* Error Alert if a request failed */}
      {error && (
        <div className="flex-shrink-0 bg-amber-950/70 border border-amber-600/70 text-amber-200 px-3.5 py-2 rounded-lg text-xs flex items-center justify-between shadow">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-400 flex-shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-xs text-amber-400 hover:text-amber-200 underline font-medium cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Grid: Left Chat Workspace (2/3) + Right Diagnostic Dossier (1/3) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5 lg:gap-4 lg:flex-1 lg:min-h-0 lg:items-stretch">
        {/* Left Column: Chat Workspace (Span 8 of 12) */}
        <div className="lg:col-span-8 flex flex-col bg-[#0d1222] border border-gray-800/90 rounded-xl p-3.5 md:p-4 shadow-2xl lg:h-full lg:min-h-0 lg:overflow-hidden">
          {/* Header Bar */}
          <div className="flex-shrink-0 flex flex-wrap items-center justify-between pb-2.5 border-b border-gray-800/90 mb-2.5 gap-2">
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm md:text-base font-bold text-gray-100 tracking-wide flex items-center gap-2">
                  <span>AI Troubleshooting Workspace</span>
                </h1>
                {selectedEquipment && (
                  <Badge variant="success" className="font-mono uppercase text-[10px] tracking-wider">
                    {selectedEquipment}
                  </Badge>
                )}
                {sessionId && (
                  <Badge variant="primary" className="font-medium text-[10px] px-2 py-0.5">
                    {selectedLanguage === 'Tamil'
                      ? 'தமிழ்'
                      : selectedLanguage === 'Hindi'
                      ? 'हिन्दी'
                      : 'English'}
                  </Badge>
                )}
              </div>
              <p className="text-[11px] text-gray-400 mt-0.5">
                Evidence-grounded fault diagnostics and safety-first operator guidance.
              </p>
            </div>

            {sessionId && (
              <Badge
                variant={currentAction === 'escalate' ? 'danger' : currentAction === 'diagnose' ? 'success' : 'primary'}
                className="uppercase tracking-wider font-mono text-[10px] px-2 py-0.5"
              >
                {currentAction === 'escalate' ? 'Escalated' : currentAction === 'diagnose' ? 'Diagnosed' : 'Investigating'}
              </Badge>
            )}
          </div>

          {/* Equipment & Language Selection Landing (when no session active) */}
          {!sessionId && (
            <div className="lg:flex-1 lg:min-h-0 lg:overflow-y-auto flex flex-col justify-center py-2 text-center space-y-4 max-w-2xl mx-auto w-full">
              {/* Compact Language Selector */}
              <div className="p-3 bg-[#11162a] border border-gray-800 rounded-lg space-y-2 shadow-inner">
                <div className="flex items-center justify-center gap-1.5 text-teal text-[11px] font-semibold uppercase tracking-wider font-mono">
                  <Languages className="w-3.5 h-3.5 text-teal" />
                  <span>Language / மொழி / भाषा</span>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {(
                    [
                      { code: 'English', label: 'English', sub: 'Standard' },
                      { code: 'Tamil', label: 'தமிழ்', sub: 'Tamil' },
                      { code: 'Hindi', label: 'हिन्दी', sub: 'Hindi' },
                    ] as const
                  ).map((lang) => {
                    const isSelected = selectedLanguage === lang.code;
                    return (
                      <button
                        key={lang.code}
                        type="button"
                        disabled={loading}
                        onClick={() => setSelectedLanguage(lang.code)}
                        className={`py-1.5 px-2 rounded-md border text-xs font-medium transition-all focus:outline-none focus:ring-1 focus:ring-teal/50 cursor-pointer ${
                          isSelected
                            ? 'bg-teal-500/15 border-teal text-teal font-bold shadow-xs'
                            : 'bg-[#161c33] border-gray-700/80 text-gray-300 hover:border-gray-600 hover:text-white'
                        }`}
                      >
                        <div className="text-xs font-semibold">{lang.label}</div>
                        <div className="text-[9px] text-gray-400 opacity-80">{lang.sub}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Equipment Selection Heading & Interactive Cards */}
              <div className="space-y-3">
                <div className="text-center">
                  <h2 className="text-base md:text-lg font-bold text-gray-100 tracking-wide">
                    What equipment are you troubleshooting?
                  </h2>
                  <p className="text-[11px] text-gray-400 mt-0.5">
                    Select equipment to start a guided diagnostic interview
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5 text-left">
                  {/* Air Compressor Card */}
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => handleStartSession('Air Compressor')}
                    className="flex flex-col p-4 rounded-xl bg-[#12172d] hover:bg-[#171e3b] border border-gray-800 hover:border-teal/60 text-gray-100 font-medium transition-all duration-150 shadow-md hover:shadow-lg hover:shadow-teal/5 group focus:outline-none focus:ring-2 focus:ring-teal/50 cursor-pointer transform hover:-translate-y-0.5"
                  >
                    <div className="flex items-center justify-between mb-2.5 w-full">
                      <div className="w-8 h-8 rounded-lg bg-teal-500/10 border border-teal-500/30 flex items-center justify-center text-teal group-hover:scale-105 group-hover:border-teal transition-transform">
                        <Cpu className="w-4 h-4" />
                      </div>
                      <span className="text-[9px] font-mono uppercase px-1.5 py-0.5 rounded bg-charcoal-900 text-gray-400 border border-gray-800">
                        Utility Air
                      </span>
                    </div>
                    <div className="text-sm font-bold text-gray-100 group-hover:text-teal transition-colors">
                      Air Compressor
                    </div>
                    <div className="text-[11px] text-gray-400 mt-1 leading-relaxed">
                      Compressed air systems.
                    </div>
                  </button>

                  {/* VRV Unit Card */}
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => handleStartSession('VRV Unit')}
                    className="flex flex-col p-4 rounded-xl bg-[#12172d] hover:bg-[#171e3b] border border-gray-800 hover:border-blue-400/60 text-gray-100 font-medium transition-all duration-150 shadow-md hover:shadow-lg hover:shadow-blue-500/5 group focus:outline-none focus:ring-2 focus:ring-blue-400/50 cursor-pointer transform hover:-translate-y-0.5"
                  >
                    <div className="flex items-center justify-between mb-2.5 w-full">
                      <div className="w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/30 flex items-center justify-center text-blue-400 group-hover:scale-105 group-hover:border-blue-400 transition-transform">
                        <ThermometerSnowflake className="w-4 h-4" />
                      </div>
                      <span className="text-[9px] font-mono uppercase px-1.5 py-0.5 rounded bg-charcoal-900 text-gray-400 border border-gray-800">
                        HVAC Cooling
                      </span>
                    </div>
                    <div className="text-sm font-bold text-gray-100 group-hover:text-blue-400 transition-colors">
                      VRV Unit
                    </div>
                    <div className="text-[11px] text-gray-400 mt-1 leading-relaxed">
                      Variable refrigerant HVAC systems.
                    </div>
                  </button>

                  {/* Chiller Card */}
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => handleStartSession('Chiller')}
                    className="flex flex-col p-4 rounded-xl bg-[#12172d] hover:bg-[#171e3b] border border-gray-800 hover:border-cyan-400/60 text-gray-100 font-medium transition-all duration-150 shadow-md hover:shadow-lg hover:shadow-cyan-500/5 group focus:outline-none focus:ring-2 focus:ring-cyan-400/50 cursor-pointer transform hover:-translate-y-0.5"
                  >
                    <div className="flex items-center justify-between mb-2.5 w-full">
                      <div className="w-8 h-8 rounded-lg bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400 group-hover:scale-105 group-hover:border-cyan-400 transition-transform">
                        <Snowflake className="w-4 h-4" />
                      </div>
                      <span className="text-[9px] font-mono uppercase px-1.5 py-0.5 rounded bg-charcoal-900 text-gray-400 border border-gray-800">
                        Chilled Water
                      </span>
                    </div>
                    <div className="text-sm font-bold text-gray-100 group-hover:text-cyan-400 transition-colors">
                      Chiller
                    </div>
                    <div className="text-[11px] text-gray-400 mt-1 leading-relaxed">
                      Chilled water cooling systems.
                    </div>
                  </button>
                </div>
              </div>

              {loading && (
                <div className="flex items-center justify-center gap-2 text-teal text-xs py-2 px-3 bg-[#11162a] rounded-lg border border-teal/20 mx-auto w-fit animate-pulse">
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-teal" />
                  <span>Initializing diagnostics workspace...</span>
                </div>
              )}
            </div>
          )}

          {/* Active Chat Conversation */}
          {sessionId && (
            <>
              <ChatWindow messages={messages} loading={loading} />

              {/* Loading / Analyzing Indicator */}
              {loading && (
                <div className="flex-shrink-0 flex items-center gap-2 text-teal text-xs py-1.5 px-3 bg-[#11162a] rounded-lg border border-teal/20 mt-2 animate-pulse">
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-teal" />
                  <span>AI assistant is evaluating symptoms and manufacturer documentation...</span>
                </div>
              )}

              {/* Quick Actions & Message Input */}
              <div className="flex-shrink-0 mt-2.5 space-y-2">
                {/* Session controls and quick actions */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {!isSafetyLocked && (
                      <button
                        type="button"
                        disabled={loading}
                        onClick={() => handleSend("I don't know")}
                        className="flex items-center gap-1.5 px-3 py-1 text-xs font-medium rounded-md bg-[#131728] text-teal border border-teal/30 hover:border-teal hover:bg-[#1a2138] disabled:opacity-50 transition cursor-pointer shadow-xs"
                        title="Skip this question if information is unavailable"
                      >
                        <HelpCircle className="w-3.5 h-3.5" />
                        <span>I don't know</span>
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={loading}
                      onClick={handleResetSession}
                      className="flex items-center gap-1.5 px-3 py-1 text-xs font-medium rounded-md bg-[#131728] text-gray-300 border border-gray-700 hover:border-gray-500 hover:bg-[#1a2138] disabled:opacity-50 transition cursor-pointer shadow-xs"
                      title="Start a fresh troubleshooting session"
                    >
                      <RotateCcw className="w-3.5 h-3.5 text-teal" />
                      <span>Start Another Session</span>
                    </button>
                  </div>

                  <span className="text-[11px] text-gray-400">
                    {currentAction === 'diagnose'
                      ? 'Diagnosis displayed. You can provide new symptoms or ask questions.'
                      : isSafetyLocked
                      ? 'Session locked due to safety escalation.'
                      : 'Answer one question at a time or use quick actions'}
                  </span>
                </div>

                {/* Completed Escalation Lock Notice vs Active Input */}
                {isSafetyLocked ? (
                  <div className="p-3 bg-red-950/40 border border-red-700/50 rounded-lg flex items-center justify-between text-xs text-red-200">
                    <span>
                      Troubleshooting workflow reached a terminal{' '}
                      <strong className="text-red-400 uppercase font-mono">safety escalation</strong>. Chat input is locked.
                    </span>
                    <button
                      onClick={handleResetSession}
                      className="px-3 py-1.5 bg-teal hover:bg-teal-600 text-gray-950 font-bold rounded-md transition cursor-pointer text-xs"
                    >
                      Start Another Session
                    </button>
                  </div>
                ) : (
                  <MessageInput onMessageSent={(text) => handleSend(text)} disabled={loading} />
                )}
              </div>
            </>
          )}
        </div>

        {/* Right Column: Live Context Dossier Panel (Span 4 of 12) */}
        <div className="lg:col-span-4 flex flex-col gap-3 lg:h-full lg:min-h-0">
          <ContextPanel
            equipmentType={selectedEquipment}
            collectedInfo={collectedInfo}
            sessionId={sessionId}
          />

          {/* Compact Operator Guidance Box */}
          <div className="flex-shrink-0 p-3 bg-[#0d1222] border border-gray-800/90 rounded-xl text-xs text-gray-300 space-y-1.5 shadow-lg">
            <h3 className="font-bold text-gray-200 uppercase tracking-wider text-[10px] font-mono flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-teal"></span>
              Operator Guidance
            </h3>
            <ul className="space-y-1.5 list-disc list-inside text-gray-400 text-[11px] leading-relaxed">
              <li>Enter exact model numbers from the nameplate when available.</li>
              <li>Provide error codes exactly as displayed on the controller.</li>
              <li>If unsure of any answer, click <strong className="text-teal font-medium">"I don't know"</strong> to proceed.</li>
              <li>High-risk situations trigger automatic technician escalation.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AITroubleshooting;
