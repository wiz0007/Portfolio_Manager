import React from 'react';
import { AiComingSoonModal } from './AiComingSoonModal';

interface AiAssistantModalProps {
  isOpen: boolean;
  onClose: () => void;
  portfolioId: string;
  portfolioName?: string;
  investmentId?: string;
  investmentName?: string;
  as_of_date?: string;
}

export const AiAssistantModal: React.FC<AiAssistantModalProps> = ({
  isOpen,
  onClose,
}) => {
  if (!isOpen) return null;

  // G29: Fail-closed AI suspension (Sprint 9 deferred) without redundant network queries
  return <AiComingSoonModal isOpen={isOpen} onClose={onClose} />;
};
