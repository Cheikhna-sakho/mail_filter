import type { Account } from "@/api/types/Account";
import { interpolate } from "@/utils/content";
import { formatDateTime } from "@/utils/date";
import { SETTINGS_CONTENT } from "../../content";
import AuthServer from "../auth-server/AuthServer";
import styles from "./account-list.styles";

const content = SETTINGS_CONTENT.list;

type Props = {
  accounts: Account[];
  error: string | null;
  onRemove: (account: Account) => void;
  onAuthServer: (account: Account, server: string | null) => void;
};

export default function AccountList({ accounts, error, onRemove, onAuthServer }: Props) {
  return (
    <section className={styles.section}>
      <h1 className={styles.title}>{content.title}</h1>
      {error && <p className={styles.error}>{error}</p>}
      {accounts.length === 0 && !error && <p className={styles.empty}>{content.empty}</p>}
      <ul className={styles.list}>
        {accounts.map((a) => (
          <li key={a.id} className={styles.item}>
            <div className={styles.body}>
              <div className={styles.name}>{a.name}</div>
              <div className={styles.details}>
                {interpolate(content.details, {
                  address: a.address,
                  server: a.server ?? "",
                  count: a.mail_count,
                  lastSync: formatDateTime(a.last_sync),
                })}
              </div>
              {a.error && <div className={styles.error}>{a.error}</div>}
              <AuthServer account={a} onChoose={(server) => onAuthServer(a, server)} />
            </div>
            <div className={styles.actions}>
              <span className={styles.status[a.status]}>{content.status[a.status]}</span>
              <button onClick={() => onRemove(a)} className={styles.remove}>
                {content.remove}
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
