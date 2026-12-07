import React from 'react';

interface UserStatusBadgeProps {
  isActive: boolean;
}

export const UserStatusBadge: React.FC<UserStatusBadgeProps> = ({ isActive }) => {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium ${
        isActive
          ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
          : 'bg-rose-500/10 text-rose-500 border border-rose-500/20'
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${isActive ? 'bg-emerald-500' : 'bg-rose-500'}`} />
      {isActive ? 'Active' : 'Inactive'}
    </span>
  );
};
