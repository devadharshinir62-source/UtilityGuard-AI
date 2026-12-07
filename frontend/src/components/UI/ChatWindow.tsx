import React, { useEffect, useRef } from 'react';
import { ChatBubble, type ChatMessage } from './ChatBubble';
import { Bot } from 'lucide-react';

interface ChatWindowProps {
  messages: ChatMessage[];
  loading?: boolean;
}

export const ChatWindow: React.FC<ChatWindowProps> = ({ messages, loading }) => {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (el) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    }
  }, [messages, loading]);

  return (
    <div
      ref={containerRef}
      className="flex-1 min-h-[260px] max-h-[58vh] lg:min-h-0 lg:max-h-none overflow-y-auto p-3.5 md:p-4 space-y-3.5 bg-[#0a0e1c] border border-gray-800/90 rounded-xl shadow-inner"
    >
      {messages.length === 0 ? (
        <div className="flex flex-col items-center justify-center h-full text-center text-gray-400 py-12 space-y-3">
          <div className="w-12 h-12 rounded-xl bg-charcoal-800 border border-gray-700/60 flex items-center justify-center text-gray-400">
            <Bot className="w-6 h-6 text-teal" />
          </div>
          <div>
            <p className="text-sm font-medium text-gray-200">Industrial Diagnostic Channel Ready</p>
            <p className="text-xs text-gray-400 mt-1">Select machinery and language to start data gathering.</p>
          </div>
        </div>
      ) : (
        messages.map((msg, idx) => (
          <ChatBubble
            key={msg.id || idx}
            sender={msg.sender}
            content={msg.content}
            response={msg.response}
          />
        ))
      )}
    </div>
  );
};
