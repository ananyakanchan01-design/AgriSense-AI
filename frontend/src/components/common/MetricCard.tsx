import type { LucideIcon } from "lucide-react";

interface MetricCardProps {
  label: string;
  value: string;
  subtitle?: string;
  icon: LucideIcon;
  badge?: React.ReactNode;
}

export function MetricCard({ label, value, subtitle, icon: Icon, badge }: MetricCardProps) {
  return (
    <div className="card-surface p-5">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-stone-500">
          {label}
        </span>
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sage-50 text-forest-700">
          <Icon className="h-4 w-4" />
        </div>
      </div>
      <div className="mt-3 flex items-baseline justify-between gap-2">
        <p className="text-2xl font-semibold tracking-tight text-stone-900">{value}</p>
        {badge}
      </div>
      {subtitle && <p className="mt-1.5 text-xs text-stone-600">{subtitle}</p>}
    </div>
  );
}
