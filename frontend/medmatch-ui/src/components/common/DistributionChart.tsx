import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import ChartCard from "./ChartCard";

export interface DistributionPoint {
  name: string;
  value: number;
}

const palette = ["#047857", "#10b981", "#34d399", "#6ee7b7", "#a7f3d0", "#0f766e"];

export default function DistributionChart({
  title,
  subtitle,
  data,
  variant = "bar",
  emptyMessage = "There is no data to chart yet.",
}: {
  title: string;
  subtitle?: string;
  data: DistributionPoint[];
  variant?: "bar" | "donut";
  emptyMessage?: string;
}) {
  const populated = data.filter((point) => point.value > 0);

  return (
    <ChartCard title={title} subtitle={subtitle}>
      {populated.length === 0 ? (
        <div className="grid h-52 place-items-center rounded-xl border border-dashed border-border bg-surface-alt px-6 text-center text-sm text-text-muted">
          {emptyMessage}
        </div>
      ) : variant === "donut" ? (
        <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
          <div className="h-52 min-w-0" role="img" aria-label={`${title} distribution chart`}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={populated} dataKey="value" nameKey="name" innerRadius={55} outerRadius={82} paddingAngle={3}>
                  {populated.map((point, index) => <Cell key={point.name} fill={palette[index % palette.length]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <ul className="space-y-2 text-sm">
            {populated.map((point, index) => (
              <li key={point.name} className="flex items-center gap-2 text-text-muted">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: palette[index % palette.length] }} />
                <span>{point.name}</span><strong className="ml-auto text-text">{point.value}</strong>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="h-52 min-w-0" role="img" aria-label={`${title} bar chart`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={populated} margin={{ top: 8, right: 8, left: -20, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} interval={0} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
              <Tooltip cursor={{ fill: "#ecfdf5" }} />
              <Bar dataKey="value" fill={palette[0]} radius={[6, 6, 0, 0]} maxBarSize={42} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  );
}