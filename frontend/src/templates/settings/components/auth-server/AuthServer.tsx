import type { Account } from "@/api/types/Account";
import { interpolate } from "@/utils/content";
import { SETTINGS_CONTENT } from "../../content";
import styles from "./auth-server.styles";

const content = SETTINGS_CONTENT.authServer;

type Props = {
  account: Account;
  // a server name to confirm or change it, null to take the confirmation back
  onChoose: (server: string | null) => void;
};

// The authentication server of a mailbox: what the app detected, what the user confirmed.
// The app never confirms on its own.
export default function AuthServer({ account, onChoose }: Props) {
  const detected = account.auth_server_detected;

  function change() {
    const server = prompt(content.prompt, account.auth_server ?? detected ?? "");
    if (server && server.trim()) onChoose(server.trim());
  }

  return (
    <div className={styles.block}>
      <div className={styles.title}>{content.title}</div>
      <div className={styles.row}>
        {account.auth_server ? (
          <span className={styles.confirmed}>
            {interpolate(content.confirmed, { server: account.auth_server })}
          </span>
        ) : detected ? (
          <>
            <span className={styles.pending}>
              {interpolate(content.detected, {
                server: detected,
                count: account.auth_server_detected_mails,
                total: account.auth_server_mails,
              })}
            </span>
            <button onClick={() => onChoose(detected)} className={styles.confirm}>
              {content.confirm}
            </button>
          </>
        ) : (
          <span className={styles.pending}>
            {account.auth_server_mails > 0 ? content.noName : content.notRead}
          </span>
        )}
        <button onClick={change} className={styles.link}>
          {content.change}
        </button>
        {account.auth_server && (
          <button onClick={() => onChoose(null)} className={styles.link}>
            {content.remove}
          </button>
        )}
      </div>
      <p className={styles.help}>{content.help}</p>
    </div>
  );
}
