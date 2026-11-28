import { card, cardIntro, cardTitle } from "../../welcome.styles";

const styles = {
  card,
  title: cardTitle,
  intro: cardIntro,
  empty: "text-sm opacity-70",
  list: "flex flex-col divide-y divide-black/10 border-t border-black/10 dark:divide-white/15 dark:border-white/15",
  row: "flex items-center gap-4 py-3",
  name: "min-w-0 flex-1 truncate font-medium",
  account: "ml-2 text-xs font-normal opacity-60",
  count: "w-24 shrink-0 text-sm opacity-70",
  select: "w-28 shrink-0 rounded-md border border-black/15 bg-transparent px-3 py-2 text-sm dark:border-white/20",
  imported: "w-28 shrink-0 text-sm opacity-60",
};

export default styles;
