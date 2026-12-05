import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { I18nProvider } from '@/context/I18nContext';
import { AuthProvider } from '@/context/AuthContext';
import { LoginPage } from '@/pages/LoginPage';
import { InspectionCreatePage } from '@/pages/InspectionCreatePage';
import { VerificationCenterPage } from '@/pages/VerificationCenterPage';
import { ReportsPage } from '@/pages/ReportsPage';

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <I18nProvider>
        <AuthProvider>
          <MemoryRouter>{ui}</MemoryRouter>
        </AuthProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('SiteGuard AI Frontend Components', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('renders login page with demo role selectors and decision-support notice', () => {
    wrap(<LoginPage />);
    expect(screen.getByText('SiteGuard AI')).toBeInTheDocument();
    expect(screen.getByText(/From Hazard Detection to Verified Prevention/i)).toBeInTheDocument();
    expect(screen.getByText('Safety Manager')).toBeInTheDocument();
    expect(screen.getByText('Supervisor')).toBeInTheDocument();
    expect(screen.getByText(/Decision-support safety system/i)).toBeInTheDocument();
  });

  it('renders inspection creation form with worker-friendly mode toggle and validation', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [],
    } as Response);

    wrap(<InspectionCreatePage />);
    expect(screen.getByText('Create Safety Inspection')).toBeInTheDocument();
    const toggle = screen.getByLabelText(/Simple Worker Reporting Mode/i);
    fireEvent.click(toggle);
    expect(screen.getByText(/Worker-Friendly Mode:/i)).toBeInTheDocument();
    expect(screen.getByText(/Missing Hard Hat \/ Vest/i)).toBeInTheDocument();

    const submitBtn = screen.getByText(/Send Safety Report/i);
    fireEvent.click(submitBtn);
    expect(await screen.findByText(/Construction site is required/i)).toBeInTheDocument();
  });

  it('renders verification center queue from API data', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [
        {
          id: 'act-1',
          action_code: 'CA-DEMO01',
          hazard_id: 'hz-1',
          site_id: 's-1',
          site_name: 'Dubai Tower Construction Project',
          zone_id: 'z-1',
          zone_name: 'Zone B, Level 3',
          title: 'Remediate: Potential Missing Hard Hat',
          description: 'Issue EN397 hard hat',
          responsible_role: 'Supervisor',
          priority: 'critical',
          status: 'awaiting_verification',
          is_overdue: false,
          due_date: new Date().toISOString(),
          assigned_to_user_id: 'u-1',
          assigned_to_name: 'Khalid Darwish',
          latest_verification_outcome: 'VERIFIED',
          latest_reviewer_decision: 'pending',
          is_synthetic_demo: true,
          created_at: new Date().toISOString(),
          closed_at: null,
        },
      ],
    } as Response);

    wrap(<VerificationCenterPage />);
    expect(await screen.findByText(/CA-DEMO01/i)).toBeInTheDocument();
    expect(screen.getByText(/Side-by-Side Comparison/i)).toBeInTheDocument();
  });

  it('renders reports page with all five PDF export options', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [],
    } as Response);

    wrap(<ReportsPage />);
    expect(await screen.findByText(/A. Inspection Report \(PDF\)/i)).toBeInTheDocument();
    expect(screen.getByText(/E. Complete Audit Report \(PDF\)/i)).toBeInTheDocument();
  });
});
