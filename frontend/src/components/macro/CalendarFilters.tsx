import { cn } from "@/lib/utils";

const IMPACT_OPTIONS = [
  { label: "All", value: null },
  { label: "High", value: "High" },
  { label: "Medium", value: "Medium" },
  { label: "Low", value: "Low" },
] as const;

interface CalendarFiltersProps {
  selected: string | null;
  onSelect: (val: string | null) => void;
}

export function CalendarFilters({ selected, onSelect }: CalendarFiltersProps) {
  return (
    <div className="flex items-center gap-1">
      {IMPACT_OPTIONS.map((opt) => {
        const isActive = selected === opt.value;
        return (
          <button
            key={opt.label}
            type="button"
            onClick={() => onSelect(opt.value)}
            className={cn(
              "rounded px-2.5 py-1 text-xs font-medium transition-colors",
              isActive
                ? "bg-primary text-primary-foreground"
                : "bg-muted/50 text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
