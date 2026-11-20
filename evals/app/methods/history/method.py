"""Method 4: history. The mails that look most like the tested one (nearest neighbors on
embeddings) vote for their own folder."""

import math
import operator
from collections import defaultdict
from typing import List

from app import config
from app.methods.common import is_example, older
from app.methods.type import Prediction


def similarities(embeddings, mails, to_test, chronological=False):
    """For each tested mail: [(cosine similarity, j)] with all the other filed mails of the
    file (itself excluded, as for the rules), or only the older ones in chronological mode."""
    vectors = []
    for e in embeddings:
        norm = math.sqrt(sum(x * x for x in e["vector"])) or 1.0
        vectors.append([x / norm for x in e["vector"]])
    examples = [j for j in range(len(mails)) if is_example(mails[j])]
    return [[(sum(map(operator.mul, vectors[i], vectors[j])), j)
             for j in examples if j != i and (not chronological or older(mails, j, i))]
            for i in to_test]


def vote(candidates, mails, k=config.K_NEIGHBORS, per_folder=None, min_similarity=0.0):
    """The k nearest neighbors vote for their folder, each with a weight equal to its similarity.
    A neighbor below `min_similarity` does not vote. With per_folder=N, each folder first
    keeps only its N most recent candidate mails.

    Returns (folder, confidence). The confidence is the winner's share of k full votes: a
    missing voter (fewer than k neighbors, or neighbors below the floor) counts as one full
    vote for nobody. So five close neighbors in one folder give about 1.0, and a single
    neighbor at most 0.2: little evidence can never look like certainty."""
    if per_folder:
        groups = defaultdict(list)
        for sim, j in candidates:
            groups[mails[j]["folder"]].append((sim, j))
        candidates = [c for g in groups.values()
                      for c in sorted(g, key=lambda c: mails[c[1]]["date"], reverse=True)[:per_folder]]
    ranking, confidence = ranked_vote(candidates, mails, k, min_similarity)
    return (ranking[0] if ranking else None), confidence


def ranked_vote(candidates, mails, k=config.K_NEIGHBORS, min_similarity=0.0):
    """The vote itself. Returns (folders that received votes, heaviest first; confidence of
    the first). With k neighbors there are at most k folders, often fewer than TOP_N."""
    votes = defaultdict(float)
    voters = [(sim, j) for sim, j in sorted(candidates, reverse=True)[:k] if sim > 0 and sim >= min_similarity]
    for sim, j in voters:
        votes[mails[j]["folder"]] += sim
    if not votes:
        return [], 0.0  # no neighbor (first mail of the file, or nothing close enough)
    ranking = sorted(votes, key=lambda f: (-votes[f], f))  # by name on a tie: always the same order
    total = sum(votes.values()) + (k - len(voters))
    return ranking, votes[ranking[0]] / total


def history_classify(embeddings, mails, to_test, sims, min_similarity=0.0) -> List[Prediction]:
    results = []
    for i, candidates in zip(to_test, sims):
        ranking, confidence = ranked_vote(candidates, mails, min_similarity=min_similarity)
        results.append({"pred": ranking[0] if ranking else None, "confidence": confidence,
                        "top": ranking[:config.TOP_N],
                        "tokens_in": embeddings[i]["tokens"], "tokens_out": 0, "ms": embeddings[i]["ms"]})
    return results


def history_curve(mails, to_test, sims, min_similarity=0.0, per_folder_sizes=config.CURVE_SIZES):
    """Learning curve: the predictions when each folder only keeps its N most recent mails.
    Returns [(N or None for "all", predictions)], the predictions being (folder, confidence) pairs."""
    return [(n_max, [vote(c, mails, per_folder=n_max, min_similarity=min_similarity) for c in sims])
            for n_max in list(per_folder_sizes) + [None]]
