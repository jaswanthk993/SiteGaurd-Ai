import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, ShieldCheck, Upload } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { EvidenceItem } from '@/types';
import { AuthImage, Button, Card, EmptyState, ErrorBanner, LoadingState, Modal, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

export const EvidencePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [preview, setPreview] = useState<EvidenceItem | null>(null);
  const [uploadErr, setUploadErr] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const { data: items = [], isLoading, error, refetch } = useQuery({
    queryKey: ['evidence'],
    queryFn: () => apiRequest<EvidenceItem[]>('/evidence'),
  });

  const handleQuickUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadErr(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('purpose', 'inspection_original');
      await apiRequest('/evidence/upload', { method: 'POST', body: fd });
      setToast(`Uploaded '${file.name}' securely with SHA-256 provenance.`);
      await qc.invalidateQueries({ queryKey: ['evidence'] });
    } catch (err) {
      setUploadErr((err as Error).message);
    }
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Evidence Management Center</h1>
          <p className="text-xs text-slate-500">Immutable local storage with SHA-256 provenance, magic-byte validation, and OpenCV quality telemetry.</p>
        </div>
        {hasPermission('evidence:write') && (
          <label className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-navy-800 hover:bg-navy-900 text-white text-xs font-medium cursor-pointer">
            <Upload className="w-4 h-4" />
            <span>Upload Evidence</span>
            <input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" onChange={handleQuickUpload} className="hidden" />
          </label>
        )}
      </div>

      {uploadErr && <ErrorBanner message={uploadErr} />}
      <ToastSuccess message={toast} />

      {items.length === 0 ? (
        <EmptyState title="No evidence files stored" description="Upload JPG, PNG, WEBP, or PDF files during inspections or corrective-action verification." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((ev) => (
            <Card key={ev.id}>
              <AuthImage evidenceId={ev.id} mimeType={ev.mime_type} alt={ev.original_filename} className="w-full h-40 object-contain bg-slate-100 rounded border border-slate-200 mb-3" />
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-navy-900">{ev.evidence_code}</span>
                <StatusBadge status={String(ev.quality_metrics?.quality_grade || 'stored')} />
              </div>
              <div className="text-xs font-medium text-slate-800 truncate mt-1">{ev.original_filename}</div>
              <div className="text-[11px] text-slate-500 mt-1 space-y-0.5">
                <div>Purpose: {ev.purpose.replace(/_/g, ' ')}</div>
                <div>Size: {(ev.file_size_bytes / 1024).toFixed(1)} KB • {ev.width_px ? `${ev.width_px}x${ev.height_px}px` : ev.mime_type}</div>
                <div className="font-mono truncate" title={ev.sha256_hash}>SHA-256: {ev.sha256_hash.slice(0, 18)}...</div>
              </div>
              <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100">
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700 font-medium">
                  <ShieldCheck className="w-3.5 h-3.5" /> Immutable Original
                </span>
                <Button size="sm" variant="secondary" onClick={() => setPreview(ev)}>
                  <Eye className="w-3.5 h-3.5" /> Inspect
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={Boolean(preview)} title={`Evidence Provenance — ${preview?.evidence_code}`} onClose={() => setPreview(null)}>
        {preview && (
          <div className="space-y-3 text-xs">
            <AuthImage evidenceId={preview.id} mimeType={preview.mime_type} alt={preview.original_filename} className="w-full max-h-72 object-contain bg-slate-100 rounded border" />
            <div className="bg-slate-50 p-3 rounded border space-y-1">
              <div><strong>Filename:</strong> {preview.original_filename}</div>
              <div><strong>SHA-256 Hash:</strong> <span className="font-mono break-all">{preview.sha256_hash}</span></div>
              <div><strong>Provenance:</strong> {preview.provenance_notes}</div>
              <div><strong>Quality Telemetry:</strong> <pre className="mt-1 text-[11px] bg-white p-2 rounded border overflow-x-auto">{JSON.stringify(preview.quality_metrics, null, 2)}</pre></div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
