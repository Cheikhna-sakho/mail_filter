import unittest

from app.evaluation.thresholds import choose_history, choose_threshold

from .helpers import NONE, answer, mail


def case(confidence, right, n):
    """n mails answered with this confidence, all right or all wrong."""
    return [(mail("A"), answer("A" if right else "B", confidence)) for _ in range(n)]


def unzip(cases):
    return [r for _, r in cases], [m for m, _ in cases]


class ChooseThresholdTest(unittest.TestCase):
    def test_lowest_threshold_reaching_the_target(self):
        res, mails = unzip(case(0.95, True, 40) + case(0.75, True, 20) + case(0.75, False, 20) + case(0.55, False, 20))
        choice = choose_threshold(res, mails, target=0.95)
        self.assertEqual(choice.threshold, 0.8)  # at 0.75 and below, the wrong answers come in
        self.assertEqual((choice.validation.filed, choice.validation.correct), (40, 40))

    def test_a_lower_target_files_more(self):
        res, mails = unzip(case(0.95, True, 40) + case(0.75, True, 20) + case(0.75, False, 20))
        self.assertEqual(choose_threshold(res, mails, target=0.70).threshold, 0.5)

    def test_no_threshold_reaches_the_target(self):
        res, mails = unzip(case(0.99, False, 30) + case(0.99, True, 30))
        choice = choose_threshold(res, mails, target=0.95)
        self.assertIsNone(choice.threshold)
        self.assertIsNone(choice.validation)
        self.assertTrue(choice.grid)

    def test_too_few_filed_mails_prove_nothing(self):
        res, mails = unzip(case(0.99, True, 5) + case(0.60, False, 50))
        self.assertIsNone(choose_threshold(res, mails, target=0.95).threshold)
        self.assertEqual(choose_threshold(res, mails, target=0.95, min_filed=5).threshold, 0.65)

    def test_no_folder_mails_filed_count_as_errors(self):
        res, mails = unzip(case(0.95, True, 30))
        res += [answer("A", 0.95)] * 10
        mails += [mail(NONE) for _ in range(10)]
        self.assertIsNone(choose_threshold(res, mails, target=0.95).threshold)  # 30 right out of 40 filed


class ChooseHistoryTest(unittest.TestCase):
    def test_the_floor_that_files_the_most_while_reaching_the_target(self):
        cases = case(0.95, True, 40) + case(0.95, False, 10)
        _, mails = unzip(cases)
        without_floor = [r for _, r in cases]                      # 80% right: target missed
        with_floor = [r for _, r in cases[:40]] + [answer(None, 0.0)] * 10   # the floor removes the wrong ones
        choice = choose_history({0.0: without_floor, 0.8: with_floor}, mails, target=0.95)
        self.assertEqual((choice.min_similarity, choice.threshold), (0.8, 0.5))

    def test_equal_floors_the_lowest_one(self):
        res, mails = unzip(case(0.95, True, 40))
        self.assertEqual(choose_history({0.0: res, 0.8: res}, mails, target=0.95).min_similarity, 0.0)

    def test_nothing_reaches_the_target(self):
        res, mails = unzip(case(0.95, False, 40))
        choice = choose_history({0.0: res, 0.8: res}, mails, target=0.95)
        self.assertIsNone(choice.threshold)
        self.assertEqual(choice.min_similarity, 0.0)


if __name__ == "__main__":
    unittest.main()
