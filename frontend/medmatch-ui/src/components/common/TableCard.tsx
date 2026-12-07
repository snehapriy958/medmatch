import type { ReactNode } from "react";

interface TableCardProps {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}

export default function TableCard({
  title,
  action,
  children,
  className = "",
  bodyClassName = "max-h-[calc(100vh-260px)] overflow-y-auto",
}: TableCardProps) {
  return (
    <div className={`overflow-hidden rounded-xl border border-border bg-surface shadow-sm ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
        <h2 className="text-sm font-semibold text-text">{title}</h2>
        {action}
      </div>
      <div className={`overflow-x-auto ${bodyClassName}`}>{children}</div>
    </div>
  );
}
