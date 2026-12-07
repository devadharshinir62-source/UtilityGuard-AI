import React, { useState } from 'react';
import type { ChangeEvent, KeyboardEvent } from 'react';
import { Send, Paperclip } from 'lucide-react';
import { ImagePreview } from './ImagePreview';

interface MessageInputProps {
  onMessageSent: (msg: string, imageBase64?: string) => void;
  disabled?: boolean;
}

export const MessageInput: React.FC<MessageInputProps> = ({ onMessageSent, disabled = false }) => {
  const [text, setText] = useState('');
  const [image, setImage] = useState<string | null>(null);
  const [error, setError] = useState<string>('');

  const handleFile = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!['image/png', 'image/jpeg', 'image/jpg'].includes(file.type)) {
      setError('Invalid file type. Only PNG/JPG/JPEG allowed.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError('File exceeds 5 MB size limit.');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setImage(reader.result as string);
      setError('');
    };
    reader.readAsDataURL(file);
  };

  const send = () => {
    if (disabled) return;
    if (!text.trim() && !image) return;
    onMessageSent(text, image ?? undefined);
    setText('');
    setImage(null);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="bg-[#0e1324] border border-gray-800 rounded-xl p-2 md:p-2.5 focus-within:border-teal/60 focus-within:ring-1 focus-within:ring-teal/40 transition-all shadow-inner">
      {error && <p className="text-red-400 text-xs px-2 mb-1.5 font-medium">{error}</p>}
      {image && <div className="p-1.5"><ImagePreview src={image} onRemove={() => setImage(null)} /></div>}

      <textarea
        className="w-full px-2.5 py-1.5 bg-transparent text-gray-100 placeholder-gray-500 rounded-md resize-none text-xs md:text-sm focus:outline-none disabled:opacity-50"
        rows={2}
        placeholder="Type observed symptoms, controller messages, or operational questions... (Press Enter to send)"
        value={text}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
      />

      <div className="flex items-center justify-between pt-1.5 border-t border-gray-800/80 px-1 mt-1">
        <label className={`flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-200 transition px-2 py-1 rounded cursor-pointer hover:bg-charcoal-800 ${disabled ? 'opacity-50 pointer-events-none' : ''}`}>
          <input type="file" className="hidden" accept="image/png, image/jpeg, image/jpg" onChange={handleFile} disabled={disabled} />
          <Paperclip className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Attach Plate/Log Image</span>
        </label>

        <button
          className="flex items-center gap-1.5 px-4 py-1.5 bg-teal hover:bg-teal-600 disabled:bg-gray-800 disabled:text-gray-500 text-gray-950 font-bold rounded-lg text-xs transition shadow-sm cursor-pointer disabled:cursor-not-allowed"
          onClick={send}
          disabled={disabled || (!text.trim() && !image)}
        >
          <span>Send</span>
          <Send className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};
