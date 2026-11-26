import React from 'react';

interface ImagePreviewProps {
  src: string;
  alt?: string;
  onRemove?: () => void;
}

export const ImagePreview: React.FC<ImagePreviewProps> = ({ src, alt = 'Uploaded image', onRemove }) => (
  <div className="relative inline-block m-2 border border-gray-600 rounded">
    <img src={src} alt={alt} className="max-w-xs max-h-48 object-contain rounded" />
    {onRemove && (
      <button
        onClick={onRemove}
        className="absolute top-0 right-0 bg-red-600 text-white rounded-full p-1 hover:bg-red-700 transition-colors"
        aria-label="Remove image"
      >
        ×
      </button>
    )}
  </div>
);
