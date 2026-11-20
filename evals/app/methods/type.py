from typing import List, Optional, TypedDict


class RuleResult(TypedDict):
    """Answer of the rules: no confidence, a rule applies or it does not."""
    pred: Optional[str]      # folder, or None if no rule covers the mail
    source: Optional[str]    # "address" or "domain"


class Prediction(TypedDict):
    """Answer of a model-based method (Jev, LLM, history) for one mail."""
    pred: Optional[str]      # folder, or None if the method could not answer
    confidence: float        # between 0 and 1
    top: List[str]           # up to config.TOP_N folders, most likely first (what the "to sort" screen would show)
    tokens_in: float
    tokens_out: float
    ms: int
