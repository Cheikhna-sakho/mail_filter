import type { Mail } from "@/api/types/Mail";
import { dayLabel, formatTime } from "@/utils/date";
import { MAILS_CONTENT } from "../../content";
import styles from "./mail-list.styles";

const content = MAILS_CONTENT.list;

function groupByDay(mails: Mail[]): [string, Mail[]][] {
  const groups = new Map<string, Mail[]>();
  for (const m of mails) {
    const day = dayLabel(m.date);
    groups.set(day, [...(groups.get(day) ?? []), m]);
  }
  return [...groups.entries()];
}

export default function MailList({ mails }: { mails: Mail[] }) {
  return (
    <>
      {groupByDay(mails).map(([day, dayMails]) => (
        <section key={day}>
          <h2 className={styles.day}>{day}</h2>
          <ul className={styles.list}>
            {dayMails.map((m) => (
              <li key={m.id} className={styles.item}>
                <div className={styles.body}>
                  <div className={styles.heading}>
                    <span className={styles.sender} title={m.sender_address}>
                      {m.sender_name || m.sender_address || content.unknownSender}
                    </span>
                    <span className={styles.account}>{m.account}</span>
                  </div>
                  <div className={styles.subject}>{m.subject || content.noSubject}</div>
                  <div className={styles.excerpt}>{m.excerpt}</div>
                </div>
                <time className={styles.time}>{formatTime(m.date)}</time>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
