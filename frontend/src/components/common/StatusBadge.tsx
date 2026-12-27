import { cn } from "../../utils/format";

export type BadgeTone = "green" | "amber" | "red" | "neutral" | "blue";

interface StatusBadgeProps {
  tone: BadgeTone;
  children: React.ReactNode;
  dot?: boolean;
  className?: string;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  green: "bg-emerald-50 text-emerald-800 ring-1 ring-inset ring-emerald-200",
  amber: "bg-amber-50 text-amber-800 ring-1 ring-inset ring-amber-200",
  red: "bg-red-50 text-red-700 ring-1 ring-inset ring-red-200",
  neutral: "bg-stone-100 text-stone-700 ring-1 ring-inset ring-stone-200",
  blue: "bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-200",
};

const DOT_CLASSES: Record<BadgeTone, string> = {
  green: "bg-emerald-600",
  amber: "bg-amber-500",
  red: "bg-red-500",
  neutral: "bg-stone-400",
  blue: "bg-sky-500",
};

export function StatusBadge({ tone, children, dot = false, className }: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium",
        TONE_CLASSES[tone],
        className
      )}
    >
      {dot && <span className={cn("h-1.5 w-1.5 rounded-full", DOT_CLASSES[tone])} />}
      {children}
    </span>
  );
}
