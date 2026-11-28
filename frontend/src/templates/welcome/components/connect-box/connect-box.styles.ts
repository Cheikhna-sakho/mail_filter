import { card, cardTitle, primaryButton } from "../../welcome.styles";

const input =
  "w-full rounded-md border border-black/15 bg-transparent px-3 py-2 dark:border-white/20";
const soon =
  "rounded-md border border-black/10 bg-black/5 px-4 py-2.5 text-sm opacity-70 dark:border-white/15 dark:bg-white/10";

const styles = {
  card,
  title: cardTitle,
  form: "flex flex-col gap-4",
  serverRow: "grid gap-4 sm:grid-cols-[1fr_7rem]",
  row: "grid gap-4 sm:grid-cols-2",
  field: "flex flex-col gap-1.5 text-sm font-medium",
  input,
  buttons: "flex flex-wrap items-center gap-3",
  submit: primaryButton,
  soon,
  note: "text-xs opacity-70",
  error: "text-sm text-red-700 dark:text-red-300",
  accounts: "flex flex-col gap-1 text-sm",
  ok: "text-green-700 dark:text-green-400",
  pending: "opacity-70",
  failed: "text-red-700 dark:text-red-300",
};

export default styles;
