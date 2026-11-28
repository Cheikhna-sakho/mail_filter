/**
 * Shared text content (layout, dates, API errors).
 * Texts that belong to one screen live in the `content.ts` of its template —
 * here only what is reused everywhere.
 */
export const SHARED_CONTENT = {
  app: {
    name: "Tri des mails",
    description: "Toutes tes boîtes mail au même endroit, en lecture seule.",
  },

  nav: {
    mails: "Mails",
    welcome: "Premiers pas",
    settings: "Réglages",
  },

  date: {
    none: "Sans date",
    today: "Aujourd'hui",
    yesterday: "Hier",
    never: "jamais",
  },

  errors: {
    backendDown: "Le serveur de l'app ne répond pas. Le backend est-il lancé ?",
    unexpectedResponse: "Réponse inattendue du serveur de l'app.",
    status: "Erreur {status}",
  },
} as const;
