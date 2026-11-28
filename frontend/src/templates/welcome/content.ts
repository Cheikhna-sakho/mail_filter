/**
 * Text content of the `welcome` template (first connection).
 * Convention: one file per template, pure `as const` data,
 * interpolation through `@/utils/content` (`{x}` placeholders).
 */
export const WELCOME_CONTENT = {
  title: "Range tes mails sans les déplacer",
  intro:
    "L'application lit tes boîtes en lecture seule et pose des labels sur cet ordinateur. Rien n'est modifié, déplacé ni supprimé chez ton fournisseur.",

  connect: {
    title: "1. Connecte une boîte",
    server: "Serveur IMAP",
    serverPlaceholder: "imap.exemple.fr",
    port: "Port",
    address: "Adresse",
    addressPlaceholder: "prenom@exemple.fr",
    password: "Mot de passe",
    passwordPlaceholder: "Gardé dans le trousseau du système",
    submit: "Tester et connecter",
    submitting: "Connexion en cours…",
    gmailSoon: "Gmail · bientôt",
    outlookSoon: "Outlook · bientôt",
    note: "Import des 6 derniers mois. Envoyés, Corbeille, Spam et Brouillons sont laissés de côté.",
    connected: "{name} · {count} mails importés",
    importing: "{name} · import en cours…",
    failed: "{name} · {error}",
  },

  folders: {
    title: "2. Tes dossiers existants",
    intro:
      "Un dossier de contact se décide par qui écrit, un dossier de sujet par ce dont parle le mail. Leurs mails serviront d'exemples.",
    count: "{count} mails",
    noMailbox: "Connecte d'abord une boîte : ses dossiers apparaîtront ici.",
    none: "Aucun dossier de rangement trouvé pour l'instant. Si l'import est en cours, ils apparaîtront ici.",
    imported: "Déjà importé",
    choice: {
      contact: "Contact",
      topic: "Sujet",
      ignore: "Ignorer",
    },
    choiceLabel: "Type du dossier {folder}",
  },

  defaults: {
    title: "3. Labels courants",
    intro:
      "Reconnus sans IA, par le domaine de l'expéditeur ou par l'en-tête de désinscription. Tu peux les renommer plus tard.",
    exists: "Déjà créé : {name}",
    // What recognises each default label (keys of labels/defaults.py on the backend).
    hints: {
      invoices: "À ranger à la main pour l'instant",
      bank: "Domaines des banques",
      taxes_admin: "Services publics",
      health: "Assurance maladie, mutuelles",
      orders_deliveries: "Sites marchands, transporteurs",
      travel: "Trains, avions, hébergements",
      subscriptions: "Services payés au mois",
      newsletters: "En-tête de désinscription",
      social: "Notifications",
    },
    authNote:
      "Les labels reconnus par le domaine de l'expéditeur ne sont proposés qu'une fois le serveur d'authentification de ta boîte confirmé.",
    authLink: "Le confirmer dans les Réglages",
  },

  submit: "Importer et commencer",
  submitting: "Import en cours…",
  nothingChosen: "Choisis au moins un dossier ou un label.",
  footnote:
    "Les premiers jours, l'application propose et tu valides. Un label ne range seul qu'après avoir fait ses preuves.",
  skip: "Passer cette étape",

  result: {
    title: "C'est prêt",
    summary:
      "{labels} labels créés · {imported} mails ont reçu le label de leur dossier · {filed} mails rangés par une règle ou un fil · {proposed} mails avec une suggestion.",
    continue: "Voir mes mails",
  },
} as const;

/** Default labels ticked when the screen opens. */
export const TICKED_BY_DEFAULT = [
  "invoices",
  "bank",
  "taxes_admin",
  "health",
  "orders_deliveries",
  "travel",
  "newsletters",
] as const;

/** Set in localStorage once the user went through the welcome screen, or skipped it. */
export const WELCOME_DONE_KEY = "welcome-done";
