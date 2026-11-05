"use client";

import { useEffect, useRef, useState } from "react";
import syncApi from "@/api/sync.api";
import type { SyncStatus } from "@/api/types/Sync";

// Starts the sync, then polls its status until it finishes.
export function useSync(onFinished: () => void) {
  const [status, setStatus] = useState<SyncStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const polling = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    syncApi.getStatus().then(setStatus).catch(() => setStatus(null));
    return () => {
      if (polling.current) clearInterval(polling.current);
    };
  }, []);

  async function sync() {
    setError(null);
    try {
      setStatus(await syncApi.start());
    } catch (e) {
      setError((e as Error).message);
      return;
    }
    if (polling.current) clearInterval(polling.current);
    polling.current = setInterval(async () => {
      try {
        const current = await syncApi.getStatus();
        setStatus(current);
        if (!current.running) {
          if (polling.current) clearInterval(polling.current);
          onFinished();
        }
      } catch (e) {
        if (polling.current) clearInterval(polling.current);
        setError((e as Error).message);
      }
    }, 1000);
  }

  return { status, error, sync };
}
