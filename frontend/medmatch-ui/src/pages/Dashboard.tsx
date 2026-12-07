import { lazy, Suspense, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  BarChart3,
  ClipboardCheck,
  FileText,
  FlaskConical,
  Hospital,
  Search,
  ShieldCheck,
  Stethoscope,
  TrendingDown,
  TrendingUp,
  Upload,
  Users,
} from "lucide-react";

import { listPatients } from "../api/patientApi";
import { listTrials } from "../api/trialApi";
import { getSystemDashboard } from "../api/dashboardApi";
import { getUserAuditLogs } from "../api/auditLogApi";
import {
  auditActivityByDay,
  countBy,
  trialPhaseCounts,
  trialStatusCounts,
} from "../utils/chartData";
import { useAuth } from "../context/AuthContext";

import Card from "../components/ui/Card";

import type {
  ServiceStatus,
  SystemDashboardResponse,
} from "../types/dashboard";

import type { UserRole } from "../types/auth";
import type { PatientResponse } from "../types/patient";
import type { TrialResponse } from "../types/trial";
import type { AuditLog } from "../types/auditLog";

const DistributionChart = lazy(() => import("../components/common/DistributionChart"));

const metricIcons = {
  USERS: Users,
  ACTIVE_USERS: Activity,
  HOSPITAL: Hospital,
} as const;

const statusColor: Record<ServiceStatus, string> = {
  UP: "bg-status-up",
  DOWN: "bg-status-down",
  UNKNOWN: "bg-status-unknown",
};

type ServiceHealthKey = Exclude<
  keyof SystemDashboardResponse["systemHealth"],
  "overallStatus"
>;

const serviceLabels: {
  key: ServiceHealthKey;
  label: string;
}[] = [
  { key: "authServiceStatus", label: "Spring Boot Auth" },
  { key: "aiServiceStatus", label: "FastAPI AI Service" },
  { key: "databaseStatus", label: "PostgreSQL" },
  { key: "redisStatus", label: "Redis" },
  { key: "vectorSearchStatus", label: "Vector Search" },
];

function getRoleTitle(role: UserRole): string {
  switch (role) {
    case "SYSTEM_ADMIN":
      return "System Overview";

    case "HOSPITAL_ADMIN":
      return "Hospital Overview";

    case "RESEARCH_COORDINATOR":
      return "Research Coordinator Dashboard";

    case "PHYSICIAN":
      return "Physician Dashboard";

    case "TRIAL_SPONSOR":
      return "Trial Sponsor Dashboard";

    case "PATIENT":
      return "Patient Dashboard";

    default:
      return "Dashboard";
  }
}

function getRoleSubtitle(role: UserRole): string {
  switch (role) {
    case "SYSTEM_ADMIN":
      return "Monitor and manage the entire MedMatch platform.";

    case "HOSPITAL_ADMIN":
      return "Manage your hospital's users, trials, patients, and activity.";

    case "RESEARCH_COORDINATOR":
      return "Manage clinical trials, patients, matching, and research activity.";

    case "PHYSICIAN":
      return "Review your patients and find relevant clinical trials.";

    case "TRIAL_SPONSOR":
      return "Monitor your clinical trials and enrollment activity.";

    case "PATIENT":
      return "Find clinical trials that may be relevant to you.";

    default:
      return "Welcome to MedMatch.";
  }
}

function RoleMetric({
  title,
  value,
  description,
  icon: Icon,
}: {
  title: string;
  value: string;
  description: string;
  icon: typeof Users;
}) {
  return (
    <Card className="p-3.5">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-text-muted">{title}</p>

        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-bg text-primary">
          <Icon size={16} />
        </div>
      </div>

      <p className="mt-1.5 text-2xl font-semibold text-text">{value}</p>

      <p className="mt-0.5 text-xs text-text-muted">{description}</p>
    </Card>
  );
}

