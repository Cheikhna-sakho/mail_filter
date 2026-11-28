import Link from "next/link";
import type { DefaultLabel } from "@/api/types/Label";
import { interpolate } from "@/utils/content";
import { WELCOME_CONTENT } from "../../content";
import styles from "./default-labels.styles";

const content = WELCOME_CONTENT.defaults;
const hints: Record<string, string> = content.hints;

type Props = {
  defaults: DefaultLabel[];
  ticked: Set<string>;
  onToggle: (key: string) => void;
};

// Step 3: the usual labels, to tick. One that already exists stays ticked and cannot be undone here.
export default function DefaultLabels({ defaults, ticked, onToggle }: Props) {
  return (
    <section className={styles.card}>
      <h2 className={styles.title}>{content.title}</h2>
      <p className={styles.intro}>{content.intro}</p>
      <div className={styles.grid}>
        {defaults.map((d) => {
          const exists = d.label_id !== null;
          return (
            <label key={d.key} className={styles.item}>
              <input
                type="checkbox"
                checked={exists || ticked.has(d.key)}
                disabled={exists}
                onChange={() => onToggle(d.key)}
                className={styles.checkbox}
              />
              <span>
                <span className={styles.name}>{d.name}</span>
                <span className={styles.hint}>
                  {exists && d.label_name !== d.name
                    ? interpolate(content.exists, { name: d.label_name ?? "" })
                    : (hints[d.key] ?? "")}
                </span>
              </span>
            </label>
          );
        })}
      </div>
      <p className={styles.note}>
        {content.authNote}{" "}
        <Link href="/settings" className={styles.link}>
          {content.authLink}
        </Link>
      </p>
    </section>
  );
}
