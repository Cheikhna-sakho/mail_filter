"use client";

import Link from "next/link";
import { interpolate } from "@/utils/content";
import ConnectBox from "./components/connect-box/ConnectBox";
import DefaultLabels from "./components/default-labels/DefaultLabels";
import FolderList from "./components/folder-list/FolderList";
import { WELCOME_CONTENT as content } from "./content";
import { useWelcome } from "./useWelcome";
import styles from "./welcome.styles";

// Welcome screen (first connection): connect a mailbox, say what the existing folders are,
// pick the usual labels. Nothing is created before "Importer et commencer".
export default function Welcome() {
  const w = useWelcome();

  return (
    <div className={styles.page}>
      <div className={styles.heading}>
        <h1 className={styles.title}>{content.title}</h1>
        <p className={styles.intro}>{content.intro}</p>
      </div>

      <ConnectBox accounts={w.accounts} onConnected={w.load} />
      <FolderList
        folders={w.folders}
        hasMailbox={w.accounts.length > 0}
        severalMailboxes={w.accounts.length > 1}
        choiceOf={w.choiceOf}
        onChoose={w.chooseFolder}
      />
      <DefaultLabels defaults={w.defaults} ticked={w.ticked} onToggle={w.toggleDefault} />

      {w.error && <p className={styles.error}>{w.error}</p>}

      {w.result ? (
        <section className={styles.result}>
          <h2 className={styles.resultTitle}>{content.result.title}</h2>
          <p className={styles.resultSummary}>
            {interpolate(content.result.summary, {
              labels: w.result.labels_created,
              imported: w.result.mails_imported,
              filed: w.result.filed,
              proposed: w.result.proposed,
            })}
          </p>
          <Link href="/" className={styles.resultLink}>
            {content.result.continue}
          </Link>
        </section>
      ) : (
        <div className={styles.actions}>
          <button onClick={w.submit} disabled={w.submitting} className={styles.submit}>
            {w.submitting ? content.submitting : content.submit}
          </button>
          <Link href="/" onClick={w.markDone} className={styles.skip}>
            {content.skip}
          </Link>
        </div>
      )}

      <p className={styles.footnote}>{content.footnote}</p>
    </div>
  );
}
