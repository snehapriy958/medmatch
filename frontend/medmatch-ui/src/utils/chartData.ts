import type { AuditLog } from "../types/auditLog";
import type { PatientResponse } from "../types/patient";
import type { TrialResponse } from "../types/trial";
import type { DistributionPoint } from "../components/common/DistributionChart";

export function countBy<T>(items: T[], getLabel: (item: T) => string | null | undefined, limit = 8): DistributionPoint[] {
  const counts = new Map<string, number>();
  for (const item of items) {
    const label = getLabel(item)?.trim() || "Not specified";
    counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  return [...counts.entries()]
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value || a.name.localeCompare(b.name))
    .slice(0, limit);
}

export function patientAgeBands(patients: PatientResponse[]): DistributionPoint[] {
  const bands = ["18–29", "30–44", "45–59", "60–74", "75+"];
  const counts = new Map(bands.map((band) => [band, 0]));
  for (const patient of patients) {
    const band = patient.age < 30 ? bands[0] : patient.age < 45 ? bands[1] : patient.age < 60 ? bands[2] : patient.age < 75 ? bands[3] : bands[4];
    counts.set(band, (counts.get(band) ?? 0) + 1);
  }
  return bands.map((name) => ({ name, value: counts.get(name) ?? 0 }));
}

export function auditActivityByDay(logs: AuditLog[], days = 7): DistributionPoint[] {
  const now = new Date();
  const buckets = Array.from({ length: days }, (_, index) => {
    const date = new Date(now);
    date.setDate(now.getDate() - (days - index - 1));
    date.setHours(0, 0, 0, 0);
    return { key: date.toISOString().slice(0, 10), name: date.toLocaleDateString(undefined, { weekday: "short" }), value: 0 };
  });
  const byDate = new Map(buckets.map((bucket) => [bucket.key, bucket]));
  for (const log of logs) {
    const key = new Date(log.createdAt).toISOString().slice(0, 10);
    const bucket = byDate.get(key);
    if (bucket) bucket.value += 1;
  }
  return buckets.map(({ name, value }) => ({ name, value }));
}

export function trialPhaseCounts(trials: TrialResponse[]): DistributionPoint[] {
  return countBy(trials, (trial) => trial.phase);
}

export function trialStatusCounts(trials: TrialResponse[]): DistributionPoint[] {
  return countBy(trials, (trial) => trial.status);
}