import React, { useState } from 'react';
import {
  RotateCcw,
  ShieldAlert,
  HelpCircle,
  Cpu,
  ThermometerSnowflake,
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
    <div className="space-y-4">
      {/* Top Banner: Industrial Safety Notice */}
      <div className="bg-red-950/80 border border-red-700/50 rounded-lg p-3 text-red-200 text-xs flex items-center justify-between shadow-md">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-red-400 flex-shrink-0" />
          <span>
            <strong>DICV Safety Protocol:</strong> Maintenance personnel must follow standard operating safety rules. Never open energized 400V electrical enclosures or breach pressurized circuits without proper Lockout/Tagout (LOTO).
          </span>
        </div>
        {sessionId && (
          <button
            onClick={handleResetSession}
            disabled={loading}
            className="flex items-center gap-1.5 px-2.5 py-1 text-xs bg-charcoal-800 hover:bg-charcoal-700 text-gray-200 rounded border border-gray-700 transition"
            title="Start a new troubleshooting session"
          >
            <RotateCcw className="w-3.5 h-3.5 text-teal" />
            <span>New Session</span>
          </button>
        )}
      </div>

      {/* Error Alert if a request failed */}
      {error && (
        <div className="bg-yellow-950/90 border border-yellow-600/70 text-yellow-200 p-3 rounded-lg text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-yellow-400 flex-shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-xs text-yellow-400 hover:text-yellow-200 underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main Grid: Left Chat Interface + Right Diagnostic Dossier */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Left Column: Chat Area (Span 2) */}
        <div className="lg:col-span-2 flex flex-col bg-charcoal-800/90 border border-gray-700/60 rounded-xl p-4 shadow-xl">
          {/* Header Bar */}
          <div className="flex items-center justify-between pb-3 border-b border-gray-700/60 mb-3">
            <div>
              <h1 className="text-base font-semibold text-teal tracking-wide flex items-center gap-2">
                <span>AI Troubleshooting Assistant</span>
                {selectedEquipment && (
                  <Badge variant="success">{selectedEquipment}</Badge>
                )}
                {sessionId && (
                  <Badge variant="primary">
                    {selectedLanguage === 'Tamil'
                      ? 'தமிழ்'
                      : selectedLanguage === 'Hindi'
                      ? 'हिन्दी'
                      : 'English'}
                  </Badge>
                )}
              </h1>
              <p className="text-xs text-gray-400 mt-0.5">
                Dynamic, evidence-grounded fault diagnosis for utility plant operations.
              </p>
            </div>
            {sessionId && (
              <Badge variant={currentAction === 'escalate' ? 'danger' : currentAction === 'diagnose' ? 'success' : 'primary'}>
                {currentAction === 'escalate' ? 'Escalated' : currentAction === 'diagnose' ? 'Diagnosed' : 'Gathering Data'}
              </Badge>
            )}
          </div>

          {/* Equipment & Language Selection Landing (when no session active) */}
          {!sessionId && (
            <div className="my-auto py-8 text-center space-y-6">
              {/* Language Selection Step */}
              <div className="max-w-md mx-auto p-4 bg-charcoal-900/80 border border-gray-700/60 rounded-xl space-y-3">
                <div className="flex items-center justify-center gap-2 text-teal text-sm font-semibold">
                  <Languages className="w-4 h-4" />
                  <span>Preferred Language / விருப்பமான மொழி / पसंदीदा भाषा</span>
                </div>
                <div className="text-gray-300 text-xs">
                  Select your preferred language for the troubleshooting conversation:
                </div>
                <div className="grid grid-cols-3 gap-2 pt-1">
                  {(
                    [
                      { code: 'English', label: 'English', sub: 'English' },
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
                        className={`py-2 px-3 rounded-lg border text-xs font-medium transition-all ${
                          isSelected
                            ? 'bg-teal-600/20 border-teal text-teal shadow-md shadow-teal/10 font-bold'
                            : 'bg-charcoal-800 border-gray-700 text-gray-300 hover:border-gray-500 hover:text-white'
                        }`}
                      >
                        <div className="text-sm">{lang.label}</div>
                        <div className="text-[10px] opacity-75">{lang.sub}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Equipment Selection */}
              <div className="space-y-3">
                <div className="text-gray-300 text-sm font-medium">
                  Select equipment to start an interactive troubleshooting session:
                </div>
                <div className="flex flex-wrap justify-center gap-4">
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => handleStartSession('Air Compressor')}
                    className="flex items-center gap-3 px-6 py-4 rounded-xl bg-navy hover:bg-navy-800 border border-teal/40 hover:border-teal text-gray-100 font-medium transition-all shadow-lg hover:shadow-teal/20 group"
                  >
                    <div className="w-10 h-10 rounded-lg bg-teal/10 border border-teal/30 flex items-center justify-center text-teal group-hover:scale-110 transition-transform">
                      <Cpu className="w-5 h-5" />
                    </div>
                    <div className="text-left">
                      <div className="text-sm font-semibold text-teal">Air Compressor</div>
                      <div className="text-[11px] text-gray-400">Utility Air & Screw Compressors</div>
                    </div>
                  </button>

                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => handleStartSession('VRV Unit')}
                    className="flex items-center gap-3 px-6 py-4 rounded-xl bg-navy hover:bg-navy-800 border border-blue-500/40 hover:border-blue-400 text-gray-100 font-medium transition-all shadow-lg hover:shadow-blue-500/20 group"
                  >
                    <div className="w-10 h-10 rounded-lg bg-blue-500/10 border border-blue-500/30 flex items-center justify-center text-blue-400 group-hover:scale-110 transition-transform">
                      <ThermometerSnowflake className="w-5 h-5" />
                    </div>
                    <div className="text-left">
                      <div className="text-sm font-semibold text-blue-400">VRV Unit</div>
                      <div className="text-[11px] text-gray-400">Variable Refrigerant HVAC Systems</div>
                    </div>
                  </button>
                </div>
              </div>

              {loading && (
                <div className="flex items-center justify-center gap-2 text-teal text-xs pt-4">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Initializing troubleshooting session...</span>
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
                <div className="flex items-center gap-2 text-teal text-xs p-2.5 bg-charcoal-900/60 rounded border border-teal/20 mt-2 animate-pulse">
                  <Loader2 className="w-4 h-4 animate-spin text-teal" />
                  <span>AI assistant is analyzing symptoms and technical documentation...</span>
                </div>
              )}

              {/* Quick Actions & Message Input */}
              <div className="mt-3 space-y-3">
                {/* Session controls and quick actions */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {!isSafetyLocked && (
                      <button
                        type="button"
                        disabled={loading}
                        onClick={() => handleSend("I don't know")}
                        className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-full bg-charcoal-900 text-teal border border-teal/40 hover:border-teal hover:bg-charcoal-700 disabled:opacity-50 transition shadow-sm"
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
                      className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-full bg-charcoal-900 text-gray-200 border border-gray-700 hover:border-teal hover:bg-charcoal-700 disabled:opacity-50 transition shadow-sm"
                      title="Start a fresh troubleshooting session"
                    >
                      <RotateCcw className="w-3.5 h-3.5 text-teal" />
                      <span>Start Another Session</span>
                    </button>
                  </div>

                  <span className="text-[11px] text-gray-400">
                    {currentAction === 'diagnose'
                      ? 'Diagnosis displayed. You can provide new symptoms, ask questions, or start a new session.'
                      : isSafetyLocked
                      ? 'Session locked due to safety escalation.'
                      : 'Answer questions, provide new symptoms, or use quick actions'}
                  </span>
                </div>

                {/* Completed Escalation Lock Notice vs Active Input */}
                {isSafetyLocked ? (
                  <div className="p-3 bg-red-950/40 border border-red-700/50 rounded-lg flex items-center justify-between text-xs text-red-200">
                    <span>
                      Troubleshooting workflow reached a terminal{' '}
                      <strong className="text-red-400 uppercase">safety escalation</strong>. Chat input is locked.
                    </span>
                    <button
                      onClick={handleResetSession}
                      className="px-3 py-1.5 bg-teal-600 hover:bg-teal-500 text-gray-100 font-medium rounded transition"
                    >
                      Start Another Session
                    </button>
                  </div>
                ) : (
                  <MessageInput onMessageSent={(text) => handleSend(text)} />
                )}
              </div>
            </>
          )}
        </div>

        {/* Right Column: Live Context Dossier Panel (Span 1) */}
        <div className="lg:col-span-1 space-y-4">
          <ContextPanel
            equipmentType={selectedEquipment}
            collectedInfo={collectedInfo}
            sessionId={sessionId}
          />

          {/* Quick Helper Box */}
          <div className="p-4 bg-charcoal-800 border border-gray-700/60 rounded-lg text-xs text-gray-300 space-y-2">
            <h3 className="font-semibold text-gray-100 uppercase tracking-wider text-[11px]">
              Operator Guidance
            </h3>
            <ul className="space-y-1.5 list-disc list-inside text-gray-400">
              <li>Enter exact model numbers from the nameplate when available.</li>
              <li>Provide error codes exactly as displayed on the controller.</li>
              <li>If unsure of any answer, click <strong className="text-teal">"I don't know"</strong> to proceed.</li>
              <li>High-risk situations trigger automatic technician escalation.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AITroubleshooting;
