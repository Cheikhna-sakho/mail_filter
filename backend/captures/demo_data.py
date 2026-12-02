"""Fictional mails of the demo database: two mailboxes of an invented freelance graphic
designer. Every name is made up and every address is on a `.example` domain (RFC 2606),
which cannot belong to anyone.
"""

from dataclasses import dataclass
from typing import List, Optional

PERSO = "perso"
PRO = "pro"

# key -> (display name, address, IMAP server, authserv-id written by that server)
ACCOUNTS = {
    PERSO: ("Perso", "camille.roux@courriel.example", "imap.courriel.example", "mx.courriel.example"),
    PRO: ("Pro", "camille@atelier-roux.example", "imap.atelier-roux.example", "mx.atelier-roux.example"),
}

INBOX = "INBOX"
MOREAU = "Clients/Moreau Architectes"
GARNIER = "Clients/Garnier Immobilier"
SUPPLIERS = "Factures fournisseurs"
ACCOUNTING = "Comptabilité"
FAMILY = "Famille"
HOUSING = "Logement"


@dataclass
class DemoMail:
    account: str
    folder: str
    minutes_ago: int
    sender_name: str
    sender_address: str
    subject: str
    excerpt: str
    key: Optional[str] = None            # to be answered by another mail
    reply_to: Optional[str] = None       # key of the mail this one answers
    list_unsubscribe: bool = False
    authenticated: bool = True           # the mailbox server vouched for the sender domain


HOUR = 60
DAY = 24 * HOUR

HELENE = ("Hélène Moreau", "helene.moreau@moreau-architectes.example")
SOPHIE = ("Sophie Garnier", "s.garnier@garnier-immobilier.example")
AGENCY = ("Agence Garnier", "contact@garnier-immobilier.example")
BANK = ("Banque des Deux Rives", "alertes@banque-deuxrives.example")
ENERGY = ("Nuvelia Énergie", "factures@nuvelia-energie.example")
TELECOM = ("TelcoPlus Pro", "no-reply@telcoplus.example")
PRINTER = ("Imprimerie du Canal", "atelier@imprimerie-canal.example")
ACCOUNTANT = ("Cabinet Lemaire", "julien.lemaire@cabinet-lemaire.example")
NEWSLETTER = ("Le Fil Créatif", "lettre@lefilcreatif.example")
WORKSHOP = ("Studio Typo", "bonjour@studiotypo.example")
SHOP = ("Papeterie Lumen", "commandes@papeterie-lumen.example")
RAIL = ("Rail Ouest", "billets@railouest.example")
MOTHER = ("Nadia Roux", "nadia.roux@courriel.example")
BROTHER = ("Thomas Roux", "thomas.roux@courriel.example")
LANDLORD = ("Régie des Tilleuls", "gestion@regie-tilleuls.example")
INSURANCE = ("Mutuelle Solène", "adherents@mutuelle-solene.example")

MONTHS = ["juin", "juillet", "août", "septembre", "octobre", "novembre"]
CITIES = ["Nantes", "Rennes", "Angers", "Lorient", "Vannes", "Saint-Nazaire"]


