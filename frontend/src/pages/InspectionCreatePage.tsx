import React, { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { HardHat, ShieldAlert, ShieldCheck, Upload, Wrench, Zap } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useI18n } from '@/context/I18nContext';
import type { SiteSummary, ZoneItem } from '@/types';
import { Button, Card, ErrorBanner } from '@/components/ui/Primitives';

const INSPECTION_TYPES = [
  'PPE Compliance',
  'Working at Height',
  'Scaffolding',
  'Electrical Safety',
  'Fire Safety',
  'Housekeeping',
  'Equipment Safety',
  'Manual Handling',
  'General Site Inspection',
];

const WORKER_TILES = [
  { type: 'PPE Compliance', labelEn: 'Missing Hard Hat / Vest', labelAr: 'خوذة أو سترة سلامة مفقودة', preset: 'Worker observed without required PPE in active work zone.', icon: HardHat },
  { type: 'Scaffolding', labelEn: 'Unsafe Scaffolding / Edge', labelAr: 'سقالة أو حافة غير آمنة', preset: 'Scaffolding guardrail or platform stability concern observed.', icon: ShieldAlert },
  { type: 'Housekeeping', labelEn: 'Blocked Exit / Walkway', labelAr: 'ممر أو مخرج طوارئ مسدود', preset: 'Material or debris obstructing site walkway or emergency exit.', icon: Wrench },
  { type: 'Electrical Safety', labelEn: 'Exposed Cable / Panel', labelAr: 'كابل مكشوف أو لوحة كهرباء', preset: 'Damaged electrical cable or unsecured distribution panel noticed.', icon: Zap },
];

