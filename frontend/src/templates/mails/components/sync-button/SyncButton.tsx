"use client";

import type { SyncStatus } from "@/api/types/Sync";
import { interpolate } from "@/utils/content";
import { formatDateTime } from "@/utils/date";
import { MAILS_CONTENT } from "../../content";
import { useSync } from "./useSync";

const styles = {
  container: "flex items-center gap-3 text-sm",
  status: "opacity-70",
  button:
    "rounded-md border border-black/15 px-3 py-1.5 hover:bg-black/5 disabled:opacity-50 dark:border-white/20 dark:hover:bg-white/10",
};

const content = MAILS_CONTENT.sync;

function statusText(status: SyncStatus | null): string {
  if (status?.running) return content.running;
  if (!status?.finished_at) return "";
  const date = formatDateTime(status.finished_at);
  return status.errors
    ? interpolate(content.lastWithErrors, { date, count: status.errors })
    : interpolate(content.last, { date });
}

export default function SyncButton({ onFinished }: { onFinished: () => void }) {
  const { status, error, sync } = useSync(onFinished);

  return (
    <div className={styles.container}>
      <span className={styles.status}>{error ?? statusText(status)}</span>
      <button onClick={sync} disabled={status?.running} className={styles.button}>
        {content.button}
      </button>
    </div>
  );
}
