import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { autoValueApi } from "../api/client";
import type { HealthResponse } from "../api/types";

export interface BackendHealthState {
  status: "checking" | "online" | "offline";
  health: HealthResponse | null;
  error: string | null;
  lastCheckedAt: string | null;
  refresh: () => void;
}

export function useBackendHealth(): BackendHealthState {
  const [status, setStatus] = useState<"checking" | "online" | "offline">(
    "checking"
  );
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    setStatus("checking");
    try {
      const data = await autoValueApi.getHealth(signal);
      setHealth(data);
      setError(null);
      setStatus("online");
      setLastCheckedAt(new Date().toLocaleTimeString());
    } catch (err) {
      if (signal?.aborted) {
        return;
      }
      setHealth(null);
      setStatus("offline");
      setError(err instanceof Error ? err.message : "Backend unreachable");
      setLastCheckedAt(new Date().toLocaleTimeString());
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);
    const interval = window.setInterval(() => {
      void checkHealth();
    }, 30000);
    return () => {
      controller.abort();
      window.clearInterval(interval);
    };
  }, [checkHealth]);

  return {
    status,
    health,
    error,
    lastCheckedAt,
    refresh: () => {
      void checkHealth();
    },
  };
}

interface BackendStatusBadgeProps {
  healthState: BackendHealthState;
}

export function BackendStatusBadge({ healthState }: BackendStatusBadgeProps) {
  const { status, health, error, refresh } = healthState;

  const badgeTone =
    status === "online"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
      : status === "offline"
      ? "border-rose-200 bg-rose-50 text-rose-800"
      : "border-slate-200 bg-slate-100 text-slate-700";

  const dotTone =
    status === "online"
      ? "bg-emerald-500"
      : status === "offline"
      ? "bg-rose-500"
      : "bg-slate-400";

  const label =
    status === "online"
      ? health?.perception_configured
        ? "API Connected · GPU/YOLO Ready"
        : "API Connected · CPU Mode"
      : status === "offline"
      ? "Backend Offline"
      : "Checking API...";

  return (
    <div className="flex items-center gap-2">
      <div
        title={error ?? `API status checked at ${healthState.lastCheckedAt ?? "now"}`}
        className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${badgeTone}`}
      >
        <span className={`h-2 w-2 rounded-full ${dotTone}`} />
        <span>{label}</span>
      </div>
      <button
        type="button"
        onClick={refresh}
        title="Re-check /api/health"
        aria-label="Refresh backend connection status"
        className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900"
      >
        <RefreshCw className={`h-3.5 w-3.5 ${status === "checking" ? "animate-spin" : ""}`} />
      </button>
    </div>
  );
}
