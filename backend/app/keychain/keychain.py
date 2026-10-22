"""Mailbox passwords in the system keychain (keyring library).

Never in SQLite, the logs or the repository. Without a system keychain (e.g. WSL without a desktop),
keyring falls back to the keyrings.alt file, which we restrict to its owner (600).
"""

import os

import keyring
import keyring.errors

from app import config


class KeychainError(Exception):
    """Carries a message in French, shown as is in the UI."""


def _key(account_id: int) -> str:
    return f"account-{account_id}"


def _protect_file():
    path = getattr(keyring.get_keyring(), "file_path", None)
    if path and os.path.exists(path):
        os.chmod(path, 0o600)


def save(account_id: int, password: str) -> None:
    try:
        keyring.set_password(config.KEYCHAIN_SERVICE, _key(account_id), password)
    except keyring.errors.KeyringError as e:
        raise KeychainError(f"Impossible d'enregistrer le mot de passe dans le trousseau ({type(e).__name__}).")
    _protect_file()


def read(account_id: int) -> str:
    try:
        password = keyring.get_password(config.KEYCHAIN_SERVICE, _key(account_id))
    except keyring.errors.KeyringError as e:
        raise KeychainError(f"Trousseau inaccessible ({type(e).__name__}).")
    if password is None:
        raise KeychainError("Mot de passe introuvable dans le trousseau : reconnecte la boîte.")
    return password


def delete(account_id: int) -> None:
    try:
        keyring.delete_password(config.KEYCHAIN_SERVICE, _key(account_id))
    except keyring.errors.KeyringError:
        pass  # already absent
