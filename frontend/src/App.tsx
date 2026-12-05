import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { I18nProvider } from '@/context/I18nContext';
import { AppLayout } from '@/layouts/AppLayout';
import { LoadingState } from '@/components/ui/Primitives';
import { LoginPage } from '@/pages/LoginPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { SitesPage } from '@/pages/SitesPage';
import { SiteDetailPage } from '@/pages/SiteDetailPage';
import { InspectionsPage } from '@/pages/InspectionsPage';
import { InspectionCreatePage } from '@/pages/InspectionCreatePage';
import { InspectionDetailPage } from '@/pages/InspectionDetailPage';
import { EvidencePage } from '@/pages/EvidencePage';
import { HazardsPage } from '@/pages/HazardsPage';
import { HazardDetailPage } from '@/pages/HazardDetailPage';
import { RiskAssessmentsPage } from '@/pages/RiskAssessmentsPage';
import { ActionsPage } from '@/pages/ActionsPage';
import { ActionDetailPage } from '@/pages/ActionDetailPage';
import { VerificationCenterPage } from '@/pages/VerificationCenterPage';
import { AgentActivityPage } from '@/pages/AgentActivityPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { UsersPage } from '@/pages/UsersPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false },
  },
});

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState label="Verifying session..." />;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export const AppRoutes: React.FC = () => (
  <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route
      element={
        <ProtectedRoute>
          <AppLayout />
        </ProtectedRoute>
      }
    >
      <Route path="/" element={<DashboardPage />} />
      <Route path="/sites" element={<SitesPage />} />
      <Route path="/sites/:siteId" element={<SiteDetailPage />} />
      <Route path="/inspections" element={<InspectionsPage />} />
      <Route path="/inspections/new" element={<InspectionCreatePage />} />
      <Route path="/inspections/:inspectionId" element={<InspectionDetailPage />} />
      <Route path="/evidence" element={<EvidencePage />} />
      <Route path="/hazards" element={<HazardsPage />} />
      <Route path="/hazards/:hazardId" element={<HazardDetailPage />} />
      <Route path="/risk-assessments" element={<RiskAssessmentsPage />} />
      <Route path="/actions" element={<ActionsPage />} />
      <Route path="/actions/:actionId" element={<ActionDetailPage />} />
      <Route path="/verification" element={<VerificationCenterPage />} />
      <Route path="/agents" element={<AgentActivityPage />} />
      <Route path="/reports" element={<ReportsPage />} />
      <Route path="/settings" element={<SettingsPage />} />
      <Route path="/users" element={<UsersPage />} />
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
);

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  </QueryClientProvider>
);

export default App;
