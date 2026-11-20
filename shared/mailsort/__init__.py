"""The parts of the sorting engine that the app and the evals must have in common:
the vote of the nearest neighbors, and what counts as a consumer webmail.

Standard library only, Python 3.8+. **The only implementation**: `backend/` runs it and
`evals/` measures it, so a figure of a report describes the code the app executes.
"""

from collections import defaultdict
from typing import Hashable, Iterable, List, Tuple

K_NEIGHBORS = 5   # neighbors that vote
TOP_N = 3         # labels proposed for a mail left "to sort"

# Consumer webmails: the domain says nothing about the sender, so no domain rule.
WEBMAILS = frozenset({
    "gmail.com", "googlemail.com", "yahoo.fr", "yahoo.com", "hotmail.fr", "hotmail.com",
    "outlook.fr", "outlook.com", "live.fr", "live.com", "orange.fr", "wanadoo.fr", "free.fr",
    "sfr.fr", "neuf.fr", "laposte.net", "icloud.com", "me.com", "gmx.fr", "gmx.com",
    "protonmail.com", "proton.me", "aol.com", "bbox.fr", "numericable.fr"})


def sender_domain(address: str) -> str:
    """Domain of an address when it identifies the sender: "" for a webmail or a bad address."""
    domain = address.rsplit("@", 1)[-1].strip().lower() if "@" in address else ""
    return "" if domain in WEBMAILS else domain


def vote_shares(neighbors: Iterable[Tuple[float, Hashable]], k: int = K_NEIGHBORS,
                min_similarity: float = 0.0) -> List[Tuple[Hashable, float]]:
    """The k nearest neighbors vote for their label, each with a weight equal to its similarity.

    `neighbors`: (similarity, label) pairs, in any order. A neighbor below `min_similarity`
    (or with a similarity of 0 or less) does not vote. Between two neighbors at exactly the
    same similarity (copies of one mail), the one given first is the nearest: give them in
    an order that does not change from one run to the next.

    Returns [(label, share)] for the labels that received votes, heaviest first. The share
    is the label's part of k full votes: a missing voter (fewer than k neighbors, or
    neighbors below the floor) counts as one full vote for nobody. So five close neighbors
    under one label give it about 1.0, and a single neighbor at most 1/k: little evidence
    can never look like certainty (DECISIONS.md, decision 2)."""
    nearest = sorted(neighbors, key=lambda n: n[0], reverse=True)[:k]
    voters = [(sim, label) for sim, label in nearest if sim > 0 and sim >= min_similarity]
    votes = defaultdict(float)
    for sim, label in voters:
        votes[label] += sim
    total = sum(votes.values()) + (k - len(voters))
    ranking = sorted(votes, key=lambda label: (-votes[label], str(label)))   # same order on a tie
    return [(label, votes[label] / total) for label in ranking]


def ranked_vote(neighbors: Iterable[Tuple[float, Hashable]], k: int = K_NEIGHBORS,
                min_similarity: float = 0.0) -> Tuple[List, float]:
    """Same vote, as (labels heaviest first, confidence of the first one). The confidence
    of a prediction is the share of its label; ([], 0.0) when nobody votes."""
    shares = vote_shares(neighbors, k, min_similarity)
    return [label for label, _ in shares], (shares[0][1] if shares else 0.0)
