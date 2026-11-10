const badge = "rounded px-2 py-0.5 text-xs";

const styles = {
  section: "flex flex-col gap-3",
  title: "text-xl font-semibold",
  error: "text-sm text-red-700 dark:text-red-300",
  empty: "text-sm opacity-70",
  list: "flex flex-col gap-2",
  item: "flex items-start justify-between gap-4 rounded-md border border-black/10 px-3 py-2 dark:border-white/15",
  body: "min-w-0",
  name: "font-medium",
  details: "text-sm opacity-70",
  actions: "flex shrink-0 items-center gap-3",
  status: {
    new: `${badge} bg-black/5 dark:bg-white/10`,
    ok: `${badge} bg-green-500/15`,
    error: `${badge} bg-red-500/15`,
  },
  remove: "text-sm underline opacity-70 hover:opacity-100",
};

export default styles;
