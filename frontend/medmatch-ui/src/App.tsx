import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./auth/ProtectedRoute";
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

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense fallback={<div className="grid min-h-screen place-items-center">Loading…</div>}>
          <Routes>
          {/* Public route */}
          <Route path="/login" element={<Login />} />

          {/* System dashboard */}
          <Route
            path="/"
            element={
              <ProtectedRoute route="/">
                <DashboardLayout>
                  <Dashboard />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Patients */}
          <Route
            path="/patients"
            element={
              <ProtectedRoute route="/patients">
                <DashboardLayout>
                  <Patients />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Clinical trials */}
          <Route
            path="/trials"
            element={
              <ProtectedRoute route="/trials">
                <DashboardLayout>
                  <ClinicalTrials />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* AI matching */}
          <Route
            path="/matching"
            element={
              <ProtectedRoute route="/matching">
                <DashboardLayout>
                  <Matching />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Reports */}
          <Route
            path="/reports"
            element={
              <ProtectedRoute route="/reports">
                <DashboardLayout>
                  <Reports />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Audit logs */}
          <Route
            path="/audit"
            element={
              <ProtectedRoute route="/audit">
                <DashboardLayout>
                  <AuditLogs />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Admin-restricted evaluation & benchmarks */}
          <Route
            path="/evaluation"
            element={
              <ProtectedRoute route="/evaluation">
                <DashboardLayout>
                  <EvaluationDashboard />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          {/* Account settings */}
          <Route
            path="/settings"
            element={
              <ProtectedRoute route="/settings">
                <DashboardLayout>
                  <Settings />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;