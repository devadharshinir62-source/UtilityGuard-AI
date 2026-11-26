import React from 'react';
import classNames from 'classnames';

type ButtonProps = {
  children: React.ReactNode;
  onClick?: () => void;
  type?: 'button' | 'submit' | 'reset';
  disabled?: boolean;
  variant?: 'primary' | 'secondary';
  className?: string;
};

export const Button: React.FC<ButtonProps> = ({
  children,
  onClick,
  type = 'button',
  disabled = false,
  variant = 'primary',
  className = '',
}) => {
  const baseClasses = 'px-4 py-2 rounded-md font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2';
  const variantClasses = variant === 'primary'
    ? 'bg-teal text-gray-900 hover:bg-teal-600 focus:ring-teal-300'
    : 'bg-gray-700 text-gray-200 hover:bg-gray-600 focus:ring-gray-400';
  const disabledClasses = disabled ? 'opacity-50 cursor-not-allowed' : '';
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={classNames(baseClasses, variantClasses, disabledClasses, className)}
    >
      {children}
    </button>
  );
};
