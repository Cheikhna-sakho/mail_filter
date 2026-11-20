import unittest

from app.evaluation.metrics import (accuracy, cost_per_1000, hits, is_correct, median_ms, rate, selective, wilson,
                                    with_folder)

from .helpers import NONE, answer, mail


class WilsonTest(unittest.TestCase):
    def test_known_values(self):
        lo, hi = wilson(50, 100)
        self.assertAlmostEqual(lo, 0.4038, places=3)
        self.assertAlmostEqual(hi, 0.5962, places=3)

    def test_a_perfect_score_is_not_a_certainty(self):
        lo, hi = wilson(10, 10)
        self.assertAlmostEqual(lo, 0.7225, places=3)
        self.assertEqual(hi, 1.0)

    def test_zero_successes(self):
        lo, hi = wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.2775, places=3)

    def test_more_mails_narrower_interval(self):
        small, large = wilson(9, 10), wilson(900, 1000)
        self.assertGreater(small[1] - small[0], large[1] - large[0])

    def test_no_mail_no_interval(self):
        self.assertIsNone(wilson(0, 0))
        self.assertEqual(rate(0, 0), "—")

    def test_rate_shows_rate_interval_and_counts(self):
        self.assertEqual(rate(50, 100), "50.0% [40.4–59.6] (50/100)")


class AccuracyTest(unittest.TestCase):
    def setUp(self):
        self.mails = [mail("A"), mail("A"), mail("B"), mail(NONE)]
        self.res = [answer("A"), answer("B"), answer("B"), answer("A")]

    def test_hits_and_accuracy(self):
        self.assertEqual(hits(self.res, self.mails), (2, 4))
        self.assertEqual(hits(self.res, self.mails, [0, 1]), (1, 2))
        self.assertEqual(accuracy(self.res, self.mails, with_folder(self.mails)), 2 / 3)
        self.assertIsNone(accuracy(self.res, self.mails, []))

    def test_filing_a_no_folder_mail_is_never_correct(self):
        self.assertFalse(is_correct(answer("A"), mail(NONE)))
        self.assertFalse(is_correct(answer(None, 0.0), mail(NONE)))
        self.assertFalse(is_correct(answer(NONE), mail(NONE)))

    def test_with_folder_skips_the_no_folder_class(self):
        self.assertEqual(with_folder(self.mails), [0, 1, 2])


class SelectiveTest(unittest.TestCase):
    def setUp(self):
        self.mails = [mail("A"), mail("A"), mail("B"), mail(NONE), mail(NONE)]
        self.res = [answer("A", 0.95), answer("B", 0.92), answer("B", 0.60), answer("A", 0.91), answer("A", 0.30)]

    def test_only_answers_above_the_threshold_are_filed(self):
        s = selective(self.res, self.mails, 0.9)
        self.assertEqual((s.n, s.filed, s.correct), (5, 3, 1))
        self.assertAlmostEqual(s.precision, 1 / 3)
        self.assertAlmostEqual(s.coverage, 3 / 5)

    def test_no_folder_mails_filed_anyway_are_counted(self):
        s = selective(self.res, self.mails, 0.9)
        self.assertEqual((s.none, s.none_filed), (2, 1))

    def test_threshold_is_inclusive(self):
        self.assertEqual(selective(self.res, self.mails, 0.95).filed, 1)

    def test_no_answer_is_never_filed(self):
        s = selective([answer(None, 1.0)], [mail("A")], 0.0)
        self.assertEqual(s.filed, 0)
        self.assertIsNone(s.precision)

    def test_a_rule_has_no_confidence_it_files_when_it_applies(self):
        rules = [{"pred": "A", "source": "address"}, {"pred": None, "source": None}]
        s = selective(rules, [mail("A"), mail("A")], 0.0)
        self.assertEqual((s.filed, s.correct), (1, 1))

    def test_subset_of_indices(self):
        self.assertEqual(selective(self.res, self.mails, 0.0, [3, 4]).none_filed, 2)


class CostAndTimeTest(unittest.TestCase):
    def test_cost_per_1000(self):
        res = [dict(answer("A"), tokens_in=1000, tokens_out=100)] * 2
        self.assertAlmostEqual(cost_per_1000(res, 1.0, 10.0), 2.0)
        self.assertEqual(cost_per_1000([], 1.0), 0.0)

    def test_failed_requests_do_not_lower_the_median_time(self):
        res = [dict(answer("A"), ms=100), dict(answer("A"), ms=300), dict(answer(None), ms=0, error=True)]
        self.assertEqual(median_ms(res), 200)


if __name__ == "__main__":
    unittest.main()
