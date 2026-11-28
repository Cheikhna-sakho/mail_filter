"use client";

import { useCallback, useEffect, useState } from "react";
import accountsApi from "@/api/accounts.api";
import type { Account } from "@/api/types/Account";
import { interpolate } from "@/utils/content";
import { SETTINGS_CONTENT } from "./content";

const REFRESH_MS = 5000; // follows the initial import

// Connected mailboxes: list refreshed periodically, removal of a mailbox, and the
// authentication server the user trusts for each one.
export function useAccounts() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setAccounts(await accountsApi.getAll());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [load]);

  async function remove(account: Account) {
    if (!confirm(interpolate(SETTINGS_CONTENT.list.confirmRemove, { name: account.name }))) return;
    try {
      await accountsApi.remove(account.id);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  // null takes the confirmation back
  async function setAuthServer(account: Account, server: string | null) {
    try {
      await accountsApi.setAuthServer(account.id, server);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return { accounts, error, load, remove, setAuthServer };
}
