"use client";

import { useCallback, useEffect, useState } from "react";
import accountsApi from "@/api/accounts.api";
import labelsApi from "@/api/labels.api";
import type { Account } from "@/api/types/Account";
import type { DefaultLabel, Folder, LabelType, OnboardingResult } from "@/api/types/Label";
import { TICKED_BY_DEFAULT, WELCOME_CONTENT, WELCOME_DONE_KEY } from "./content";

const REFRESH_MS = 5000; // follows the initial import: folders appear as their mails arrive

export type FolderChoice = LabelType | "ignore";

export const folderKey = (f: Folder) => `${f.account_id}|${f.folder}`;

// The label name of a folder: its last path segment ("INBOX.Famille", "Dossiers/Famille" → "Famille").
export const folderLabelName = (folder: string) =>
  folder.replace(/^INBOX[./]/i, "").split("/").pop()?.trim() || folder;

// Welcome screen: connected mailboxes, their existing folders, the default labels, and the
// choices of the user until they are sent in one request.
export function useWelcome() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [folders, setFolders] = useState<Folder[]>([]);
  const [defaults, setDefaults] = useState<DefaultLabel[]>([]);
  const [folderChoices, setFolderChoices] = useState<Record<string, FolderChoice>>({});
  const [ticked, setTicked] = useState<Set<string>>(new Set(TICKED_BY_DEFAULT));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<OnboardingResult | null>(null);

  const load = useCallback(async () => {
    try {
      const [a, f, d] = await Promise.all([
        accountsApi.getAll(),
        labelsApi.getFolders(),
        labelsApi.getDefaults(),
      ]);
      setAccounts(a);
      setFolders(f);
      setDefaults(d);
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

  // A folder is ignored until the user says what it is: its mails become examples, so a
  // wrong guess would teach the wrong thing.
  const choiceOf = (f: Folder): FolderChoice => folderChoices[folderKey(f)] ?? "ignore";

  const chooseFolder = (f: Folder, choice: FolderChoice) =>
    setFolderChoices({ ...folderChoices, [folderKey(f)]: choice });

  const toggleDefault = (key: string) => {
    const next = new Set(ticked);
    if (!next.delete(key)) next.add(key);
    setTicked(next);
  };

  const markDone = () => localStorage.setItem(WELCOME_DONE_KEY, "1");

  async function submit() {
    const chosenFolders = folders
      .filter((f) => f.label_id === null && choiceOf(f) !== "ignore")
      .map((f) => ({
        account_id: f.account_id,
        folder: f.folder,
        type: choiceOf(f) as LabelType,
        name: folderLabelName(f.folder),
      }));
    const chosenDefaults = defaults
      .filter((d) => d.label_id === null && ticked.has(d.key))
      .map((d) => ({ key: d.key }));
    if (chosenFolders.length === 0 && chosenDefaults.length === 0) {
      setError(WELCOME_CONTENT.nothingChosen);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      setResult(await labelsApi.onboard({ folders: chosenFolders, defaults: chosenDefaults }));
      markDone();
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return {
    accounts,
    folders,
    defaults,
    ticked,
    choiceOf,
    chooseFolder,
    toggleDefault,
    submit,
    submitting,
    error,
    result,
    load,
    markDone,
  };
}
