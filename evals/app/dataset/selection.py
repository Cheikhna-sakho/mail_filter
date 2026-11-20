"""Which mails are kept in a dataset, whatever their source, and how they are split.

Two things make the dataset look like real life:

- **a temporal split**: the oldest mails are the `history` (the filing the user had already
  done; never tested), the next ones the `validation` split (where thresholds are chosen),
  the most recent ones the `test` split (where they are verified, once);
- **a "no folder" class**: mails whose right answer is to stay "to sort", because their real
  folder is not one the methods know. They come from the folders too small to be learned
  and from folders held out on purpose.
"""

import hashlib

from app import config

SPLITS = ("history", "validation", "test")


def ambiguous_ids(mails) -> set:
    """Mails present in several folders (common with Gmail labels): they have no single
    "right answer", so they cannot be used to measure a sorting method."""
    folders_by_id = {}
    for m in mails:
        folders_by_id.setdefault(m["message_id"], set()).add(m["folder"])
    return {message_id for message_id, folders in folders_by_id.items() if len(folders) > 1}


def held_out(folder: str, one_in: int = config.HOLDOUT_ONE_IN) -> bool:
    """True for about one folder in `one_in`, chosen by a hash of its name: the choice does
    not depend on the order of the folders, on the machine or on the run."""
    if not one_in:
        return False
    return int(hashlib.sha256(folder.strip().lower().encode("utf-8")).hexdigest(), 16) % one_in == 0


def assign_splits(mails, shares=config.SPLIT_SHARES) -> None:
    """Sets m["split"] from the dates: two cut-off dates, the same for every folder.
    Mails without a date go to the history (they can never be tested chronologically)."""
    dates = sorted(m["date"] for m in mails if m["date"])
    if not dates:
        for m in mails:
            m["split"] = "history"
        return
    cut_validation = dates[min(len(dates) - 1, int(len(dates) * shares[0]))]
    cut_test = dates[min(len(dates) - 1, int(len(dates) * (shares[0] + shares[1])))]
    for m in mails:
        if not m["date"] or m["date"] < cut_validation:
            m["split"] = "history"
        elif m["date"] < cut_test:
            m["split"] = "validation"
        else:
            m["split"] = "test"


def spread(mails, maximum: int) -> list:
    """At most `maximum` mails, evenly spaced in the list (sorted by date by the caller)."""
    if len(mails) <= maximum:
        return list(mails)
    return [mails[i * len(mails) // maximum] for i in range(maximum)]


def finalize(all_mails, max_per_folder: int, min_per_folder: int, one_in: int = config.HOLDOUT_ONE_IN):
    """From every mail read in the source to the rows of mails.csv. Returns (mails, stats).

    - mails filed in several folders, duplicates and mails without a date are dropped;
    - a folder with more than `max_per_folder` mails keeps that many, evenly spread over
      its whole life (keeping only the most recent ones would leave a large folder without
      any old mail, so without history);
    - folders with fewer than `min_per_folder` mails, and the held-out folders, become the
      "no folder" class (their real folder is kept in `original_folder`);
    - the temporal split is assigned."""
    ambiguous = ambiguous_ids(all_mails)
    undated = sum(1 for m in all_mails if not m["date"])
    by_folder, seen = {}, set()
    for m in sorted(all_mails, key=lambda m: (m["date"], m["message_id"])):  # oldest first
        if not m["date"] or m["message_id"] in ambiguous or m["message_id"] in seen:
            continue
        seen.add(m["message_id"])
        by_folder.setdefault(m["folder"], []).append(m)

    small = {f for f, ms in by_folder.items() if len(ms) < min_per_folder}
    held = {f for f in by_folder if f not in small and held_out(f, one_in)}
    if len(by_folder) - len(small) - len(held) < 2:
        held = set()  # too few folders to hold one out

    final = []
    for folder, ms in by_folder.items():
        for m in spread(ms, max_per_folder):
            row = dict(m, original_folder="")
            if folder in small or folder in held:
                row["original_folder"], row["folder"] = folder, config.NO_FOLDER
            final.append(row)
    final.sort(key=lambda m: (m["date"], m["message_id"]))
    assign_splits(final)

    stats = {"ambiguous": len(ambiguous), "undated": undated, "small": sorted(small), "held_out": sorted(held),
             "folders": sorted(f for f in by_folder if f not in small and f not in held),
             "total_per_folder": {f: len(ms) for f, ms in by_folder.items()}}
    return final, stats


def print_summary(mails, stats, output) -> None:
    kept = {}
    for m in mails:
        kept.setdefault(m["folder"], {s: 0 for s in SPLITS})[m["split"]] += 1
    print(f"\n{'Folder':<40} {'history':>8} {'valid.':>8} {'test':>8} {'in source':>10}")
    for f in sorted(kept, key=lambda f: (f == config.NO_FOLDER, f)):
        total = stats["total_per_folder"].get(f, "")
        print(f"  {f:<38} {kept[f]['history']:>8} {kept[f]['validation']:>8} {kept[f]['test']:>8} {total:>10}")
    print(f"\n{len(mails)} mails written to {output} ({len(stats['folders'])} folders "
          f"+ the \"{config.NO_FOLDER}\" class).")
    if stats["ambiguous"]:
        print(f"  {stats['ambiguous']} mails present in several folders were discarded.")
    if stats["undated"]:
        print(f"  {stats['undated']} mails without a date were discarded.")
    if stats["small"]:
        print(f"  Folders too small, moved to \"{config.NO_FOLDER}\" ({len(stats['small'])}): {', '.join(stats['small'])}")
    if stats["held_out"]:
        print(f"  Folders held out, moved to \"{config.NO_FOLDER}\" ({len(stats['held_out'])}): {', '.join(stats['held_out'])}")