export const InspectionCreatePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { lang, t } = useI18n();
  const [files, setFiles] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const inspectionSchema = z.object({
    site_id: z.string().min(1, t('err_site_required')),
    zone_id: z.string().optional(),
    inspection_type: z.string().min(1, 'Inspection type is required'),
    summary_notes: z.string().optional().default(''),
    worker_friendly_mode: z.boolean().default(false),
  }).superRefine((val, ctx) => {
    if (!val.worker_friendly_mode && (!val.summary_notes || val.summary_notes.trim().length < 5)) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['summary_notes'], message: t('err_notes_short') });
    }
  });
  type InspectionFormValues = z.infer<typeof inspectionSchema>;

  const { data: sites = [] } = useQuery({
    queryKey: ['sites'],
    queryFn: () => apiRequest<SiteSummary[]>('/sites'),
  });

  const { register, handleSubmit, watch, setValue, formState: { errors } } = useForm<InspectionFormValues>({
    resolver: zodResolver(inspectionSchema),
    defaultValues: {
      site_id: searchParams.get('siteId') || '',
      zone_id: '',
      inspection_type: 'PPE Compliance',
      summary_notes: '',
      worker_friendly_mode: false,
    },
  });

  const selectedSiteId = watch('site_id');
  const selectedType = watch('inspection_type');
  const workerMode = watch('worker_friendly_mode');

  const { data: siteDetail } = useQuery({
    queryKey: ['site-detail', selectedSiteId],
    queryFn: () => apiRequest<{ zones: ZoneItem[] }>(`/sites/${selectedSiteId}`),
    enabled: Boolean(selectedSiteId),
  });

  const onSubmit = async (values: InspectionFormValues, submitNow: boolean) => {
    setErr(null);
    setSubmitting(true);
    try {
      const resolvedNotes =
        (values.summary_notes || '').trim() ||
        `Worker safety report submitted for ${values.inspection_type}.`;
      const created = await apiRequest<{ id: string }>('/inspections', {
        method: 'POST',
        body: JSON.stringify({
          site_id: values.site_id,
          zone_id: values.zone_id || null,
          inspection_type: values.inspection_type,
          summary_notes: resolvedNotes,
          initial_observation: resolvedNotes,
          worker_friendly_mode: values.worker_friendly_mode,
          status: 'draft',
        }),
      });

      for (const file of files) {
        const fd = new FormData();
        fd.append('file', file);
        const isDoc = file.name.toLowerCase().endsWith('.pdf') || file.name.toLowerCase().endsWith('.docx');
        fd.append('purpose', isDoc ? 'inspection_document' : 'inspection_original');
        fd.append('inspection_id', created.id);
        await apiRequest('/evidence/upload', { method: 'POST', body: fd });
      }

      if (submitNow) {
        await apiRequest(`/inspections/${created.id}/submit`, { method: 'POST' });
        navigate(`/inspections/${created.id}`);
      } else {
        navigate('/inspections');
      }
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Create Safety Inspection</h1>
          <p className="text-xs text-slate-500">Upload site photographs or inspection documents for evidence-grounded hazard intelligence.</p>
        </div>
        <label className="inline-flex items-center gap-2 text-xs font-medium bg-blue-50 text-navy-900 border border-blue-200 px-3 py-1.5 rounded-md cursor-pointer">
          <input
            type="checkbox"
            checked={workerMode}
            onChange={(e) => setValue('worker_friendly_mode', e.target.checked)}
          />
          <span>{t('worker_mode')}</span>
        </label>
      </div>

      {err && <ErrorBanner message={err} />}

      <Card>
        <form className="space-y-4">
          {workerMode && (
            <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-md p-3 text-xs flex items-start gap-2">
              <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{t('worker_banner')}</span>
            </div>
          )}

          {workerMode && (
            <div className="text-xs font-bold text-navy-900">{t('worker_step_where')}</div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Construction Site *</label>
              <select {...register('site_id')} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white">
                <option value="">Select site...</option>
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
                ))}
              </select>
              {errors.site_id && <p className="text-xs text-red-600 mt-1">{errors.site_id.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Site Zone</label>
              <select {...register('zone_id')} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white">
                <option value="">General Site Area</option>
                {(siteDetail?.zones || []).map((z) => (
                  <option key={z.id} value={z.id}>{z.name} ({z.level_or_area})</option>
                ))}
              </select>
            </div>
          </div>

          {workerMode ? (
            <div className="space-y-2">
              <div className="text-xs font-bold text-navy-900">{t('worker_step_what')}</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {WORKER_TILES.map((tile) => {
                  const Icon = tile.icon;
                  const active = selectedType === tile.type;
                  return (
                    <button
                      key={tile.type}
                      type="button"
                      onClick={() => {
                        setValue('inspection_type', tile.type);
                        if (!watch('summary_notes')) setValue('summary_notes', tile.preset);
                      }}
                      className={`p-3 rounded-lg border text-left flex items-center gap-2.5 transition ${
                        active ? 'border-navy-800 bg-navy-50 text-navy-900' : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                      }`}
                    >
                      <Icon className="w-5 h-5 shrink-0 text-navy-700" />
                      <span className="text-xs font-semibold">{lang === 'ar' ? tile.labelAr : tile.labelEn}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Inspection Category *</label>
              <select {...register('inspection_type')} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white">
                {INSPECTION_TYPES.map((tp) => (
                  <option key={tp} value={tp}>{tp}</option>
                ))}
              </select>
            </div>
          )}

          {workerMode && <div className="text-xs font-bold text-navy-900">{t('worker_step_photo')}</div>}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              {workerMode
                ? (lang === 'ar' ? 'أضف ملاحظة اختيارية (غير إلزامي)' : 'Optional description (not required)')
                : 'Inspector Observations & Context *'}
            </label>
            <textarea
              {...register('summary_notes')}
              rows={3}
              placeholder="Describe what you observed (e.g., Worker without hard hat near Zone B Level 3 rebar staging)."
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
            />
            {errors.summary_notes && <p className="text-xs text-red-600 mt-1">{errors.summary_notes.message}</p>}
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Upload Evidence Photos / Documents (JPG, PNG, WEBP, PDF, DOCX)
            </label>
            <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-lg p-5 cursor-pointer hover:bg-slate-50">
              <Upload className="w-6 h-6 text-slate-400 mb-1" />
              <span className="text-xs text-slate-600">
                {files.length > 0 ? `${files.length} file(s) selected: ${files.map((f) => f.name).join(', ')}` : 'Click to select photographs or PDF/DOCX inspection sheets'}
              </span>
              <input
                type="file"
                multiple
                accept=".jpg,.jpeg,.png,.webp,.pdf,.docx"
                onChange={(e) => setFiles(Array.from(e.target.files || []))}
                className="hidden"
              />
            </label>
          </div>

          <div className="flex flex-wrap justify-end gap-2 pt-3 border-t border-slate-100">
            {!workerMode && (
              <Button type="button" variant="secondary" disabled={submitting} onClick={handleSubmit((v) => onSubmit(v, false))}>
                {t('save_draft')}
              </Button>
            )}
            <Button type="button" disabled={submitting} onClick={handleSubmit((v) => onSubmit(v, true))}>
              {submitting ? 'Submitting...' : (workerMode ? t('worker_submit') : t('standard_submit'))}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
};
