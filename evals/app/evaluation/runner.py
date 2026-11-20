"""Runs a method on every mail, several requests at a time."""

import concurrent.futures as cf

from app.api.client import APIError


def run_parallel(fn, items, parallel, label):
    """Calls fn(item) for each item and returns the results in the same order.
    A failed request becomes an empty prediction; if they all fail, returns None."""
    results = [None] * len(items)
    errors = []
    with cf.ThreadPoolExecutor(max_workers=parallel) as ex:
        futures = {ex.submit(fn, e): i for i, e in enumerate(items)}
        for n, fut in enumerate(cf.as_completed(futures), 1):
            i = futures[fut]
            try:
                results[i] = fut.result()
            except APIError as e:
                errors.append(str(e))
                results[i] = {"pred": None, "confidence": 0.0, "top": [], "tokens_in": 0, "tokens_out": 0, "ms": 0, "error": True}
            if n % 20 == 0 or n == len(items):
                print(f"\r  {label}: {n}/{len(items)}", end="", flush=True)
    print()
    if errors:
        print(f"  ! {len(errors)} errors, e.g.: {errors[0]}")
        if len(errors) == len(items):
            print("  ! every request failed: method skipped (check the key and the URL)")
            return None
    return results
