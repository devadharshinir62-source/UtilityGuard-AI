import React from 'react';
import classNames from 'classnames';

type BadgeProps = {
  children: React.ReactNode;
  variant?: 'primary' | 'secondary' | 'success' | 'warning' | 'danger' | 'info';
  className?: string;
};

export const Badge: React.FC<BadgeProps> = ({ children, variant = 'primary', className = '' }) => {
  const base = 'px-2 py-1 rounded text-xs font-medium';
  const variantClasses = {
    primary: 'bg-gray-700 text-gray-200',
    secondary: 'bg-gray-600 text-gray-100',
    success: 'bg-teal-600 text-gray-100',
    warning: 'bg-yellow-600 text-gray-100',
    danger: 'bg-red-600 text-gray-100',
    info: 'bg-gray-500 text-gray-100',
  }[variant];
  return <span className={classNames(base, variantClasses, className)}>{children}</span>;
};
