"use client";

import { useCallback, useEffect, useState } from "react";
import accountsApi from "@/api/accounts.api";
import mailsApi from "@/api/mails.api";
import type { MailPage } from "@/api/types/Mail";

const REFRESH_MS = 60_000; // the background sync runs every 5 minutes on the backend

// Data of the date view: page of mails, search, pagination, periodic refresh.
export function useMails() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<MailPage | null>(null);
  const [noMailbox, setNoMailbox] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [result, accounts] = await Promise.all([mailsApi.getAll({ q: search, page }), accountsApi.getAll()]);
      setData(result);
      setNoMailbox(accounts.length === 0);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [search, page]);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [load]);

  const searchMails = (text: string) => {
    setPage(1);
    setSearch(text);
  };

  const pageCount = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return { data, noMailbox, error, search, searchMails, page, setPage, pageCount, load };
}