def _recent() -> List[DemoMail]:
    """The mails of the last days, written one by one: they are the top of the date view."""
    return [
        DemoMail(PRO, INBOX, 25, *HELENE, "Re: Planches du concours, version 3",
                 "Bonjour Camille, merci pour la version 3. Le jury retient la planche avec la coupe "
                 "en couleur. Peux-tu épaissir les titres et m'envoyer le PDF avant jeudi midi ?",
                 reply_to="moreau-contest"),
        DemoMail(PERSO, INBOX, 1 * HOUR + 10, *RAIL, "Votre billet Nantes → Paris du 12 décembre",
                 "Votre réservation est confirmée. Départ 07 h 42, voiture 6, place 34. Présentez ce "
                 "billet sur votre téléphone ou imprimez-le avant de monter à bord."),
        DemoMail(PRO, INBOX, 2 * HOUR + 35, *BANK, "Virement reçu de 1 840,00 €",
                 "Un virement de 1 840,00 € émis par GARNIER IMMOBILIER a été crédité sur votre compte "
                 "professionnel. Motif : facture 2026-041."),
        DemoMail(PRO, INBOX, 3 * HOUR + 50, *NEWSLETTER, "Cinq identités visuelles à regarder cette semaine",
                 "Cette semaine : une signalétique d'hôpital pensée pour les enfants, le retour des "
                 "caractères à empattements, et un entretien avec une directrice artistique.",
                 list_unsubscribe=True),
        DemoMail(PERSO, INBOX, 5 * HOUR + 15, *MOTHER, "Dimanche midi à la maison ?",
                 "Coucou, on fait un déjeuner dimanche pour l'anniversaire de ton frère. Tu peux "
                 "apporter le dessert ? Dis-moi si tu viens avec quelqu'un."),
        DemoMail(PRO, INBOX, 1 * DAY + 1 * HOUR, *SOPHIE, "Plaquette de la résidence Les Tilleuls : retours",
                 "Bonjour, l'équipe a relu la plaquette. Deux corrections page 4 (surface du T3 et "
                 "prix au mètre carré) et une photo à remplacer en couverture. Détail en pièce jointe."),
        DemoMail(PRO, INBOX, 1 * DAY + 3 * HOUR, *PRINTER, "Devis n° 2611 : 500 plaquettes A4, 12 pages",
                 "Bonjour, vous trouverez ci-joint notre devis pour 500 exemplaires, papier couché "
                 "mat 150 g, piqûre à cheval. Délai de fabrication : 6 jours ouvrés après validation."),
        DemoMail(PERSO, INBOX, 1 * DAY + 5 * HOUR, *LANDLORD, "Relevé annuel des charges de l'immeuble",
                 "Madame, veuillez trouver le décompte des charges de l'année écoulée. Le solde en "
                 "votre faveur, 86,40 €, sera déduit de votre prochain appel de loyer."),
        DemoMail(PRO, INBOX, 1 * DAY + 7 * HOUR, *ACCOUNTANT, "Pièces manquantes pour la déclaration de TVA",
                 "Bonjour Camille, il me manque deux factures d'achat d'octobre et le relevé bancaire "
                 "du 31. Pouvez-vous me les transmettre avant le 5 ?"),
        DemoMail(PERSO, INBOX, 1 * DAY + 9 * HOUR, *SHOP, "Votre commande n° 48 213 a été expédiée",
                 "Bonne nouvelle : votre colis est parti de notre entrepôt. Livraison prévue sous "
                 "48 heures. Contenu : 3 carnets à croquis A4, 1 boîte de feutres pinceaux."),
        DemoMail(PRO, INBOX, 2 * DAY + 2 * HOUR, *HELENE, "Planches du concours, version 3",
                 "Bonjour Camille, voici les textes définitifs des trois planches. La légende de la "
                 "coupe change, le reste est validé par l'agence.", key="moreau-contest-2",
                 reply_to="moreau-contest"),
        DemoMail(PRO, INBOX, 2 * DAY + 4 * HOUR, *WORKSHOP, "Atelier en ligne : composer une grille en 45 minutes",
                 "Jeudi à 18 h, un atelier gratuit pour construire une grille de mise en page "
                 "réutilisable. Inscription en un clic, rediffusion pendant sept jours.",
                 list_unsubscribe=True),
        DemoMail(PERSO, INBOX, 2 * DAY + 6 * HOUR, *INSURANCE, "Votre remboursement du 24 novembre",
                 "Un remboursement de 23,50 € a été versé sur votre compte pour une consultation du "
                 "18 novembre. Le détail est disponible dans votre espace adhérent."),
        DemoMail(PRO, INBOX, 3 * DAY + 1 * HOUR, *AGENCY, "Compte rendu des visites de la semaine",
                 "Sept visites cette semaine sur la résidence Les Tilleuls, dont trois avec la "
                 "nouvelle plaquette. Deux demandes de plan détaillé à prévoir."),
        DemoMail(PERSO, INBOX, 3 * DAY + 8 * HOUR, *BROTHER, "Re: Dimanche midi à la maison ?",
                 "Je prends le train de 10 h, je peux passer te chercher à la gare si tu veux. "
                 "N'oublie pas le cadeau commun, il est chez toi."),
        DemoMail(PRO, INBOX, 4 * DAY + 2 * HOUR, *TELECOM, "Facture n° 82 226 : échéance du 8 décembre",
                 "Votre facture n° 82 226 d'un montant de 39,99 € TTC est disponible dans votre "
                 "espace client. Prélèvement le 8 décembre."),
        DemoMail(PRO, INBOX, 5 * DAY + 3 * HOUR, *NEWSLETTER, "Cinq affiches qui se passent d'image",
                 "Cette semaine : des affiches uniquement typographiques, un nouveau caractère "
                 "variable sous licence libre, et les coulisses d'un festival.",
                 list_unsubscribe=True),
        DemoMail(PRO, INBOX, 6 * DAY + 5 * HOUR, *BANK, "Votre relevé de compte de novembre",
                 "Votre relevé mensuel est disponible dans votre espace sécurisé. Pour le consulter, "
                 "connectez-vous depuis notre site ou notre application."),
    ]


