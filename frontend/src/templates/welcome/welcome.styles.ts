export const card =
  "flex flex-col gap-4 rounded-xl border border-black/10 bg-white p-6 dark:border-white/15 dark:bg-white/5";
export const cardTitle = "text-lg font-semibold";
export const cardIntro = "text-sm opacity-70";
export const primaryButton =
  "rounded-md bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50";

const styles = {
  page: "mx-auto flex max-w-3xl flex-col gap-6",
  heading: "flex flex-col gap-2",
  title: "text-3xl font-semibold",
  intro: "text-sm opacity-80",
  error: "rounded-md bg-red-500/10 px-3 py-2 text-sm text-red-700 dark:text-red-300",
  actions: "flex flex-wrap items-center gap-4",
  submit: primaryButton,
  skip: "text-sm underline opacity-70 hover:opacity-100",
  footnote: "text-sm opacity-70",
  result: `${card} border-green-600/30`,
  resultTitle: cardTitle,
  resultSummary: "text-sm",
  resultLink: `${primaryButton} self-start`,
};

export default styles;
