import { cn } from "@/lib/utils";

interface RegimeBadgeProps {
  regime: string;
}

function badgeClasses(regime: string): string {
  switch (regime.toLowerCase()) {
    case "trending":
      return "bg-trending/15 text-trending border-trending/30";
    case "ranging":
      return "bg-ranging/15 text-ranging border-ranging/30";
    case "volatile":
      return "bg-volatile/15 text-volatile border-volatile/30";
    case "uncertain":
    default:
      return "bg-uncertain/15 text-uncertain border-uncertain/30";
  }
}

export function RegimeBadge({ regime }: RegimeBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold uppercase tracking-wide",
        badgeClasses(regime),
      )}
    >
      {regime}
    </span>
  );
}
