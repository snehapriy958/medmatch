import { Suspense, lazy, type ReactNode } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./auth/ProtectedRoute";
import type { AppRoute } from "./auth/permissions";
import DashboardLayout from "./components/layout/DashboardLayout";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Patients = lazy(() => import("./pages/Patients"));
const ClinicalTrials = lazy(() => import("./pages/ClinicalTrials"));
const Matching = lazy(() => import("./pages/Matching"));
const Reports = lazy(() => import("./pages/Reports"));
const AuditLogs = lazy(() => import("./pages/AuditLogs"));
const EvaluationDashboard = lazy(() => import("./pages/EvaluationDashboard"));
const Settings = lazy(() => import("./pages/Settings"));
const Login = lazy(() => import("./pages/Login"));

function RouteFallback() {
  return (
    <div className="flex min-h-[240px] items-center justify-center text-sm text-text-muted">
      Loading view...
    </div>
  );
}

function renderProtectedPage(route: AppRoute, page: ReactNode) {
  return (
    <ProtectedRoute route={route}>
      <DashboardLayout>{page}</DashboardLayout>
    </ProtectedRoute>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense fallback={<RouteFallback />}>
          <Routes>
            {/* Public route */}
            <Route path="/login" element={<Login />} />

            {/* System dashboard */}
            <Route path="/" element={renderProtectedPage("/", <Dashboard />)} />

            {/* Patients */}
            <Route path="/patients" element={renderProtectedPage("/patients", <Patients />)} />

            {/* Clinical trials */}
            <Route path="/trials" element={renderProtectedPage("/trials", <ClinicalTrials />)} />

            {/* AI matching */}
            <Route path="/matching" element={renderProtectedPage("/matching", <Matching />)} />

            {/* Reports */}
            <Route path="/reports" element={renderProtectedPage("/reports", <Reports />)} />

            {/* Audit logs */}
            <Route path="/audit" element={renderProtectedPage("/audit", <AuditLogs />)} />

            {/* Admin-restricted evaluation & benchmarks */}
            <Route
              path="/evaluation"
              element={renderProtectedPage("/evaluation", <EvaluationDashboard />)}
            />

            {/* Account settings */}
            <Route path="/settings" element={renderProtectedPage("/settings", <Settings />)} />
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
