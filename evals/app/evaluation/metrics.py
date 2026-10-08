"""The numbers of the report: accuracy and cost."""

import statistics


def pct(x):
    return f"{100 * x:.1f}%"


def accuracy(res, mails, indices=None):
    """Share of the mails (all of them, or only `indices`) filed in their expected folder.
    None if there is no mail to count."""
    idx = range(len(mails)) if indices is None else indices
    idx = list(idx)
    if not idx:
        return None
    return sum(1 for i in idx if res[i]["pred"] == mails[i]["folder"]) / len(idx)


def cost_per_1000(res, price_in, price_out=0.0):
    """Dollars for 1,000 mails, from the average tokens per mail and the price per million tokens."""
    if not res:
        return 0.0
    tin = statistics.mean(r["tokens_in"] for r in res)
    tout = statistics.mean(r["tokens_out"] for r in res)
    return 1000 * (tin * price_in + tout * price_out) / 1e6
