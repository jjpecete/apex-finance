import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { LiveCalendarEvent } from "@/api/types";

interface CalendarResponse {
  events: LiveCalendarEvent[];
}

export function useCalendar() {
  const query = useQuery<LiveCalendarEvent[]>({
    queryKey: ["calendar"],
    queryFn: () =>
      get<CalendarResponse>("/api/macro/calendar/live").then(
        (r) => r.events ?? [],
      ),
    refetchInterval: 300_000,
  });

  return {
    data: query.data ?? [],
    error: query.error,
    isLoading: query.isLoading,
  };
}
