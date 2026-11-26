import React, { useEffect, useState } from 'react';
import { useDiagnosis } from '../../context/DiagnosisContext';
import { runVerification, escalateFault, resetDiagnosis } from '../../services/api';
import { Badge } from '../UI/Badge';
import { Modal } from '../UI/Modal';

export const DiagnosisPanel: React.FC = () => {
  const { state, setState } = useDiagnosis();
  const [showEscalateModal, setShowEscalateModal] = useState(false);
  const [verificationInProgress, setVerificationInProgress] = useState(false);

  const handleRunVerification = async () => {
    setVerificationInProgress(true);
    const result = await runVerification();
    setState((prev) => ({
      ...prev,
      status: result.verificationStatus,
      possibleCauses: result.possibleCauses,
    }));
    setVerificationInProgress(false);
  };

  const handleEscalate = async () => {
    const res = await escalateFault();
    if (res.success) {
      setState((prev) => ({ ...prev, status: 'Escalated' }));
    }
    setShowEscalateModal(false);
  };

  // Reset when component mounts (new session)
  useEffect(() => {
    resetDiagnosis();
    setState({ status: 'Information Gathering' });
  }, [setState]);

  return (
    <div className="p-4 bg-charcoal-800 rounded-md">
      <h2 className="text-lg font-semibold text-teal mb-2">Diagnosis Panel</h2>
      <div className="mb-2">
        <span className="font-medium">Status:</span>{' '}
        <Badge variant={
          state.status === 'Information Gathering' ? 'primary'
          : state.status === 'Verification Pending' ? 'warning'
          : state.status === 'Mock Verification Completed' ? 'success'
          : 'danger'
        }>{state.status}</Badge>
      </div>

      {state.possibleCauses && (
        <div className="mb-2">
          <span className="font-medium">Possible Causes:</span>
          <ul className="list-disc list-inside text-gray-200">
            {state.possibleCauses.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </div>
      )}

      {state.status === 'Information Gathering' && (
        <p className="text-gray-300 mb-2">Provide the required information. The assistant will ask one question at a time.</p>
      )}

      {state.status === 'Information Gathering' && (
        <button
          className="px-4 py-2 bg-teal-600 text-gray-100 rounded disabled:opacity-50"
          disabled
        >
          Run Verification (disabled until info collected)
        </button>
      )}

      {state.status === 'Verification Pending' && (
        <button
          className="px-4 py-2 bg-teal-600 text-gray-100 rounded hover:bg-teal-500 transition"
          onClick={handleRunVerification}
          disabled={verificationInProgress}
        >
          {verificationInProgress ? 'Verifying…' : 'Run Verification'}
        </button>
      )}

      {state.status === 'Mock Verification Completed' && (
        <>
          <p className="text-gray-300 mb-2">[Mock AI] Verification completed. Review possible causes above.</p>
          <button
            className="px-4 py-2 bg-red-600 text-gray-100 rounded hover:bg-red-500 transition"
            onClick={() => setShowEscalateModal(true)}
          >
            Escalate to Technician
          </button>
        </>
      )}

      <Modal
        isOpen={showEscalateModal}
        onClose={() => setShowEscalateModal(false)}
        title="Confirm Escalation"
      >
        <p className="mb-4 text-gray-200">
          <strong>Safety Warning:</strong> Do not open electrical panels, handle pressurized components, or work on refrigerant systems. These activities must only be performed by qualified technicians following approved safety procedures.
        </p>
        <p className="mb-4 text-gray-200">
          <strong>Note:</strong> Possible causes are preliminary suggestions, not confirmed equipment faults. Consult approved technical documentation and qualified maintenance personnel.
        </p>
        <div className="flex justify-end space-x-2">
          <button
            className="px-4 py-2 bg-gray-600 text-gray-100 rounded hover:bg-gray-500"
            onClick={() => setShowEscalateModal(false)}
          >
            Cancel
          </button>
          <button
            className="px-4 py-2 bg-red-600 text-gray-100 rounded hover:bg-red-500"
            onClick={handleEscalate}
          >
            Confirm Escalation
          </button>
        </div>
      </Modal>
    </div>
  );
};
