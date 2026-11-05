"use client";

import { useState } from "react";
import { MAILS_CONTENT } from "../../content";

const styles = {
  form: "flex gap-2",
  input: "flex-1 rounded-md border border-black/15 bg-transparent px-3 py-2 dark:border-white/20",
  button: "rounded-md bg-foreground px-4 py-2 text-background",
};

const content = MAILS_CONTENT.search;

export default function MailSearch({ onSearch }: { onSearch: (text: string) => void }) {
  const [input, setInput] = useState("");

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSearch(input.trim());
      }}
      className={styles.form}
    >
      <input
        type="search"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        placeholder={content.placeholder}
        className={styles.input}
      />
      <button className={styles.button}>{content.submit}</button>
    </form>
  );
}
