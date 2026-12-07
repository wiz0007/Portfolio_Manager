import React from 'react';
import { formatExactTimestamp, formatRelativeActivity } from '../utils/formatActivity';

interface UserActivityDisplayProps {
  timestamp: string | null | undefined;
  neverLabel?: string;
  prefix?: string;
  showExactInline?: boolean;
}

export const UserActivityDisplay: React.FC<UserActivityDisplayProps> = ({
  timestamp,
  neverLabel = 'Never active',
  prefix = 'Active ',
  showExactInline = false,
}) => {
  const relative = formatRelativeActivity(timestamp, { neverLabel, prefix });
  const exact = formatExactTimestamp(timestamp);

  return (
    <div title={exact} className="inline-flex flex-col">
      <span className={timestamp ? 'text-theme-text text-xs font-medium' : 'text-theme-text-muted text-xs'}>
        {relative}
      </span>
      {showExactInline && timestamp && (
        <span className="text-[11px] text-theme-text-muted mt-0.5">{exact}</span>
      )}
    </div>
  );
};
