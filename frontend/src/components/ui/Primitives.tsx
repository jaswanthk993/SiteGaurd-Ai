import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, FileText, Info, Loader2, X } from 'lucide-react';
import { fetchAuthorizedBlob } from '@/services/api';

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ children, className = '', title, subtitle, action }) => (
  <div className={`bg-white border border-slate-200 rounded-lg shadow-sm ${className}`}>
    {(title || action) && (
      <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between gap-3">
        <div>
          {title && <h3 className="text-sm font-semibold text-slate-900">{title}</h3>}
          {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
    )}
    <div className="p-5">{children}</div>
  </div>
);

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const norm = (status || '').toLowerCase();
  let styles = 'bg-slate-100 text-slate-700 border-slate-200';
  if (['verified', 'closed_verified', 'confirmed', 'completed', 'active', 'good', 'allowed_success'].includes(norm)) {
    styles = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (['critical', 'rejected', 'overdue', 'failed', 'closure_rejected', 'verification_rejected', 'denied_unauthorized'].includes(norm)) {
    styles = 'bg-red-50 text-red-700 border-red-200';
  } else if (['high', 'awaiting_human_approval', 'awaiting_verification', 'pending_review', 'inconclusive', 'needs_clarification'].includes(norm)) {
    styles = 'bg-amber-50 text-amber-800 border-amber-200';
  } else if (['moderate', 'assigned', 'in_progress', 'proposed', 'submitted', 'analyzed', 'potential_concern', 'running'].includes(norm)) {
    styles = 'bg-blue-50 text-blue-700 border-blue-200';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border capitalize ${styles}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};

export const DemoBadge: React.FC<{ isDemo?: boolean }> = ({ isDemo }) => {
  if (!isDemo) return null;
  return (
    <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-semibold rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
      SYNTHETIC DEMO
    </span>
  );
};

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
    size?: 'sm' | 'md';
  }
> = ({ variant = 'primary', size = 'md', className = '', children, ...props }) => {
  const variants = {
    primary: 'bg-navy-800 hover:bg-navy-900 text-white border border-transparent',
    secondary: 'bg-white hover:bg-slate-50 text-slate-700 border border-slate-300',
    danger: 'bg-red-600 hover:bg-red-700 text-white border border-transparent',
    ghost: 'bg-transparent hover:bg-slate-100 text-slate-600 border border-transparent',
  };
  const sizes = {
    sm: 'px-2.5 py-1.5 text-xs',
    md: 'px-3.5 py-2 text-sm',
  };
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-1.5 font-medium rounded-md transition disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
    >
      {children}
    </button>
  );
};

export const LoadingState: React.FC<{ label?: string }> = ({ label = 'Loading safety operations data...' }) => (
  <div className="flex flex-col items-center justify-center py-12 text-slate-500 gap-2">
    <Loader2 className="w-6 h-6 animate-spin text-navy-700" />
    <span className="text-sm">{label}</span>
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="bg-red-50 border border-red-200 text-red-800 rounded-lg p-4 flex items-center justify-between gap-3">
    <div className="flex items-center gap-2 text-sm">
      <AlertCircle className="w-4 h-4 shrink-0" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <Button variant="secondary" size="sm" onClick={onRetry}>
        Retry
      </Button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; description: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="border border-dashed border-slate-300 rounded-lg p-8 text-center bg-slate-50/50">
    <Info className="w-8 h-8 text-slate-400 mx-auto mb-2" />
    <h4 className="text-sm font-semibold text-slate-800">{title}</h4>
    <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const Modal: React.FC<{
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}> = ({ open, title, onClose, children }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="bg-white rounded-lg shadow-xl border border-slate-200 w-full max-w-xl max-h-[90vh] flex flex-col">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600" aria-label="Close modal">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
};

export const AuthImage: React.FC<{
  evidenceId: string | null | undefined;
  filePathOverride?: string | null;
  mimeType?: string;
  alt: string;
  className?: string;
  boundingBox?: { x?: number; y?: number; width?: number; height?: number; label?: string } | null;
}> = ({ evidenceId, filePathOverride, mimeType = 'image/png', alt, className = 'w-full h-56 object-contain bg-slate-100 rounded border' }) => {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [err, setErr] = useState(false);

  useEffect(() => {
    if (!evidenceId || !mimeType.startsWith('image/')) return;
    let active = true;
    let created: string | null = null;
    fetchAuthorizedBlob(filePathOverride || `/evidence/${evidenceId}/file`)
      .then((blob) => {
        if (!active) return;
        created = URL.createObjectURL(blob);
        setObjectUrl(created);
      })
      .catch(() => {
        if (active) setErr(true);
      });
    return () => {
      active = false;
      if (created) URL.revokeObjectURL(created);
    };
  }, [evidenceId, filePathOverride, mimeType]);

  if (!evidenceId) {
    return (
      <div className="flex items-center justify-center h-40 bg-slate-100 rounded border border-slate-200 text-xs text-slate-500">
        No visual evidence attached
      </div>
    );
  }
  if (!mimeType.startsWith('image/')) {
    return (
      <div className="flex items-center justify-center gap-2 h-32 bg-slate-100 rounded border border-slate-200 text-xs text-slate-600">
        <FileText className="w-5 h-5 text-navy-700" />
        <span>Document attachment ({mimeType})</span>
      </div>
    );
  }
  if (err) {
    return (
      <div className="flex items-center justify-center h-40 bg-red-50 rounded border border-red-200 text-xs text-red-700">
        Unable to load evidence image
      </div>
    );
  }
  if (!objectUrl) {
    return <div className="h-40 bg-slate-100 animate-pulse rounded border border-slate-200" />;
  }
  return <img src={objectUrl} alt={alt} className={className} />;
};

export const ToastSuccess: React.FC<{ message: string | null }> = ({ message }) => {
  if (!message) return null;
  return (
    <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-2.5 rounded-lg flex items-center gap-2 text-sm">
      <CheckCircle2 className="w-4 h-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
};
