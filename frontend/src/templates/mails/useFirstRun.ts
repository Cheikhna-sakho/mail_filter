"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import labelsApi from "@/api/labels.api";
import { WELCOME_DONE_KEY } from "@/templates/welcome/content";

// First run: no label exists yet and the user has neither gone through the welcome screen
// nor skipped it → the home page sends them there. An API error changes nothing here: the
// mails screen shows it.
export function useFirstRun() {
  const router = useRouter();

  useEffect(() => {
    if (localStorage.getItem(WELCOME_DONE_KEY)) return;
    let cancelled = false;
    labelsApi
      .getAll()
      .then((labels) => {
        if (!cancelled && labels.length === 0) router.replace("/welcome");
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [router]);
}
