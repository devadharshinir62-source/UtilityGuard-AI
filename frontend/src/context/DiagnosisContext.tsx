import { createContext, useContext, useState } from 'react';
import type { ReactNode } from 'react';
import type { DiagnosisState } from '../types/chat';

interface DiagnosisContextProps {
  state: DiagnosisState;
  setState: React.Dispatch<React.SetStateAction<DiagnosisState>>;
}

const DiagnosisContext = createContext<DiagnosisContextProps | undefined>(undefined);

export const DiagnosisProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [state, setState] = useState<DiagnosisState>({ status: 'Information Gathering' });
  return (
    <DiagnosisContext.Provider value={{ state, setState }}>
      {children}
    </DiagnosisContext.Provider>
  );
};

export const useDiagnosis = () => {
  const ctx = useContext(DiagnosisContext);
  if (!ctx) throw new Error('useDiagnosis must be used within a DiagnosisProvider');
  return ctx;
};
