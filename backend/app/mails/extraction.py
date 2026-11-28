"""Headers and text excerpt of a raw mail.

The implementation lives in `shared/mailtext`, the package the evals import too: what the
evals measure is exactly the text stored here. Do not re-implement it in this module.
"""

from mailtext import extract, html_to_text, message_text, model_text, signals

__all__ = ["extract", "html_to_text", "message_text", "model_text", "signals"]
