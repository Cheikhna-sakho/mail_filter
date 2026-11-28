import type { Folder } from "@/api/types/Label";
import { interpolate } from "@/utils/content";
import { WELCOME_CONTENT } from "../../content";
import { folderKey, type FolderChoice } from "../../useWelcome";
import styles from "./folder-list.styles";

const content = WELCOME_CONTENT.folders;
const CHOICES: FolderChoice[] = ["contact", "topic", "ignore"];

type Props = {
  folders: Folder[];
  hasMailbox: boolean;
  severalMailboxes: boolean;
  choiceOf: (folder: Folder) => FolderChoice;
  onChoose: (folder: Folder, choice: FolderChoice) => void;
};

// Step 2: for each existing folder, is it a contact, a topic, or left aside?
export default function FolderList({ folders, hasMailbox, severalMailboxes, choiceOf, onChoose }: Props) {
  return (
    <section className={styles.card}>
      <h2 className={styles.title}>{content.title}</h2>
      <p className={styles.intro}>{content.intro}</p>
      {folders.length === 0 && (
        <p className={styles.empty}>{hasMailbox ? content.none : content.noMailbox}</p>
      )}
      {folders.length > 0 && (
        <ul className={styles.list}>
          {folders.map((f) => (
            <li key={folderKey(f)} className={styles.row}>
              <span className={styles.name}>
                {f.folder}
                {severalMailboxes && <span className={styles.account}>{f.account}</span>}
              </span>
              <span className={styles.count}>{interpolate(content.count, { count: f.mail_count })}</span>
              {f.label_id !== null ? (
                <span className={styles.imported}>{content.imported}</span>
              ) : (
                <select
                  aria-label={interpolate(content.choiceLabel, { folder: f.folder })}
                  value={choiceOf(f)}
                  onChange={(e) => onChoose(f, e.target.value as FolderChoice)}
                  className={styles.select}
                >
                  {CHOICES.map((c) => (
                    <option key={c} value={c}>
                      {content.choice[c]}
                    </option>
                  ))}
                </select>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
