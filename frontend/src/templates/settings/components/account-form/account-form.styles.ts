const field = "rounded-md border border-black/15 bg-transparent px-3 py-2 dark:border-white/20";

const styles = {
  section: "flex flex-col gap-3",
  title: "text-lg font-semibold",
  intro: "text-sm opacity-70",
  form: "grid gap-3 sm:grid-cols-[1fr_6rem]",
  field,
  wideField: `${field} sm:col-span-2`,
  error: "text-sm text-red-700 sm:col-span-2 dark:text-red-300",
  submit: "rounded-md bg-foreground px-4 py-2 text-background disabled:opacity-50 sm:col-span-2",
};

export default styles;
