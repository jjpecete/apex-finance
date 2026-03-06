import type { LiveCalendarEvent } from "@/api/types";
import { cn, formatDate, formatTime, impactColor } from "@/lib/utils";

/** Map currency/country codes → flag emoji */
const COUNTRY_FLAGS: Record<string, string> = {
  US: "\uD83C\uDDFA\uD83C\uDDF8",
  USD: "\uD83C\uDDFA\uD83C\uDDF8",
  EU: "\uD83C\uDDEA\uD83C\uDDFA",
  EUR: "\uD83C\uDDEA\uD83C\uDDFA",
  GB: "\uD83C\uDDEC\uD83C\uDDE7",
  GBP: "\uD83C\uDDEC\uD83C\uDDE7",
  JP: "\uD83C\uDDEF\uD83C\uDDF5",
  JPY: "\uD83C\uDDEF\uD83C\uDDF5",
  CA: "\uD83C\uDDE8\uD83C\uDDE6",
  CAD: "\uD83C\uDDE8\uD83C\uDDE6",
  AU: "\uD83C\uDDE6\uD83C\uDDFA",
  AUD: "\uD83C\uDDE6\uD83C\uDDFA",
  NZ: "\uD83C\uDDF3\uD83C\uDDFF",
  NZD: "\uD83C\uDDF3\uD83C\uDDFF",
  CH: "\uD83C\uDDE8\uD83C\uDDED",
  CHF: "\uD83C\uDDE8\uD83C\uDDED",
  CN: "\uD83C\uDDE8\uD83C\uDDF3",
  CNY: "\uD83C\uDDE8\uD83C\uDDF3",
  DE: "\uD83C\uDDE9\uD83C\uDDEA",
  FR: "\uD83C\uDDEB\uD83C\uDDF7",
};

/** Only show EUR/USD events by default (EUR_USD platform) */
const RELEVANT_COUNTRIES = new Set(["EUR", "USD", "EU", "US"]);

function countryFlag(code: string): string {
  return COUNTRY_FLAGS[code.toUpperCase()] ?? code;
}

function impactBadgeClasses(impact: string): string {
  switch (impact) {
    case "High":
      return "bg-destructive/15 text-destructive";
    case "Medium":
      return "bg-warning/15 text-warning";
    case "Low":
    default:
      return "bg-muted text-muted-foreground";
  }
}

interface CalendarTableProps {
  events: LiveCalendarEvent[];
  impactFilter: string | null;
}

export function CalendarTable({ events, impactFilter }: CalendarTableProps) {
  const relevant = events.filter((e) =>
    RELEVANT_COUNTRIES.has(e.country.toUpperCase()),
  );
  const filtered =
    impactFilter != null
      ? relevant.filter((e) => e.impact === impactFilter)
      : relevant;

  if (filtered.length === 0) {
    return (
      <p className="py-4 text-center text-xs text-muted-foreground">
        No calendar events
      </p>
    );
  }

  return (
    <div className="max-h-64 overflow-auto">
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-card">
          <tr className="border-b border-border text-left text-muted-foreground">
            <th className="px-2 py-1.5 font-medium">Date/Time</th>
            <th className="px-2 py-1.5 font-medium">Country</th>
            <th className="px-2 py-1.5 font-medium">Event</th>
            <th className="px-2 py-1.5 font-medium">Impact</th>
            <th className="px-2 py-1.5 text-right font-medium">Forecast</th>
            <th className="px-2 py-1.5 text-right font-medium">Previous</th>
          </tr>
        </thead>
        <tbody>
          {filtered.map((event, idx) => (
            <tr
              key={`${event.date}-${event.title}-${idx}`}
              className="border-b border-border/50 hover:bg-muted/30"
            >
              <td className="whitespace-nowrap px-2 py-1.5 tabular-nums text-muted-foreground">
                {formatDate(event.date)}{" "}
                <span className="text-foreground">{formatTime(event.date)}</span>
              </td>
              <td className="px-2 py-1.5">
                <span title={event.country}>{countryFlag(event.country)}</span>
              </td>
              <td className="max-w-[200px] truncate px-2 py-1.5 text-foreground">
                {event.title}
              </td>
              <td className="px-2 py-1.5">
                <span
                  className={cn(
                    "inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold",
                    impactBadgeClasses(event.impact),
                  )}
                >
                  {event.impact}
                </span>
              </td>
              <td
                className={cn(
                  "whitespace-nowrap px-2 py-1.5 text-right tabular-nums",
                  impactColor(event.impact),
                )}
              >
                {event.forecast || "\u2014"}
              </td>
              <td className="whitespace-nowrap px-2 py-1.5 text-right tabular-nums text-muted-foreground">
                {event.previous || "\u2014"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
