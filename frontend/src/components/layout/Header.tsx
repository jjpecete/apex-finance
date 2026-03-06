import { Activity } from "lucide-react";
import { ConnectionStatus } from "@/components/layout/ConnectionStatus";

export function Header() {
  return (
    <header className="flex h-14 items-center justify-between border-b border-border bg-card px-4">
      <div className="flex items-center gap-3">
        <Activity className="h-6 w-6 text-primary" />
        <div className="flex items-baseline gap-2">
          <h1 className="text-lg font-bold tracking-tight text-foreground">
            APEX
          </h1>
          <span className="text-sm text-muted-foreground">
            Command Center
          </span>
        </div>
      </div>

      <ConnectionStatus />
    </header>
  );
}
