import React, { useEffect, useRef } from 'react';
import { ChatBubble, type ChatMessage } from './ChatBubble';

interface ChatWindowProps {
  messages: ChatMessage[];
  loading?: boolean;
}

export const ChatWindow: React.FC<ChatWindowProps> = ({ messages, loading }) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-charcoal-900/90 border border-gray-800 rounded-lg min-h-[360px] max-h-[580px] shadow-inner">
      {messages.length === 0 ? (
        <div className="flex flex-col items-center justify-center h-full text-center text-gray-400 py-12">
          <p className="text-sm">No active troubleshooting session.</p>
          <p className="text-xs text-gray-500 mt-1">Select an equipment type above to begin.</p>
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
      <div ref={bottomRef} />
    </div>
  );
};
