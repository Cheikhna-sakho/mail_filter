"""Test tools: in-memory fake IMAP server, in-memory keychain, network forbidden."""

import socket
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime

import keyring
import keyring.backend
import keyring.errors
import pytest
from imapclient.exceptions import LoginError

# Written here on purpose, not imported from the app: the fake server has its own idea of
# what a read is.
SIGNAL_FIELDS = "BODY.PEEK[HEADER.FIELDS (FROM LIST-UNSUBSCRIBE AUTHENTICATION-RESULTS)]"
READ_ITEMS = {"BODY.PEEK[]", "BODY.PEEK[HEADER]", SIGNAL_FIELDS, "RFC822.SIZE", "INTERNALDATE", "UID", "FLAGS"}


def header_fields(content: bytes, names) -> bytes:
    """The header lines of these fields (with their folded lines), as HEADER.FIELDS answers."""
    kept, keep = [], False
    for line in content.split(b"\n\n", 1)[0].split(b"\n"):
        if not line[:1].isspace():
            keep = line.split(b":", 1)[0].strip().upper() in names
        if keep:
            kept.append(line)
    return b"\n".join(kept) + b"\n\n"


# ---------------------------------------------------------------- safeguards

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """No test may open a network connection (rule 4 of Claude.md)."""
    def refuse(*args, **kwargs):
        raise AssertionError("Network call forbidden during tests")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


class MemoryKeyring(keyring.backend.KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.secrets = {}

    def set_password(self, service, user, password):
        self.secrets[(service, user)] = password

    def get_password(self, service, user):
        return self.secrets.get((service, user))

    def delete_password(self, service, user):
        if (service, user) not in self.secrets:
            raise keyring.errors.PasswordDeleteError("absent")
        del self.secrets[(service, user)]


@pytest.fixture(autouse=True)
def memory_keychain():
    """The real keychain is never touched by the tests."""
    previous = keyring.get_keyring()
    k = MemoryKeyring()
    keyring.set_keyring(k)
    yield k
    keyring.set_keyring(previous)


# ---------------------------------------------------------------- test mails

def days_ago(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def make_mail(subject="Bonjour", sender="Alice Martin <alice@exemple.fr>", to="moi@exemple.fr",
              body="Corps du mail.", when=None, message_id=None, html=None, attachment=None,
              in_reply_to=None, headers=None) -> bytes:
    """`headers`: extra headers as (name, value) pairs, written first, in this order (the
    place a receiving server writes its own)."""
    msg = EmailMessage()
    for name, value in headers or ():
        msg[name] = value
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = format_datetime(when or days_ago(1))
    if message_id:
        msg["Message-ID"] = message_id
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")
    if attachment:
        name, data = attachment
        msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
    return msg.as_bytes()


# ---------------------------------------------------------------- fake IMAP server

class FakeImapServer:
    """An in-memory IMAP mailbox. `modifications` lists everything that would have changed the mailbox."""

    def __init__(self, password="secret"):
        self.password = password
        self.folders = {}            # name -> {"flags", "uidvalidity", "messages": {uid: (bytes, date)}}
        self.modifications = []      # write commands or reads without PEEK
        self.selections = []         # (folder, readonly)
        self.fetched_items = []      # items requested from fetch
        self.connections = 0

    def add_folder(self, name, flags=(), uidvalidity=1):
        self.folders[name] = {"flags": tuple(flags), "uidvalidity": uidvalidity, "messages": {}}

    def add_mail(self, folder, content: bytes, when=None) -> int:
        f = self.folders[folder]
        uid = max(f["messages"], default=0) + 1
        f["messages"][uid] = (content, when or days_ago(1))
        return uid

    def change_uidvalidity(self, folder, new):
        f = self.folders[folder]
        f["uidvalidity"] = new
        f["messages"] = {i + 101: v for i, (_, v) in enumerate(sorted(f["messages"].items()))}


class FakeImapClient:
    """Mimics the useful part of IMAPClient. Any other method is recorded as a modification."""

    def __init__(self, server: FakeImapServer):
        self._server = server
        self._folder = None
        server.connections += 1

    def login(self, user, password):
        if password != self._server.password:
            raise LoginError("[AUTHENTICATIONFAILED] Invalid credentials")
        return b"OK"

    def list_folders(self):
        return [(f["flags"], b"/", name) for name, f in self._server.folders.items()]

    def select_folder(self, folder, readonly=False):
        self._server.selections.append((folder, readonly))
        if not readonly:
            self._server.modifications.append(("SELECT in write mode", folder))
        self._folder = self._server.folders[folder]
        return {b"UIDVALIDITY": self._folder["uidvalidity"], b"EXISTS": len(self._folder["messages"])}

    def search(self, criteria):
        msgs = self._folder["messages"]
        if criteria[0] == "SINCE":
            return [u for u, (_, when) in msgs.items() if when.date() >= criteria[1]]
        if criteria[0] == "UID":
            start = int(criteria[1].split(":")[0])
            found = [u for u in msgs if u >= start]
            return found or ([max(msgs)] if msgs else [])   # real behaviour of "n:*"
        raise NotImplementedError(criteria)

    def fetch(self, uids, items):
        self._server.fetched_items += list(items)
        for item in items:
            if item.upper() not in READ_ITEMS:
                self._server.modifications.append(("FETCH without PEEK", item))
        response = {}
        for u in uids:
            if u not in self._folder["messages"]:
                continue
            content, when = self._folder["messages"][u]
            r = {b"SEQ": u}
            for item in items:
                item = item.upper()
                if item == "RFC822.SIZE":
                    r[b"RFC822.SIZE"] = len(content)
                elif item == "INTERNALDATE":
                    r[b"INTERNALDATE"] = when
                elif item in ("BODY.PEEK[]", "BODY[]"):
                    r[b"BODY[]"] = content
                elif item in ("BODY.PEEK[HEADER]", "BODY[HEADER]"):
                    r[b"BODY[HEADER]"] = content.split(b"\n\n", 1)[0] + b"\n\n"
                elif "HEADER.FIELDS" in item:
                    names = item[item.index("(") + 1:item.index(")")]
                    r[f"BODY[HEADER.FIELDS ({names})]".encode()] = header_fields(content, names.encode().split())
            response[u] = r
        return response

    def logout(self):
        return b"BYE"

    def __getattr__(self, name):
        # move, delete_messages, add_flags, expunge, append, copy, create_folder…: everything is recorded
        def write(*args, **kwargs):
            self._server.modifications.append((name, args))
        return write


@pytest.fixture
def servers():
    """Fake IMAP servers by host name."""
    return {}


@pytest.fixture
def client_factory(servers):
    def factory(server, port):
        if server not in servers:
            raise ConnectionRefusedError(server)
        return FakeImapClient(servers[server])
    return factory
