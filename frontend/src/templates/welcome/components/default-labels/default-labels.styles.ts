import { card, cardIntro, cardTitle } from "../../welcome.styles";

const styles = {
  card,
  title: cardTitle,
  intro: cardIntro,
  grid: "grid gap-3 sm:grid-cols-2 md:grid-cols-3",
  item: "flex cursor-pointer items-start gap-3 rounded-lg border border-black/10 px-4 py-3 dark:border-white/15",
  checkbox: "mt-1 size-4 shrink-0 accent-blue-600",
  name: "block font-medium",
  hint: "block text-xs opacity-70",
  note: "text-xs opacity-70",
  link: "underline",
};

export default styles;
