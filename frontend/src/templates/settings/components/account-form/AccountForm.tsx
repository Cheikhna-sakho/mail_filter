"use client";

import { useAccountForm } from "@/hooks/useAccountForm";
import { KNOWN_SERVERS, SETTINGS_CONTENT } from "../../content";
import styles from "./account-form.styles";

const content = SETTINGS_CONTENT.form;

export default function AccountForm({ onAdded }: { onAdded: () => Promise<void> | void }) {
  const { form, submitting, error, submit, update } = useAccountForm(onAdded);

  return (
    <section className={styles.section}>
      <h2 className={styles.title}>{content.title}</h2>
      <p className={styles.intro}>{content.intro}</p>
      <form onSubmit={submit} className={styles.form}>
        <input required list="known-servers" placeholder={content.server} value={form.server}
          onChange={update("server")} className={styles.field} />
        <datalist id="known-servers">
          {KNOWN_SERVERS.map((s) => (
            <option key={s.host} value={s.host}>
              {s.name}
            </option>
          ))}
        </datalist>
        <input required type="number" min={1} max={65535} placeholder={content.port} value={form.port}
          onChange={update("port")} className={styles.field} />
        <input required type="email" placeholder={content.address} value={form.address}
          onChange={update("address")} className={styles.wideField} />
        <input required type="password" autoComplete="off" placeholder={content.password} value={form.password}
          onChange={update("password")} className={styles.wideField} />
        <input placeholder={content.name} value={form.name}
          onChange={update("name")} className={styles.wideField} />
        {error && <p className={styles.error}>{error}</p>}
        <button disabled={submitting} className={styles.submit}>
          {submitting ? content.submitting : content.submit}
        </button>
      </form>
    </section>
  );
}
