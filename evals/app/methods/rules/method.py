"""Method 1: rules (known sender → folder), no AI."""

from collections import defaultdict
from typing import List

from app import config
from app.methods.common import is_example, older
from app.methods.type import RuleResult


def apply_rules(mails, chronological=False) -> List[RuleResult]:
    """For each mail, looks at the OTHER mails from the same sender ("leave-one-out"
    validation): if they are all in the same folder (at least 2), the rule
    applies. First the exact address, then the domain (except consumer webmails).
    In chronological mode, only strictly older mails count. "No folder" mails are never
    examples: nobody filed them."""
    by_address, by_domain = defaultdict(list), defaultdict(list)
    for i, m in enumerate(mails):
        a = m["sender_address"]
        if a and is_example(m):
            by_address[a].append(i)
            dom = a.split("@")[-1]
            if dom and dom not in config.WEBMAILS:
                by_domain[dom].append(i)

    def rule(indices, i):
        neighbors = [j for j in indices if j != i and (not chronological or older(mails, j, i))]
        others = {mails[j]["folder"] for j in neighbors}
        return next(iter(others)) if len(neighbors) >= 2 and len(others) == 1 else None

    results = []
    for i, m in enumerate(mails):
        a = m["sender_address"]
        pred = rule(by_address[a], i) if a else None
        source = "address" if pred else None
        if not pred and a:
            dom = a.split("@")[-1]
            if dom in by_domain:
                pred = rule(by_domain[dom], i)
                source = "domain" if pred else None
        results.append({"pred": pred, "source": source})
    return results
