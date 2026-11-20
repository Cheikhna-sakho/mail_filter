"""What may leave this computer.

Only the public (Enron) and fictional datasets, kept under evals/datasets and evals/example,
are sent to the APIs as they are. Any other dataset is made of real mails: nothing is sent
unless --anonymize replaces names and addresses by pseudonyms first.
"""

import os
import re

from app import config

EVALS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def is_public(mails_path: str) -> bool:
    path = os.path.realpath(mails_path)
    return any(path.startswith(os.path.join(os.path.realpath(EVALS_DIR), d) + os.sep) for d in config.PUBLIC_DIRS)


def sending_allowed(args) -> bool:
    """False: no request may be sent for this dataset (answers already in the cache stay usable)."""
    return not args.offline and (is_public(args.mails) or args.anonymize)


def explain_refusal(args) -> str:
    if args.offline:
        return "offline mode: nothing is sent, only the answers already in the cache are used"
    return (f"{args.mails} is not a public dataset: nothing is sent to the APIs. "
            "Add --anonymize to send it with names and addresses replaced by pseudonyms.")


# ---------------------------------------------------------------- pseudonyms

ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
LINK = re.compile(r"(?:https?://|www\.)\S+", re.I)
PHONE = re.compile(r"(?<!\w)(?:\+|00)?\d(?:[ .-]?\d){8,13}(?!\w)")
NUMBER = re.compile(r"\b\d{6,}\b")
# Words of a display name that are not a person's name: left in the texts.
NOT_A_NAME = {"service", "client", "clients", "contact", "info", "infos", "support", "team", "equipe", "équipe",
              "the", "and", "les", "des", "via", "pour", "from", "noreply", "no-reply", "notification",
              "notifications", "newsletter", "admin", "mail", "mailer", "compte", "facturation", "billing"}


class Pseudonymizer:
    """Stable pseudonyms: the same address always becomes the same contact, so "same sender"
    and "same domain" still mean something to the rules and to the models."""

    def __init__(self, extra_names=()):
        self.addresses, self.domains, self.names = {}, {}, set()
        for name in extra_names:
            self._learn_name(name)

    def _domain(self, domain: str) -> str:
        if domain in config.WEBMAILS:
            return domain  # a consumer webmail identifies nobody, and the rules need to recognise it
        if domain not in self.domains:
            self.domains[domain] = f"domaine{len(self.domains) + 1}.example"
        return self.domains[domain]

    def address(self, address: str) -> str:
        address = address.lower()
        if address not in self.addresses:
            domain = self._domain(address.split("@")[-1]) if "@" in address else "sans-domaine.example"
            self.addresses[address] = f"contact{len(self.addresses) + 1}@{domain}"
        return self.addresses[address]

    def _learn_name(self, name: str) -> None:
        for word in re.findall(r"[^\W\d_]{3,}", name or ""):
            if word.lower() not in NOT_A_NAME:
                self.names.add(word.lower())

    def learn(self, mails) -> None:
        """First pass: every sender name and address of the dataset, so that a name is also
        removed from the mails of the other senders."""
        for m in mails:
            if m["sender_address"]:
                self.address(m["sender_address"])
            self._learn_name(m["sender_name"])
        self._names = (re.compile(r"\b(" + "|".join(sorted(map(re.escape, self.names), key=len, reverse=True))
                                  + r")\b", re.I) if self.names else None)

    def text(self, text: str) -> str:
        text = ADDRESS.sub(lambda m: self.address(m.group(0)), text or "")
        text = LINK.sub("[lien]", text)
        text = PHONE.sub("[téléphone]", text)
        text = NUMBER.sub("[numéro]", text)
        if self._names:
            text = self._names.sub("[nom]", text)
        return text

    def mail(self, m) -> dict:
        address = self.address(m["sender_address"]) if m["sender_address"] else ""
        name = f"Contact {address.split('@')[0][len('contact'):]}" if address else ""
        return dict(m, sender_name=name, sender_address=address,
                    subject=self.text(m["subject"]), excerpt=self.text(m["excerpt"]))


def pseudonymize(mails, extra_names=()):
    """A copy of the dataset without sender names, addresses, links, phone and long numbers.

    Best effort, not a guarantee: a person named only inside a mail body, and who never
    wrote to the mailbox, is not known here and stays in the text. Pass such names (yours
    first) with --extra-names."""
    p = Pseudonymizer(extra_names)
    p.learn(mails)
    return [p.mail(m) for m in mails]
