import type { Metadata } from "next";
import { SHARED_CONTENT } from "@/constants/content";
import MainLayout from "@/layouts/main-layout/MainLayout";
import styles from "@/layouts/main-layout/main-layout.styles";
import "./globals.css";

export const metadata: Metadata = {
  title: SHARED_CONTENT.app.name,
  description: SHARED_CONTENT.app.description,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="fr" className={styles.html}>
      <body className={styles.body}>
        <MainLayout>{children}</MainLayout>
      </body>
    </html>
  );
}
