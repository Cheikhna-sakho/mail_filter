import unittest

from app.methods.history.method import history_classify, history_curve, similarities, vote

from .helpers import NONE, mail


class VoteTest(unittest.TestCase):
    def setUp(self):
        self.mails = [mail("A", date=f"2026-01-0{d} 09:00") for d in range(1, 6)] + \
                     [mail("B", date=f"2026-02-0{d} 09:00") for d in range(1, 6)]

    def test_five_close_neighbors_in_one_folder(self):
        pred, confidence = vote([(0.9, j) for j in range(5)], self.mails)
        self.assertEqual(pred, "A")
        self.assertAlmostEqual(confidence, 1.0)

    def test_three_against_two(self):
        pred, confidence = vote([(0.8, 0), (0.8, 1), (0.8, 2), (0.8, 5), (0.8, 6)], self.mails)
        self.assertEqual(pred, "A")
        self.assertAlmostEqual(confidence, 0.6)

    def test_a_closer_neighbor_weighs_more(self):
        pred, _ = vote([(0.9, 5), (0.9, 6), (0.3, 0), (0.3, 1), (0.3, 2)], self.mails)
        self.assertEqual(pred, "B")

    def test_only_the_k_nearest_vote(self):
        candidates = [(0.9, 0), (0.9, 1), (0.9, 2)] + [(0.5, j) for j in range(5, 10)]
        pred, confidence = vote(candidates, self.mails, k=3)
        self.assertEqual(pred, "A")
        self.assertAlmostEqual(confidence, 1.0)

    def test_a_single_neighbor_is_never_a_certainty(self):
        pred, confidence = vote([(0.99, 0)], self.mails)
        self.assertEqual(pred, "A")
        self.assertLessEqual(confidence, 0.2)

    def test_no_neighbor_no_answer(self):
        self.assertEqual(vote([], self.mails), (None, 0.0))

    def test_neighbors_below_the_floor_do_not_vote(self):
        candidates = [(0.9, 0), (0.6, 5), (0.6, 6), (0.6, 7), (0.6, 8)]
        self.assertEqual(vote(candidates, self.mails)[0], "B")
        pred, confidence = vote(candidates, self.mails, min_similarity=0.8)
        self.assertEqual(pred, "A")
        self.assertAlmostEqual(confidence, 0.9 / (0.9 + 4))

    def test_nothing_above_the_floor_no_answer(self):
        self.assertEqual(vote([(0.5, 0), (0.4, 5)], self.mails, min_similarity=0.8), (None, 0.0))

    def test_far_agreeing_neighbors_give_a_low_confidence(self):
        _, far = vote([(0.2, j) for j in range(5)], self.mails)
        _, close = vote([(0.9, j) for j in range(5)], self.mails)
        self.assertAlmostEqual(far, close)  # the share alone does not see the distance…
        self.assertEqual(vote([(0.2, j) for j in range(5)], self.mails, min_similarity=0.5), (None, 0.0))  # … the floor does

    def test_negative_similarity_does_not_vote(self):
        self.assertEqual(vote([(-0.3, 0)], self.mails), (None, 0.0))

    def test_a_tie_always_gives_the_same_folder(self):
        candidates = [(0.8, 0), (0.8, 5)]
        self.assertEqual(vote(candidates, self.mails)[0], vote(list(reversed(candidates)), self.mails)[0])

    def test_per_folder_keeps_the_most_recent_mails_of_each_folder(self):
        candidates = [(0.9, 0), (0.9, 1), (0.9, 2), (0.5, 9)]
        self.assertEqual(vote(candidates, self.mails)[0], "A")
        pred, _ = vote([(0.9, 0), (0.5, 4), (0.6, 8), (0.6, 9)], self.mails, per_folder=1)
        self.assertEqual(pred, "B")  # A only keeps its most recent mail (index 4, similarity 0.5)


class SimilaritiesTest(unittest.TestCase):
    def setUp(self):
        self.mails = [mail("A", date="2026-01-01 09:00"), mail("A", date="2026-01-02 09:00"),
                      mail(NONE, date="2026-01-03 09:00"), mail("B", date="2026-01-04 09:00")]
        self.embeddings = [{"vector": v, "tokens": 5, "ms": 7} for v in ([1, 0], [2, 0], [1, 0], [0, 3])]

    def test_cosine_similarity_ignores_the_length_of_the_vectors(self):
        sims = dict((j, s) for s, j in similarities(self.embeddings, self.mails, [0])[0])
        self.assertAlmostEqual(sims[1], 1.0)
        self.assertAlmostEqual(sims[3], 0.0)

    def test_a_mail_is_never_its_own_neighbor(self):
        self.assertNotIn(1, [j for _, j in similarities(self.embeddings, self.mails, [1])[0]])

    def test_no_folder_mails_are_never_neighbors(self):
        self.assertNotIn(2, [j for _, j in similarities(self.embeddings, self.mails, [3])[0]])

    def test_chronological_only_older_mails(self):
        self.assertEqual([j for _, j in similarities(self.embeddings, self.mails, [1], chronological=True)[0]], [0])
        self.assertEqual(similarities(self.embeddings, self.mails, [0], chronological=True)[0], [])

    def test_classify_and_curve(self):
        sims = similarities(self.embeddings, self.mails, [1, 3], chronological=True)
        res = history_classify(self.embeddings, self.mails, [1, 3], sims)
        self.assertEqual(res[0]["pred"], "A")
        self.assertEqual((res[0]["tokens_in"], res[0]["ms"]), (5, 7))
        self.assertIsNone(res[1]["pred"])  # nothing looks like it: similarity 0
        curve = history_curve(self.mails, [1, 3], sims, per_folder_sizes=(1,))
        self.assertEqual([n for n, _ in curve], [1, None])
        self.assertEqual(curve[0][1][0][0], "A")


if __name__ == "__main__":
    unittest.main()
