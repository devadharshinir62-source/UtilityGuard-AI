import React, { useState } from 'react';
import type { ChangeEvent, KeyboardEvent } from 'react';
import { ImagePreview } from './ImagePreview';

interface MessageInputProps {
  onMessageSent: (msg: string, imageBase64?: string) => void;
}

export const MessageInput: React.FC<MessageInputProps> = ({ onMessageSent }) => {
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
      setError('File exceeds 5 MB size limit.');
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
    <div className="mt-4">
      {error && <p className="text-red-400 text-sm mb-2">{error}</p>}
      {image && <ImagePreview src={image} onRemove={() => setImage(null)} />}
      <textarea
        className="w-full p-2 bg-charcoal text-gray-100 rounded-md resize-none"
        rows={2}
        placeholder="Type your message..."
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
      />
      <div className="flex items-center justify-between mt-2">
        <label className="flex items-center gap-2 cursor-pointer">
          <input type="file" className="hidden" accept="image/png, image/jpeg, image/jpg" onChange={handleFile} />
          <span className="text-gray-300 hover:text-white">📎 Attach image</span>
        </label>
        <button
          className="px-4 py-2 bg-teal-600 text-gray-100 rounded hover:bg-teal-500 transition"
          onClick={send}
        >
          Send
        </button>
      </div>
    </div>
  );
};
