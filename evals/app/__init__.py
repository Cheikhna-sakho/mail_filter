"""Evals of the mail sorting methods. Standard library only.

The text extraction is shared with the backend (`shared/mailtext`): this makes it importable
without installing anything, wherever the evals are run from.
"""

import os
import sys

_SHARED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)
