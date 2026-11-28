"use client";

import { useState } from "react";
import accountsApi from "@/api/accounts.api";
import { newImapAccountSchema } from "@/api/types/Account";

const EMPTY_FORM = { server: "", port: "993", address: "", password: "", name: "" };

// Input state, validation and submission of the "add a mailbox (IMAP)" form.
// Shared by the settings screen and the welcome screen.
export function useAccountForm(onAdded: () => Promise<void> | void) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const parsed = newImapAccountSchema.safeParse({
      ...form,
      port: form.port.trim() === "" ? 993 : Number(form.port),
      name: form.name.trim() || undefined,
    });
    if (!parsed.success) {
      setError(parsed.error.issues[0].message);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await accountsApi.addImap(parsed.data);
      setForm(EMPTY_FORM);
      await onAdded();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  const update = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [key]: e.target.value });

  return { form, submitting, error, submit, update };
}
