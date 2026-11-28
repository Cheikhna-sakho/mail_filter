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

  authServer: {
    title: "Serveur d'authentification",
    help: "Les labels proposés d'après le domaine de l'expéditeur (banque, impôts…) ne s'appliquent que si ce serveur a vérifié le domaine. C'est le serveur de ton fournisseur de mail : tant que tu ne l'as pas confirmé, ces labels ne sont pas proposés pour cette boîte.",
    confirmed: "{server} · confirmé",
    detected: "Détecté : {server} ({count} mails sur {total}) · à confirmer",
    noName: "Aucun nom de serveur trouvé dans les mails de cette boîte pour l'instant.",
    notRead: "Pas encore lu : lance une synchro.",
    confirm: "Confirmer",
    change: "Changer",
    remove: "Retirer la confirmation",
    prompt: "Nom du serveur d'authentification de cette boîte (tel qu'il apparaît dans l'en-tête Authentication-Results) :",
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
