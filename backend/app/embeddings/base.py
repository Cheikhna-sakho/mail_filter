"""What the app needs from an embeddings model, whoever runs it.

The history only works with a provider. None is configured by default: a provider that
calls an API sends the text of every mail (sender, subject, excerpt) out of the computer,
so it has to be switched on by the user, knowingly.
"""

from typing import List, Protocol, Sequence


class EmbeddingProvider(Protocol):
    model: str      # name stored with each vector
    local: bool     # True when the texts never leave the computer

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        """One vector per text, in the same order."""
        ...
