"use client";

import type { Account } from "@/api/types/Account";
import { useAccountForm } from "@/hooks/useAccountForm";
import { interpolate } from "@/utils/content";
import { WELCOME_CONTENT } from "../../content";
import styles from "./connect-box.styles";

const content = WELCOME_CONTENT.connect;

type Props = {
  accounts: Account[];
  onConnected: () => Promise<void> | void;
};

// Step 1: connect a mailbox (IMAP), and follow the import of the ones already connected.
export default function ConnectBox({ accounts, onConnected }: Props) {
  const { form, submitting, error, submit, update } = useAccountForm(onConnected);

  return (
    <section className={styles.card}>
      <h2 className={styles.title}>{content.title}</h2>

      {accounts.length > 0 && (
        <ul className={styles.accounts}>
          {accounts.map((a) => (
            <li key={a.id} className={styles[a.status === "ok" ? "ok" : a.status === "error" ? "failed" : "pending"]}>
              {a.status === "error"
                ? interpolate(content.failed, { name: a.name, error: a.error ?? "" })
                : interpolate(a.status === "ok" ? content.connected : content.importing, {
                    name: a.name,
                    count: a.mail_count,
                  })}
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={submit} className={styles.form}>
        <div className={styles.serverRow}>
          <label className={styles.field}>
            {content.server}
            <input required placeholder={content.serverPlaceholder} value={form.server}
              onChange={update("server")} className={styles.input} />
          </label>
          <label className={styles.field}>
            {content.port}
            <input required type="number" min={1} max={65535} value={form.port}
              onChange={update("port")} className={styles.input} />
          </label>
        </div>
        <div className={styles.row}>
          <label className={styles.field}>
            {content.address}
            <input required type="email" placeholder={content.addressPlaceholder} value={form.address}
              onChange={update("address")} className={styles.input} />
          </label>
          <label className={styles.field}>
            {content.password}
            <input required type="password" autoComplete="off" placeholder={content.passwordPlaceholder}
              value={form.password} onChange={update("password")} className={styles.input} />
          </label>
        </div>
        {error && <p className={styles.error}>{error}</p>}
        <div className={styles.buttons}>
          <button disabled={submitting} className={styles.submit}>
            {submitting ? content.submitting : content.submit}
          </button>
          <button type="button" disabled className={styles.soon}>
            {content.gmailSoon}
          </button>
          <button type="button" disabled className={styles.soon}>
            {content.outlookSoon}
          </button>
        </div>
        <p className={styles.note}>{content.note}</p>
      </form>
    </section>
  );
}
