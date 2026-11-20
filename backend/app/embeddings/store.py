"""Vectors in SQLite: float32 blobs, one per mail and per model."""

import hashlib
from typing import Iterable, List, Sequence

import numpy as np
from mailtext import model_text
from sqlmodel import Session, select

from app.mails.model import Mail

from .base import EmbeddingProvider
from .model import Embedding


def to_blob(vector: Sequence[float]) -> bytes:
    return np.asarray(vector, dtype="<f4").tobytes()


def from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype="<f4")


def embedded_text(mail: Mail) -> str:
    """The text given to the embeddings model: the same as in the evals (shared/mailtext)."""
    return model_text({"sender_name": mail.sender_name, "sender_address": mail.sender_address,
                       "subject": mail.subject, "excerpt": mail.excerpt}, "fr")


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def ensure_embeddings(s: Session, provider: EmbeddingProvider, mails: Iterable[Mail], batch_size: int) -> int:
    """Computes and stores the vectors that are missing or out of date. Returns how many
    were computed. The caller commits."""
    mails = list(mails)
    known = {e.mail_id: e for e in s.exec(select(Embedding).where(
        Embedding.model == provider.model, Embedding.mail_id.in_([m.id for m in mails]))).all()}
    todo: List[tuple] = []
    for m in mails:
        text = embedded_text(m)
        digest = text_hash(text)
        if m.id not in known or known[m.id].text_hash != digest:
            todo.append((m, text, digest))
    for start in range(0, len(todo), batch_size):
        batch = todo[start:start + batch_size]
        vectors = provider.embed([text for _, text, _ in batch])
        for (m, _, digest), vector in zip(batch, vectors):
            row = known.get(m.id) or Embedding(mail_id=m.id, model=provider.model, vector=b"", text_hash="")
            row.vector, row.text_hash = to_blob(vector), digest
            s.add(row)
    return len(todo)
