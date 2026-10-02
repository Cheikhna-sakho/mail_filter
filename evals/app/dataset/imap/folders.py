"""IMAP folders: listing them, decoding their names, telling system folders apart."""

import base64
import re
import sys

# System folders to ignore (common FR / EN / Gmail names)
IGNORED_FOLDERS = {
    "inbox", "boîte de réception", "sent", "sent items", "sent mail", "envoyés",
    "éléments envoyés", "messages envoyés", "drafts", "brouillons", "trash",
    "corbeille", "éléments supprimés", "deleted items", "spam", "junk",
    "junk e-mail", "courrier indésirable", "archive", "archives", "all mail",
    "tous les messages", "notes", "outbox", "boîte d'envoi", "starred",
    "suivis", "important", "chats", "conversation history",
}
# IMAP "special-use" flags (RFC 6154) of system folders
SYSTEM_FLAGS = {"\\sent", "\\trash", "\\junk", "\\drafts", "\\all",
                "\\archive", "\\flagged", "\\important", "\\noselect"}


def decode_imap_name(name: str) -> str:
    """IMAP folder names with accents are encoded in "modified UTF-7" (RFC 3501)."""
    def repl(m):
        content = m.group(1)
        if content == "":
            return "&"
        b64 = content.replace(",", "/")
        b64 += "=" * (-len(b64) % 4)
        return base64.b64decode(b64).decode("utf-16-be")
    return re.sub(r"&([^-]*)-", repl, name)


def quote(imap_name: str) -> str:
    return '"' + imap_name.replace("\\", "\\\\").replace('"', '\\"') + '"'


def list_folders(imap):
    """Returns [(imap_name, readable_name, flags)]."""
    typ, data = imap.list()
    if typ != "OK":
        sys.exit("Unable to list the folders.")
    folders = []
    i = 0
    while i < len(data):
        line = data[i]
        if isinstance(line, tuple):  # name sent as a "literal"
            header = line[0].decode("utf-8", "replace")
            name = line[1].decode("utf-8", "replace")
            m = re.match(r"\((?P<flags>[^)]*)\)", header)
            flags = m.group("flags") if m else ""
        else:
            if line is None:
                i += 1
                continue
            text = line.decode("utf-8", "replace")
            m = re.match(r'\((?P<flags>[^)]*)\)\s+(?:"[^"]*"|NIL)\s+(?P<name>.+)$', text)
            if not m:
                i += 1
                continue
            flags, name = m.group("flags"), m.group("name").strip()
            if name.startswith('"') and name.endswith('"'):
                name = name[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        folders.append((name, decode_imap_name(name), flags))
        i += 1
    return folders


def is_system_folder(readable_name: str, flags: str) -> bool:
    if any(f in SYSTEM_FLAGS for f in flags.lower().split()):
        return True
    if readable_name.startswith("[Gmail]") or readable_name.startswith("[Google Mail]"):
        return True
    last = re.split(r"[/.]", readable_name)[-1].strip().lower()
    return readable_name.strip().lower() in IGNORED_FOLDERS or last in IGNORED_FOLDERS
