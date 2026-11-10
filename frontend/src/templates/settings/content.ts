/**
 * Text content of the `settings` template.
 * Convention: one file per template, pure `as const` data,
 * interpolation through `@/utils/content` (`{x}` placeholders).
 */
export const SETTINGS_CONTENT = {
  list: {
    title: "Boîtes connectées",
    empty: "Aucune boîte pour l'instant.",
    details: "{address} · {server} · {count} mails · dernière synchro : {lastSync}",
    remove: "Retirer",
    confirmRemove:
      "Retirer la boîte {name} ? Ses mails importés seront effacés de l'app (rien n'est supprimé dans la boîte elle-même).",
    status: {
      new: "En attente",
      ok: "Connectée",
      error: "Erreur",
    },
  },

  form: {
    title: "Ajouter une boîte (IMAP)",
    intro:
      "La boîte est lue en lecture seule : rien n'y est déplacé, supprimé ni marqué comme lu. Le mot de passe est gardé dans le trousseau de l'ordinateur. Gmail demande un mot de passe d'application. Outlook et Hotmail arriveront avec la connexion Microsoft.",
    server: "Serveur IMAP (ex. imap.orange.fr)",
    port: "Port",
    address: "Adresse mail",
    password: "Mot de passe",
    name: "Nom affiché (facultatif, ex. Perso)",
    submit: "Connecter la boîte",
    submitting: "Connexion en cours…",
  },
} as const;

export const KNOWN_SERVERS = [
  { name: "Gmail", host: "imap.gmail.com" },
  { name: "Orange", host: "imap.orange.fr" },
  { name: "Free", host: "imap.free.fr" },
  { name: "SFR", host: "imap.sfr.fr" },
  { name: "OVH", host: "ssl0.ovh.net" },
  { name: "La Poste", host: "imap.laposte.net" },
] as const;
