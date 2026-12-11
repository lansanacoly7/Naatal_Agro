import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './core/auth';
import { ThemeProvider } from './core/theme';
import AppShell from './components/AppShell';
import { ErrorState, FullPageSpinner } from './components/ui';
import LoginPage from './pages/LoginPage';
import FarmSetupPage from './pages/FarmSetupPage';
import UpcomingPage from './pages/UpcomingPage';
import OverviewPage from './pages/OverviewPage';
import PlotsPage from './pages/PlotsPage';
import CropsPage from './pages/CropsPage';
import EmployeesPage from './pages/EmployeesPage';
import EquipmentPage from './pages/EquipmentPage';
import FinancesPage from './pages/FinancesPage';
import ReportsPage from './pages/ReportsPage';
import ProfilePage from './pages/ProfilePage';
import StockPage from './pages/StockPage';
import PlanningPage from './pages/PlanningPage';
import TeamPage from './pages/TeamPage';
import InvoicesPage from './pages/InvoicesPage';
import AttendancePage from './pages/AttendancePage';
import BudgetPage from './pages/BudgetPage';
import WeatherPage from './pages/WeatherPage';
import AssistantPage from './pages/AssistantPage';
import { PeriodProvider } from './core/period';
import { ALL_ITEMS } from './routes';

// Écrans construits ; les autres affichent « en cours de construction »
const PAGES: Record<string, JSX.Element> = {
  '/': <OverviewPage />,
  '/parcelles': <PlotsPage />,
  '/cultures': <CropsPage />,
  '/employes': <EmployeesPage />,
  '/materiel': <EquipmentPage />,
  '/finances': <FinancesPage />,
  '/rapports': <ReportsPage />,
  '/profil': <ProfilePage />,
  '/stocks': <StockPage />,
  '/planning': <PlanningPage />,
  '/equipe': <TeamPage />,
  '/factures': <InvoicesPage />,
  '/presences': <AttendancePage />,
  '/budget': <BudgetPage />,
  '/meteo': <WeatherPage />,
  '/assistant': <AssistantPage />,
};

function Gate() {
  const { status, error, preferences, reload, logout } = useAuth();

  if (status === 'anonymous') return <LoginPage />;
  if (status === 'loading') return <FullPageSpinner label="Chargement de votre exploitation…" />;
  if (status === 'error') {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 16 }}>
        <div className="card" style={{ maxWidth: 520, width: '100%' }}>
          <ErrorState message={error || ''} onRetry={reload} />
          <div style={{ textAlign: 'center', paddingBottom: 24 }}>
            <button className="btn btn-ghost" onClick={logout}>Se déconnecter</button>
          </div>
        </div>
      </div>
    );
  }
  if (status === 'no_farm') return <FarmSetupPage />;

  return (
    <PeriodProvider initial={preferences.default_period}>
      <Routes>
        <Route element={<AppShell />}>
          {ALL_ITEMS.map((item) => (
            <Route key={item.path} path={item.path} element={PAGES[item.path] || <UpcomingPage item={item} />} />
          ))}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </PeriodProvider>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Gate />
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}
