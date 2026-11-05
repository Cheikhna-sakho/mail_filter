/**
 * Text content of the `mails` template.
 * Convention: one file per template, pure `as const` data,
 * interpolation through `@/utils/content` (`{x}` placeholders).
 */
export const MAILS_CONTENT = {
  title: "Mails par date",
  noMailbox: "Aucune boîte connectée.",
  addMailbox: "Ajouter une boîte mail",
  noMatch: "Aucun mail ne correspond.",
  empty: "Aucun mail pour l'instant.",

  search: {
    placeholder: "Rechercher (objet, expéditeur, texte)…",
    submit: "Rechercher",
  },

  sync: {
    button: "Synchroniser",
    running: "Synchronisation…",
    last: "Dernière synchro : {date}",
    lastWithErrors: "Dernière synchro : {date} ({count} boîte(s) en erreur)",
  },

  list: {
    unknownSender: "(expéditeur inconnu)",
    noSubject: "(sans objet)",
  },

  pagination: {
    newer: "← Plus récents",
    older: "Plus anciens →",
    status: "Page {page} sur {pageCount} · {total} mails",
  },
} as const;