def _filed() -> List[DemoMail]:
    """What the owner had already filed by hand in folders: the examples of the welcome screen."""
    mails = [
        DemoMail(PRO, MOREAU, 9 * DAY, *HELENE, "Planches du concours : premiers essais",
                 "Bonjour Camille, l'agence répond au concours de la médiathèque. Il nous faut trois "
                 "planches A1 pour le 15. Je t'envoie le programme et nos croquis.", key="moreau-contest"),
    ]
    for n, month in enumerate(MONTHS):
        age = (len(MONTHS) - n) * 30 * DAY
        city = CITIES[n]
        mails += [
            DemoMail(PRO, MOREAU, age - 2 * DAY, *HELENE, f"Plans révisés pour la maison de {city}",
                     f"Bonjour Camille, voici les plans révisés du projet de {city}. Peux-tu reprendre "
                     "la perspective d'entrée avec la nouvelle façade ?"),
            DemoMail(PRO, MOREAU, age - 9 * DAY, *HELENE, f"Re: devis du dossier de permis, {city}",
                     "Devis accepté, je te renvoie le bon pour accord signé. Démarrage la semaine "
                     "prochaine si cela te convient."),
            DemoMail(PRO, GARNIER, age - 4 * DAY, *SOPHIE, f"Mandat de vente appartement {city}",
                     f"Bonjour, nouveau mandat à {city} : T3 de 68 m² avec balcon. Il nous faut la "
                     "fiche vitrine et l'annonce pour vendredi."),
            DemoMail(PRO, GARNIER, age - 12 * DAY, *AGENCY, f"Photos du bien de {city} à retoucher",
                     "Les photos sont dans le dossier partagé. Merci de corriger la lumière du séjour "
                     "et de recadrer la vue du balcon."),
            DemoMail(PRO, SUPPLIERS, age - 6 * DAY, *ENERGY, f"Votre facture d'électricité de {month}",
                     f"Bonjour, votre facture de {month} d'un montant de {41 + 3 * n},20 € TTC est "
                     "disponible dans votre espace client. Prélèvement prévu le 15."),
            DemoMail(PRO, SUPPLIERS, age - 15 * DAY, *TELECOM, f"Votre facture de {month} est disponible",
                     f"Votre facture n° 8{n}1 74{n} d'un montant de 39,99 € TTC est disponible dans "
                     "votre espace client."),
            DemoMail(PRO, ACCOUNTING, age - 20 * DAY, *ACCOUNTANT, f"Situation comptable de {month}",
                     f"Bonjour Camille, ci-joint la situation de {month} : chiffre d'affaires, charges "
                     "et TVA à reverser. Rien d'anormal à signaler."),
            DemoMail(PERSO, FAMILY, age - 3 * DAY, *MOTHER, f"Photos du mois de {month}",
                     "Je t'ai mis les photos dans l'album partagé. Ton père a enfin fini la terrasse, "
                     "tu verras le résultat."),
            DemoMail(PERSO, HOUSING, age - 25 * DAY, *LANDLORD, f"Avis d'échéance de loyer, {month}",
                     f"Madame, votre loyer de {month} est appelé pour un montant de 742,00 € charges "
                     "comprises, payable au 5 du mois."),
        ]
        if n % 2 == 0:
            mails += [
                DemoMail(PERSO, FAMILY, age - 17 * DAY, *BROTHER, f"Week-end à {city} ?",
                         f"On se retrouve à {city} le dernier week-end du mois ? J'ai trouvé un gîte "
                         "pour quatre, à dix minutes du centre."),
                DemoMail(PRO, SUPPLIERS, age - 22 * DAY, *PRINTER, f"Facture n° 26{n}4 : impression de cartes",
                         "Veuillez trouver ci-joint notre facture pour l'impression de 250 cartes de "
                         "visite. Règlement à 30 jours."),
            ]
    return mails


def _older_inbox() -> List[DemoMail]:
    """Unfiled mails of the previous months, so the date view has several pages of history."""
    mails = []
    for n, month in enumerate(MONTHS):
        age = (len(MONTHS) - n) * 30 * DAY
        mails += [
            DemoMail(PRO, INBOX, age - 1 * DAY, *NEWSLETTER, f"Le meilleur du graphisme en {month}",
                     "Notre sélection du mois : identités, éditions, signalétique. Et trois appels à "
                     "projets ouverts aux indépendants.", list_unsubscribe=True),
            DemoMail(PRO, INBOX, age - 8 * DAY, *BANK, f"Votre relevé de compte de {month}",
                     "Votre relevé mensuel est disponible dans votre espace sécurisé."),
            DemoMail(PERSO, INBOX, age - 11 * DAY, *INSURANCE, f"Votre décompte de {month}",
                     "Votre décompte de remboursements du mois est disponible dans votre espace "
                     "adhérent."),
            DemoMail(PERSO, INBOX, age - 19 * DAY, *SHOP, f"Nouveautés de {month} : carnets et encres",
                     "Trois nouveaux formats de carnets, une gamme d'encres pigmentées et la livraison "
                     "offerte dès 40 € d'achat.", list_unsubscribe=True),
        ]
    return mails


def demo_mails() -> List[DemoMail]:
    return _recent() + _filed() + _older_inbox()
