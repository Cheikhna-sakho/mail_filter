"use client";

import Link from "next/link";
import MailList from "./components/mail-list/MailList";
import MailPagination from "./components/mail-pagination/MailPagination";
import MailSearch from "./components/mail-search/MailSearch";
import SyncButton from "./components/sync-button/SyncButton";
import { MAILS_CONTENT as content } from "./content";
import styles from "./mails.styles";
import { useFirstRun } from "./useFirstRun";
import { useMails } from "./useMails";

// Home screen: every mail, by date.
export default function Mails() {
  useFirstRun();
  const { data, noMailbox, error, search, searchMails, page, setPage, pageCount, load } = useMails();

  return (
    <div className={styles.page}>
      <div className={styles.header}>
        <h1 className={styles.title}>{content.title}</h1>
        <SyncButton onFinished={load} />
      </div>

      <MailSearch onSearch={searchMails} />

      {error && <p className={styles.error}>{error}</p>}

      {noMailbox && (
        <p className={styles.noMailbox}>
          {content.noMailbox}{" "}
          <Link href="/settings" className={styles.link}>
            {content.addMailbox}
          </Link>
        </p>
      )}

      {data && data.total === 0 && !noMailbox && (
        <p className={styles.empty}>{search ? content.noMatch : content.empty}</p>
      )}

      {data && <MailList mails={data.mails} />}

      {data && data.total > data.page_size && (
        <MailPagination page={page} pageCount={pageCount} total={data.total} onPage={setPage} />
      )}
    </div>
  );
}
