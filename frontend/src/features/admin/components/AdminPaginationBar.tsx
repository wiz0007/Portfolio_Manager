import React from 'react';
import { Button } from '@/shared/ui/Button';

interface AdminPaginationBarProps {
  currentPage: number;
  totalPages: number;
  totalCount: number;
  itemLabel: string;
  hasPrevious: boolean;
  hasNext: boolean;
  onPageChange: (nextPage: number) => void;
}

export const AdminPaginationBar: React.FC<AdminPaginationBarProps> = ({
  currentPage,
  totalPages,
  totalCount,
  itemLabel,
  hasPrevious,
  hasNext,
  onPageChange,
}) => {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs text-theme-text-muted">
      <div>
        Showing page <span className="font-semibold text-theme-text">{currentPage}</span> of{' '}
        <span className="font-semibold text-theme-text">{totalPages}</span> ({totalCount} total {itemLabel})
      </div>
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={!hasPrevious || currentPage <= 1}
          onClick={() => onPageChange(Math.max(currentPage - 1, 1))}
        >
          Previous
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={!hasNext || currentPage >= totalPages}
          onClick={() => onPageChange(currentPage + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
};
