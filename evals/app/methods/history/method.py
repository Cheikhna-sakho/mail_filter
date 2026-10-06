"""Method 4: history. The mails that look most like the tested one (nearest neighbors on
embeddings) vote for their own folder."""

import math
import operator
from collections import defaultdict
from typing import List

from app import config
from app.methods.common import older
from app.methods.type import Prediction


def similarities(embeddings, mails, to_test, chronological=False):
    """For each tested mail: [(cosine similarity, j)] with all the other mails of the file
    (itself excluded, as for the rules), or only the older ones in chronological mode."""
    vectors = []
    for e in embeddings:
        norm = math.sqrt(sum(x * x for x in e["vector"])) or 1.0
        vectors.append([x / norm for x in e["vector"]])
    return [[(sum(map(operator.mul, vectors[i], vectors[j])), j)
             for j in range(len(mails)) if j != i and (not chronological or older(mails, j, i))]
            for i in to_test]


def vote(candidates, mails, k=config.K_NEIGHBORS, per_folder=None):
    """Keeps the k nearest neighbors, vote weighted by similarity. With per_folder=N,
    each folder first keeps only its N most recent candidate mails.
    Returns (folder, confidence): the confidence is the winner's share of the vote."""
    if per_folder:
        groups = defaultdict(list)
        for sim, j in candidates:
            groups[mails[j]["folder"]].append((sim, j))
        candidates = [c for g in groups.values()
                      for c in sorted(g, key=lambda c: mails[c[1]]["date"], reverse=True)[:per_folder]]
    votes = defaultdict(float)
    for sim, j in sorted(candidates, reverse=True)[:k]:
        votes[mails[j]["folder"]] += max(sim, 0.0)
    total = sum(votes.values())
    if total <= 0:
        return None, 0.0  # no neighbor (e.g. chronological mode, first mail of the file)
    pred = max(votes, key=votes.get)
    return pred, votes[pred] / total


def history_classify(embeddings, mails, to_test, sims) -> List[Prediction]:
    results = []
    for i, candidates in zip(to_test, sims):
        pred, confidence = vote(candidates, mails)
        results.append({"pred": pred, "confidence": confidence,
                        "tokens_in": embeddings[i]["tokens"], "tokens_out": 0, "ms": embeddings[i]["ms"]})
    return results


def history_curve(mails, to_test, sims):
    """Learning curve: correctly sorted depending on the size N of the history kept per folder.
    Returns [(N or None for "all", accuracy, share filed with confidence, accuracy among them)]."""
    rows = []
    for n_max in list(config.CURVE_SIZES) + [None]:
        votes = [vote(c, mails, per_folder=n_max) for c in sims]
        correct = [p == mails[i]["folder"] for i, (p, _) in zip(to_test, votes)]
        confident = [b for b, (_, conf) in zip(correct, votes) if conf >= config.CURVE_THRESHOLD]
        rows.append((n_max, sum(correct) / len(correct), len(confident) / len(correct),
                     sum(confident) / len(confident) if confident else None))
    return rows
