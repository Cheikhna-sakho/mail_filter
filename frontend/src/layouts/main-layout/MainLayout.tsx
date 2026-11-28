import Link from "next/link";
import { SHARED_CONTENT } from "@/constants/content";
import styles from "./main-layout.styles";

const content = SHARED_CONTENT;

export default function MainLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className={styles.header}>
        <nav className={styles.nav}>
          <Link href="/" className={styles.brand}>
            {content.app.name}
          </Link>
          <Link href="/" className={styles.link}>
            {content.nav.mails}
          </Link>
          <Link href="/welcome" className={styles.link}>
            {content.nav.welcome}
          </Link>
          <Link href="/settings" className={styles.link}>
            {content.nav.settings}
          </Link>
        </nav>
      </header>
      <main className={styles.content}>{children}</main>
    </>
  );
}
