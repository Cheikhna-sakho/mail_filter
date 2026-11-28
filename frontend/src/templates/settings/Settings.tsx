"use client";

import AccountForm from "./components/account-form/AccountForm";
import AccountList from "./components/account-list/AccountList";
import { useAccounts } from "./useAccounts";

const styles = {
  page: "flex flex-col gap-8",
};

// Settings screen: connected mailboxes and adding a mailbox.
export default function Settings() {
  const { accounts, error, load, remove, setAuthServer } = useAccounts();

  return (
    <div className={styles.page}>
      <AccountList accounts={accounts} error={error} onRemove={remove} onAuthServer={setAuthServer} />
      <AccountForm onAdded={load} />
    </div>
  );
}
