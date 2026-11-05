import { interpolate } from "@/utils/content";
import { MAILS_CONTENT } from "../../content";

const styles = {
  container: "flex items-center justify-center gap-4 text-sm",
  button: "disabled:opacity-40",
};

const content = MAILS_CONTENT.pagination;

type Props = {
  page: number;
  pageCount: number;
  total: number;
  onPage: (page: number) => void;
};

export default function MailPagination({ page, pageCount, total, onPage }: Props) {
  return (
    <div className={styles.container}>
      <button disabled={page <= 1} onClick={() => onPage(page - 1)} className={styles.button}>
        {content.newer}
      </button>
      <span>{interpolate(content.status, { page, pageCount, total })}</span>
      <button disabled={page >= pageCount} onClick={() => onPage(page + 1)} className={styles.button}>
        {content.older}
      </button>
    </div>
  );
}
