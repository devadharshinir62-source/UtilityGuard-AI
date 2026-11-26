import React from 'react';
import classNames from 'classnames';

interface ToggleSwitchProps {
  checked: boolean;
  onChange: () => void;
  label?: string;
}

export const ToggleSwitch: React.FC<ToggleSwitchProps> = ({ checked, onChange, label }) => (
  <label className="flex items-center space-x-2 cursor-pointer">
    <div
      className={classNames(
        'relative inline-flex flex-shrink-0 h-5 w-9 border-2 border-transparent rounded-full transition-colors duration-200 ease-in-out',
        checked ? 'bg-teal-600' : 'bg-gray-600'
      )}
      onClick={onChange}
    >
      <span
        aria-hidden="true"
        className={classNames(
          'pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow transform ring-0 transition ease-in-out duration-200',
          checked ? 'translate-x-4' : 'translate-x-0'
        )}
      />
    </div>
    {label && <span className="text-sm text-gray-200">{label}</span>}
  </label>
);
