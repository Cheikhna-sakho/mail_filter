import unittest

from app import config
from app.dataset.selection import ambiguous_ids, assign_splits, finalize, held_out, spread

from .helpers import NONE, mail


def dated(folder, day, **kw):
    return mail(folder, date=f"2026-{1 + day // 28:02d}-{1 + day % 28:02d} 09:00", **kw)


class SplitTest(unittest.TestCase):
    def test_oldest_mails_are_the_history_most_recent_the_test(self):
        mails = [dated("A", d) for d in range(100)]
        assign_splits(mails)
        self.assertEqual([m["split"] for m in mails], ["history"] * 60 + ["validation"] * 20 + ["test"] * 20)

    def test_no_validation_mail_is_more_recent_than_a_test_mail(self):
        mails = [dated("AB"[d % 2], (d * 37) % 100) for d in range(100)]
        assign_splits(mails)
        latest = {s: max(m["date"] for m in mails if m["split"] == s) for s in ("history", "validation")}
        earliest = {s: min(m["date"] for m in mails if m["split"] == s) for s in ("validation", "test")}
        self.assertLess(latest["history"], earliest["validation"])
        self.assertLess(latest["validation"], earliest["test"])

    def test_same_date_same_split(self):
        mails = [mail("A", date="2026-01-01 09:00") for _ in range(50)] + [mail("A", date="2026-01-02 09:00") for _ in range(50)]
        assign_splits(mails)
        self.assertEqual(len({m["split"] for m in mails[:50]}), 1)
        self.assertEqual(len({m["split"] for m in mails[50:]}), 1)

    def test_mails_without_a_date_go_to_the_history(self):
        mails = [dated("A", d) for d in range(10)] + [mail("A", date="")]
        assign_splits(mails)
        self.assertEqual(mails[-1]["split"], "history")

    def test_it_does_not_depend_on_the_order_of_the_file(self):
        mails = [dated("A", d) for d in range(50)]
        assign_splits(mails)
        expected = {m["message_id"]: m["split"] for m in mails}
        shuffled = list(reversed(mails))
        assign_splits(shuffled)
        self.assertEqual({m["message_id"]: m["split"] for m in shuffled}, expected)


class FinalizeTest(unittest.TestCase):
    def test_small_folders_become_the_no_folder_class(self):
        mails = [dated("Grand", d) for d in range(20)] + [dated("Autre", d) for d in range(20)] + [dated("Petit", d) for d in range(3)]
        final, stats = finalize(mails, max_per_folder=40, min_per_folder=5, one_in=0)
        none = [m for m in final if m["folder"] == NONE]
        self.assertEqual(len(none), 3)
        self.assertEqual({m["original_folder"] for m in none}, {"Petit"})
        self.assertEqual(stats["small"], ["Petit"])
        self.assertEqual(stats["folders"], ["Autre", "Grand"])

    def test_held_out_folders_are_chosen_by_their_name_only(self):
        names = [f"dossier {i}" for i in range(200)]
        chosen = [n for n in names if held_out(n)]
        self.assertEqual(chosen, [n for n in reversed(names) if held_out(n)][::-1])
        self.assertTrue(20 <= len(chosen) <= 60)  # about one in five
        self.assertEqual(held_out("Banque"), held_out("  banque "))
        self.assertFalse(held_out("Banque", one_in=0))

    def test_held_out_folder_goes_to_the_no_folder_class(self):
        names = [f"dossier {i}" for i in range(30)]
        mails = [dated(n, d) for n in names for d in range(6)]
        final, stats = finalize(mails, 40, 5)
        self.assertTrue(stats["held_out"])
        self.assertEqual({m["original_folder"] for m in final if m["folder"] == NONE}, set(stats["held_out"]))
        self.assertFalse(set(stats["held_out"]) & {m["folder"] for m in final})

    def test_a_large_folder_keeps_mails_from_its_whole_life(self):
        mails = [dated("A", d) for d in range(30)] + [dated("B", d) for d in range(30)]
        final, _ = finalize(mails, max_per_folder=10, min_per_folder=5, one_in=0)
        kept = sorted(m["date"] for m in final if m["folder"] == "A")
        every = sorted(m["date"] for m in mails if m["folder"] == "A")
        self.assertEqual(kept, every[::3])
        self.assertEqual(spread(list(range(7)), 10), list(range(7)))

    def test_mails_in_several_folders_duplicates_and_undated_are_dropped(self):
        mails = [dated("A", d) for d in range(10)] + [dated("B", d) for d in range(10)]
        mails += [dated("A", 5, message_id="<both>"), dated("B", 5, message_id="<both>")]
        mails += [dated("A", 6, message_id="<twice>"), dated("A", 6, message_id="<twice>")]
        mails += [mail("A", date="")]
        self.assertEqual(ambiguous_ids(mails), {"<both>"})
        final, stats = finalize(mails, 40, 5, one_in=0)
        ids = [m["message_id"] for m in final]
        self.assertNotIn("<both>", ids)
        self.assertEqual(ids.count("<twice>"), 1)
        self.assertEqual(len(final), 21)
        self.assertEqual((stats["ambiguous"], stats["undated"]), (1, 1))

    def test_every_mail_has_a_split_and_the_file_is_sorted_by_date(self):
        mails = [dated("AB"[d % 2], (d * 7) % 40) for d in range(40)]
        final, _ = finalize(mails, 40, 5, one_in=0)
        self.assertTrue(all(m["split"] in ("history", "validation", "test") for m in final))
        self.assertEqual([m["date"] for m in final], sorted(m["date"] for m in final))

    def test_same_input_same_output(self):
        mails = [dated("AB"[d % 2], (d * 7) % 40) for d in range(40)]
        self.assertEqual(finalize(mails, 40, 5)[0], finalize(list(reversed(mails)), 40, 5)[0])

    def test_shares_come_from_the_config(self):
        self.assertAlmostEqual(sum(config.SPLIT_SHARES), 1.0)


if __name__ == "__main__":
    unittest.main()
