import { SHARED_CONTENT } from "@/constants/content";

const content = SHARED_CONTENT.date;

const dayFormat = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const timeFormat = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });
const dateTimeFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" });

export function dayLabel(iso: string | null): string {
  if (!iso) return content.none;
  const d = new Date(iso);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (d.toDateString() === today.toDateString()) return content.today;
  if (d.toDateString() === yesterday.toDateString()) return content.yesterday;
  const text = dayFormat.format(d);
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const formatTime = (iso: string | null) => (iso ? timeFormat.format(new Date(iso)) : "");
export const formatDateTime = (iso: string | null) => (iso ? dateTimeFormat.format(new Date(iso)) : content.never);
