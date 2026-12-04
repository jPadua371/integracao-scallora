import * as React from "react";
import * as ReactDOM from "react-dom/client";
import { BrowserRouter, Routes, Route, Outlet, Navigate, useLocation } from "react-router-dom";
import SignInSide from "./pages/auth/sign-in-side/SignInSide.jsx";
import SignUp from "./pages/auth/sign-up/SignUp.jsx";
import { DashboardShell, ExampleContent as DashboardHomeContent, DarkModeProvider, useDarkMode } from "./components/layout/dashboard-with-collapsible-sidebar";
import { getToken } from "./services/djangoClient";
import "./styles.css";

const LandingPage = React.lazy(() => import("./pages/landing/LandingPage"));
const Products = React.lazy(() => import("./pages/dashboard/products"));
const HotProducts = React.lazy(() => import("./pages/dashboard/hot-products"));
const ColetaGeral = React.lazy(() => import("./pages/dashboard/coleta-geral"));
const Analytics = React.lazy(() => import("./pages/dashboard/analytics"));
const Settings = React.lazy(() => import("./pages/dashboard/settings"));
const CentralDivulgacao = React.lazy(() => import("./pages/dashboard/central-divulgacao"));
const Metrics = React.lazy(() => import("./pages/dashboard/metrics"));

function PageLoader() {
  return (
    <div className="flex-1 flex items-center justify-center p-8 text-xs text-gray-500 dark:text-gray-400">
      Carregando...
    </div>
  );
}

function RequireAuth() {
  const location = useLocation();
  if (!getToken()) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return <DashboardLayout />;
}

function DashboardLayout() {
  const { isDark, setIsDark } = useDarkMode();
  return (
    <DashboardShell isDark={isDark} setIsDark={setIsDark}>
      <React.Suspense fallback={<PageLoader />}>
        <Outlet />
      </React.Suspense>
    </DashboardShell>
  );
}

function DashboardHome() {
  const { isDark, setIsDark } = useDarkMode();
  return <DashboardHomeContent isDark={isDark} setIsDark={setIsDark} />;
}

function MetricsPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <Metrics isDark={isDark} setIsDark={setIsDark} />;
}

function ProductsPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <Products isDark={isDark} setIsDark={setIsDark} />;
}

function HotProductsPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <HotProducts isDark={isDark} setIsDark={setIsDark} />;
}

function ColetaGeralPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <ColetaGeral isDark={isDark} setIsDark={setIsDark} />;
}

function AnalyticsPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <Analytics isDark={isDark} setIsDark={setIsDark} />;
}

function SettingsPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <Settings isDark={isDark} setIsDark={setIsDark} />;
}

function CentralDivulgacaoPageWrapper() {
  const { isDark, setIsDark } = useDarkMode();
  return <CentralDivulgacao isDark={isDark} setIsDark={setIsDark} />;
}

function RootEntry() {
  if (getToken()) {
    return <Navigate to="/dashboardv2" replace />;
  }
  return (
    <React.Suspense fallback={<PageLoader />}>
      <LandingPage />
    </React.Suspense>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <DarkModeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<RootEntry />} />
          <Route path="/login" element={<SignInSide />} />
          <Route path="/sign-up" element={<SignUp />} />
          <Route path="/cadastro" element={<SignUp />} />
          <Route element={<RequireAuth />}>
            <Route path="/dashboardv2" element={<DashboardHome />} />
            <Route path="/metrics" element={<MetricsPageWrapper />} />
            <Route path="/divulgacao" element={<CentralDivulgacaoPageWrapper />} />
            <Route path="/products" element={<ProductsPageWrapper />} />
            <Route path="/hot-products" element={<HotProductsPageWrapper />} />
            <Route path="/coleta-geral" element={<ColetaGeralPageWrapper />} />
            <Route path="/analytics" element={<AnalyticsPageWrapper />} />
            <Route path="/settings" element={<SettingsPageWrapper />} />
          </Route>
          <Route path="*" element={<Navigate to={getToken() ? "/dashboardv2" : "/login"} replace />} />
        </Routes>
      </BrowserRouter>
    </DarkModeProvider>
  </React.StrictMode>
);
