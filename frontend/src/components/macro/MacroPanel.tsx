import { useState } from "react";
import { Calendar } from "lucide-react";
import { useCalendar } from "@/api/hooks/useCalendar";
import { MacroContext } from "@/components/macro/MacroContext";
import { CalendarFilters } from "@/components/macro/CalendarFilters";
import { CalendarTable } from "@/components/macro/CalendarTable";
import { NewsFeed } from "@/components/macro/NewsFeed";

export function MacroPanel() {
  const [impactFilter, setImpactFilter] = useState<string | null>(null);
  const { data: calendarEvents, isLoading: calendarLoading } = useCalendar();

  return (
    <div className="flex flex-col gap-3">
      {/* Macro indicators */}
      <MacroContext />

      {/* Economic calendar */}
      <div className="flex flex-col rounded-lg border border-border bg-card p-4">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Calendar className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-semibold text-foreground">
              Economic Calendar
            </h2>
          </div>
          <CalendarFilters selected={impactFilter} onSelect={setImpactFilter} />
        </div>

        {calendarLoading ? (
          <p className="py-4 text-center text-xs text-muted-foreground">
            Loading calendar...
          </p>
        ) : (
          <CalendarTable events={calendarEvents} impactFilter={impactFilter} />
        )}
      </div>

      {/* News feed */}
      <NewsFeed />
    </div>
  );
}