function QuickAction({
  title,
  description,
  icon: Icon,
  to,
}: {
  title: string;
  description: string;
  icon: typeof Search;
  to?: string;
}) {
  const inner = (
    <div className="flex items-start gap-2.5">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary-bg text-primary">
        <Icon size={16} />
      </div>

      <div>
        <p className="text-sm font-medium text-text">{title}</p>

        <p className="mt-0.5 text-xs text-text-muted">
          {description}
        </p>
      </div>
    </div>
  );

  if (to) {
    return (
      <Link
        to={to}
        className="block rounded-lg border border-border p-3 transition hover:border-primary/40 hover:bg-surface-alt"
      >
        {inner}
      </Link>
    );
  }

  return (
    <div className="rounded-lg border border-border p-3 transition hover:bg-surface-alt">
      {inner}
    </div>
  );
}

/**
 * System Administrator dashboard.
 *
 * This is the only role that requests the system-level dashboard endpoint.
 * Other roles get their own role-specific dashboard UI and therefore do
 * not attempt to access /dashboard/system.
 */
function SystemAdminDashboard({
  data,
  patients,
  trials,
  activity,
}: {
  data: SystemDashboardResponse;
  patients: PatientResponse[];
  trials: TrialResponse[];
  activity: AuditLog[];
}) {
  const patientsByDiagnosis = countBy(patients, (patient) => patient.diagnosis, 6);
  const patientsByStage = countBy(patients, (patient) => patient.stage, 6);
  const activityByDay = auditActivityByDay(activity);
  const usersByRoleData = Object.entries(data.usersByRole ?? {}).map(([role, count]) => ({
    name: role.replaceAll("_", " "),
    value: count,
  }));

  return (
    <div className="space-y-4">
      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data.metrics.map((metric) => {
          const Icon =
            metricIcons[
              metric.icon as keyof typeof metricIcons
            ] ?? Users;

          const isPositive = metric.growthPercentage >= 0;
          const target = metric.icon === "HOSPITAL" ? "/trials" : "/audit";

          return (
            <Link
              key={metric.title}
              to={target}
              className="block rounded-2xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              <Card className="p-3.5 transition hover:-translate-y-0.5 hover:shadow-md">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-medium text-text-muted">
                    {metric.title}
                  </p>

                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-bg text-primary">
                    <Icon size={16} />
                  </div>
                </div>

                <p className="mt-1.5 text-2xl font-semibold text-text">
                  {metric.value}
                </p>

                <div
                  className={`mt-0.5 flex items-center gap-1 text-xs ${
                    isPositive
                      ? "text-status-up"
                      : "text-status-down"
                  }`}
                >
                  {isPositive ? (
                    <TrendingUp size={13} />
                  ) : (
                    <TrendingDown size={13} />
                  )}

                  {metric.growthPercentage}% ·{" "}
                  {metric.comparison}
                </div>
              </Card>
            </Link>
          );
        })}
      </div>

      {/* Distribution charts */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Suspense fallback={<Card><p className="text-sm text-text-muted">Loading charts…</p></Card>}>
          <DistributionChart
            title="Patients by diagnosis"
            subtitle="Current tenant records returned by the patient API"
            data={patientsByDiagnosis}
          />
          <DistributionChart
            title="Trials by phase"
            subtitle="Current tenant trials returned by the trial API"
            data={trialPhaseCounts(trials)}
            variant="donut"
          />
          <DistributionChart title="Trials by status" data={trialStatusCounts(trials)} />
          <DistributionChart title="Patient stages" data={patientsByStage} variant="donut" />
          <DistributionChart
            title="Recent activity"
            subtitle="Signed-in administrator audit events over the last seven days"
            data={activityByDay}
            emptyMessage="No recent audit events are available for this account."
          />
          <DistributionChart
            title="Users by role"
            subtitle="Account totals across all MedMatch roles"
            data={usersByRoleData}
            variant="donut"
            emptyMessage="No role counts are available yet."
          />
        </Suspense>
      </div>

      {/* Recent activity */}
      <Card>
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-text">Recent activity</h2>
            <p className="mt-0.5 text-xs text-text-muted">
              Events recorded for the signed-in administrator.
            </p>
          </div>
          <Link to="/audit" className="text-xs font-medium text-primary hover:underline">
            Open audit logs
          </Link>
        </div>
        {activity.length ? (
          <ul className="divide-y divide-border">
            {activity.slice(0, 5).map((event) => (
              <li
                key={event.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
              >
                <span className="font-medium text-text">
                  {event.action.replaceAll("_", " ")}
                </span>
                <span className="text-xs text-text-muted">
                  {new Date(event.createdAt).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-xl border border-dashed border-border bg-surface-alt p-5 text-center text-sm text-text-muted">
            No audit activity is available yet.
          </p>
        )}
      </Card>

      {/* Top hospitals */}
      <Card className="overflow-hidden p-0">
        <div className="border-b border-border px-4 py-2.5">
          <h2 className="text-sm font-semibold text-text">
            Top Hospitals
          </h2>
        </div>

        <div className="max-h-56 overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-surface text-xs uppercase text-text-muted">
              <tr>
                <th className="px-4 py-2">Hospital</th>
                <th className="px-4 py-2">Users</th>
                <th className="px-4 py-2">Patients</th>
                <th className="px-4 py-2">Active Trials</th>
                <th className="px-4 py-2">Matches</th>
              </tr>
            </thead>

            <tbody>
              {data.topHospitals.map((hospital) => (
                <tr
                  key={hospital.hospitalId}
                  className="border-t border-border hover:bg-surface-alt/50"
                >
                  <td className="px-4 py-2 font-medium text-text">
                    {hospital.hospitalName}
                  </td>

                  <td className="px-4 py-2 text-text-muted">
                    {hospital.totalUsers}
                  </td>

                  <td className="px-4 py-2">
                    <Link className="font-medium text-primary hover:underline" to="/patients">
                      {hospital.totalPatients}
                    </Link>
                  </td>

                  <td className="px-4 py-2">
                    <Link className="font-medium text-primary hover:underline" to="/trials">
                      {hospital.activeTrials}
                    </Link>
                  </td>

                  <td className="px-4 py-2">
                    <Link className="font-medium text-primary hover:underline" to="/matching">
                      {hospital.matchesGenerated}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Audit + system health */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold text-text">
            Audit Summary
          </h2>

          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-text-muted">Total Events</p>

              <p className="text-lg font-semibold text-text">
                {data.auditSummary.totalEvents}
              </p>
            </div>

            <div>
              <p className="text-text-muted">User Activities</p>

              <p className="text-lg font-semibold text-text">
                {data.auditSummary.userActivities}
              </p>
            </div>

            <div>
              <p className="text-text-muted">Data Access</p>

              <p className="text-lg font-semibold text-text">
                {data.auditSummary.dataAccess}
              </p>
            </div>

            <div>
              <p className="text-text-muted">
                Security Events
              </p>

              <p className="text-lg font-semibold text-text">
                {data.auditSummary.securityEvents}
              </p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text">
              System Health
            </h2>

            <span className="rounded-full bg-primary-bg px-2 py-0.5 text-xs font-medium text-primary-dark">
              {data.systemHealth.overallStatus}
            </span>
          </div>

          <div className="space-y-3">
            {serviceLabels.map(({ key, label }) => (
              <div
                key={key}
                className="flex items-center justify-between text-sm"
              >
                <span className="text-text-muted">
                  {label}
                </span>

                <span className="flex items-center gap-2">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      statusColor[data.systemHealth[key]]
                    }`}
                  />

                  {data.systemHealth[key]}
                </span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

/**
 * Role-specific dashboard.
 *
 * Real patient/trial counts are loaded only for roles that
 * are allowed to access the corresponding backend endpoints.
 *
 * Backend remains the actual authorization and tenant-isolation
 * boundary.
 */
function RoleDashboard({
  role,
}: {
  role: UserRole;
}) {
  const [patientCount, setPatientCount] = useState<number | null>(
    null
  );

  const [activeTrialCount, setActiveTrialCount] = useState<
    number | null
  >(null);

  const [totalMatchCount, setTotalMatchCount] = useState<
    number | null
  >(null);

  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function loadDashboardData() {
      const canLoadPatients =
        role === "HOSPITAL_ADMIN" ||
        role === "RESEARCH_COORDINATOR" ||
        role === "PHYSICIAN";

      const canLoadTrials =
        role === "HOSPITAL_ADMIN" ||
        role === "RESEARCH_COORDINATOR" ||
        role === "PHYSICIAN" ||
        role === "TRIAL_SPONSOR";

      try {
        const patientPromise = canLoadPatients
          ? listPatients()
          : Promise.resolve(null);

        const trialPromise = canLoadTrials
          ? listTrials()
          : Promise.resolve(null);

        const [patientsResponse, trialsResponse] =
          await Promise.all([
            patientPromise,
            trialPromise,
          ]);

        if (cancelled) {
          return;
        }

        if (patientsResponse) {
          setPatientCount(patientsResponse.total);
          setTotalMatchCount(
            patientsResponse.patients.reduce(
              (sum, p) => sum + (p.match_count ?? 0),
              0
            )
          );
        }

        if (trialsResponse) {
          setActiveTrialCount(
            trialsResponse.filter((trial) => {
              const status = trial.status?.trim().toUpperCase();

              return (
                status === "RECRUITING" ||
                status === "ACTIVE"
              );
            }).length
          );
        }

        setIsLoading(false);
      } catch {
        if (cancelled) {
          return;
        }

        setPatientCount(null);
        setActiveTrialCount(null);
        setTotalMatchCount(null);
        setIsLoading(false);
      }
    }

    loadDashboardData();

    return () => {
      cancelled = true;
    };
  }, [role]);

  const patientMetricValue = isLoading
    ? "..."
    : patientCount === null
      ? "—"
      : String(patientCount);

  const trialMetricValue = isLoading
    ? "..."
    : activeTrialCount === null
      ? "—"
      : String(activeTrialCount);

  const matchMetricValue = isLoading
    ? "..."
    : totalMatchCount === null
      ? "—"
      : String(totalMatchCount);

  switch (role) {
    case "HOSPITAL_ADMIN":
      return (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <RoleMetric
              title="Hospital Users"
              value="—"
              description="Users in your hospital"
              icon={Users}
            />

            <RoleMetric
              title="Patients"
              value={patientMetricValue}
              description="Patients in your hospital"
              icon={Users}
            />

            <RoleMetric
              title="Active Trials"
              value={trialMetricValue}
              description="Recruiting or active trials"
              icon={FlaskConical}
            />

            <RoleMetric
              title="Matches Generated"
              value={matchMetricValue}
              description="Evaluated eligible / possible matches"
              icon={Activity}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Hospital Management
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="Manage Users"
                  description="Manage hospital users and settings."
                  icon={Users}
                  to="/settings"
                />

                <QuickAction
                  title="Manage Patients"
                  description="Review patients belonging to your hospital."
                  icon={Users}
                  to="/patients"
                />

                <QuickAction
                  title="Manage Clinical Trials"
                  description="Review and manage available trials."
                  icon={FlaskConical}
                  to="/trials"
                />
              </div>
            </Card>

            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Hospital Activity
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="Matching Activity"
                  description="Review AI-powered matching activity."
                  icon={Search}
                  to="/matching"
                />

                <QuickAction
                  title="Reports"
                  description="Review hospital reports and analytics."
                  icon={FileText}
                  to="/reports"
                />

                <QuickAction
                  title="Audit Logs"
                  description="Review hospital-level audit activity."
                  icon={ShieldCheck}
                  to="/audit"
                />
              </div>
            </Card>
          </div>
        </div>
      );

    case "RESEARCH_COORDINATOR":
      return (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <RoleMetric
              title="Patients"
              value={patientMetricValue}
              description="Patients available for review"
              icon={Users}
            />

            <RoleMetric
              title="Active Trials"
              value={trialMetricValue}
              description="Recruiting or active trials"
              icon={FlaskConical}
            />

            <RoleMetric
              title="Matches"
              value={matchMetricValue}
              description="Evaluated clinical trial matches"
              icon={Search}
            />

            <RoleMetric
              title="Reports"
              value="Available"
              description="Generated research reports"
              icon={FileText}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Research Actions
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="Upload Trial Protocol"
                  description="Upload a clinical trial PDF for processing."
                  icon={Upload}
                  to="/trials"
                />

                <QuickAction
                  title="Find Trial Matches"
                  description="Evaluate patient eligibility against trials."
                  icon={Search}
                  to="/matching"
                />

                <QuickAction
                  title="Review Trials"
                  description="View and manage clinical trial criteria."
                  icon={FlaskConical}
                  to="/trials"
                />
              </div>
            </Card>

            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Research Overview
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="Patients"
                  description="Review patients available for matching."
                  icon={Users}
                  to="/patients"
                />

                <QuickAction
                  title="Matching Results"
                  description="Review AI eligibility evaluations."
                  icon={ClipboardCheck}
                  to="/matching"
                />

                <QuickAction
                  title="Reports & Analytics"
                  description="Review hospital patient and trial activity reports."
                  icon={BarChart3}
                  to="/reports"
                />
              </div>
            </Card>
          </div>
        </div>
      );

    case "PHYSICIAN":
      return (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <RoleMetric
              title="Patients"
              value={patientMetricValue}
              description="Patients in your hospital"
              icon={Users}
            />

            <RoleMetric
              title="Trial Matches"
              value={matchMetricValue}
              description="Evaluated clinical trial matches"
              icon={Search}
            />

            <RoleMetric
              title="Clinical Trials"
              value={trialMetricValue}
              description="Recruiting or active trials"
              icon={FlaskConical}
            />

            <RoleMetric
              title="Reports"
              value="Available"
              description="Patient and matching reports"
              icon={FileText}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Clinical Actions
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="My Patients"
                  description="Review your patients and clinical information."
                  icon={Users}
                  to="/patients"
                />

                <QuickAction
                  title="Find Trial Matches"
                  description="Search for potentially suitable trials."
                  icon={Search}
                  to="/matching"
                />

                <QuickAction
                  title="Clinical Trials"
                  description="Review available clinical trials."
                  icon={FlaskConical}
                  to="/trials"
                />
              </div>
            </Card>

            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Matching Overview
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="AI Eligibility Evaluation"
                  description="Evaluate patient notes against relevant trial criteria."
                  icon={Stethoscope}
                  to="/matching"
                />

                <QuickAction
                  title="Reports & Analytics"
                  description="Review hospital patient and trial activity reports."
                  icon={BarChart3}
                  to="/reports"
                />
              </div>
            </Card>
          </div>
        </div>
      );

    case "TRIAL_SPONSOR":
      return (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <RoleMetric
              title="My Trials"
              value={trialMetricValue}
              description="Recruiting or active trials"
              icon={FlaskConical}
            />

            <RoleMetric
              title="Sites"
              value="—"
              description="Participating hospital sites"
              icon={Hospital}
            />

            <RoleMetric
              title="Patients"
              value="—"
              description="Patients across your trials"
              icon={Users}
            />

            <RoleMetric
              title="Reports"
              value="Available"
              description="Trial reports"
              icon={FileText}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Trial Management
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="Clinical Trials"
                  description="Review your clinical trials."
                  icon={FlaskConical}
                  to="/trials"
                />

                <QuickAction
                  title="Trial Reports"
                  description="Review trial performance and reports."
                  icon={FileText}
                  to="/reports"
                />
              </div>
            </Card>

            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Trial Activity
              </h2>

              <QuickAction
                title="Trial Overview"
                description="Monitor trial activity and available information."
                icon={BarChart3}
                to="/trials"
              />
            </Card>
          </div>
        </div>
      );

    case "PATIENT":
      return (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <RoleMetric
              title="Potential Matches"
              value="—"
              description="Trials that may be relevant to you"
              icon={Search}
            />

            <RoleMetric
              title="High Confidence"
              value="—"
              description="Strong potential matches"
              icon={ClipboardCheck}
            />

            <RoleMetric
              title="Under Review"
              value="—"
              description="Matches awaiting review"
              icon={Activity}
            />

            <RoleMetric
              title="Saved Trials"
              value="—"
              description="Trials saved for later"
              icon={FlaskConical}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                Find Clinical Trials
              </h2>

              <div className="space-y-2">
                <QuickAction
                  title="Find Trials"
                  description="Discover clinical trials that may be relevant to your profile."
                  icon={Search}
                  to="/settings"
                />

                <QuickAction
                  title="My Matches"
                  description="Review your clinical trial matches."
                  icon={ClipboardCheck}
                  to="/settings"
                />
              </div>
            </Card>

            <Card className="p-4">
              <h2 className="mb-3 text-sm font-semibold text-text">
                My Information
              </h2>

              <QuickAction
                title="My Profile"
                description="Review and maintain your personal information."
                icon={Users}
                to="/settings"
              />
            </Card>
          </div>
        </div>
      );

    default:
      return null;
  }
}

export default function Dashboard() {
  const { user } = useAuth();

  const [systemData, setSystemData] =
    useState<SystemDashboardResponse | null>(null);

  const [isLoading, setIsLoading] = useState(
    user?.role === "SYSTEM_ADMIN"
  );

  const [error, setError] = useState<string | null>(null);
  const [overviewPatients, setOverviewPatients] = useState<PatientResponse[]>([]);
  const [overviewTrials, setOverviewTrials] = useState<TrialResponse[]>([]);
  const [overviewActivity, setOverviewActivity] = useState<AuditLog[]>([]);

  useEffect(() => {
    if (user?.role !== "SYSTEM_ADMIN") {
      return;
    }

    let cancelled = false;

    async function loadSystemDashboard() {
      try {
        const [dashboard, patientsResult, trialsResult, activityResult] =
          await Promise.allSettled([
            getSystemDashboard(),
            listPatients(),
            listTrials(),
            getUserAuditLogs(user?.id ?? ""),
          ]);

        if (dashboard.status === "rejected") {
          throw dashboard.reason;
        }

        const patients =
          patientsResult.status === "fulfilled"
            ? patientsResult.value.patients
            : [];
        const trials =
          trialsResult.status === "fulfilled" ? trialsResult.value : [];
        const activity =
          activityResult.status === "fulfilled" ? activityResult.value : [];

        if (cancelled) {
          return;
        }

        setSystemData(dashboard.value);
        setOverviewPatients(patients);
        setOverviewTrials(trials);
        setOverviewActivity(activity);
        setError(null);
        setIsLoading(false);
      } catch {
        if (cancelled) {
          return;
        }

        setError("Could not load system dashboard data.");
        setIsLoading(false);
      }
    }

    loadSystemDashboard();

    return () => {
      cancelled = true;
    };
  }, [user?.role, user?.id]);

  if (!user) {
    return null;
  }

  const role = user.role;

  return (
    <div className="space-y-4">
      {/* Dashboard heading */}
      <div>
        <h1 className="text-xl font-semibold text-text">
          {getRoleTitle(role)}
        </h1>

        <p className="mt-0.5 text-xs text-text-muted">
          {getRoleSubtitle(role)}
        </p>
      </div>

      {/* System Administrator dashboard */}
      {role === "SYSTEM_ADMIN" && (
        <>
          {isLoading && (
            <p className="text-sm text-text-muted">
              Loading system dashboard...
            </p>
          )}

          {error && (
            <Card>
              <p className="text-sm text-status-down">
                {error}
              </p>
            </Card>
          )}

          {!isLoading && !error && systemData && (
            <SystemAdminDashboard
              data={systemData}
              patients={overviewPatients}
              trials={overviewTrials}
              activity={overviewActivity}
            />
          )}
        </>
      )}

      {/* All other role dashboards */}
      {role !== "SYSTEM_ADMIN" && (
        <RoleDashboard role={role} />
      )}
    </div>
  );
}