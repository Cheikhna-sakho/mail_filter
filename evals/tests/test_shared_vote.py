"""shared/mailsort: the vote the app runs and the evals measure."""

import unittest

import mailsort

from app import config
from app.methods.history import method


class SharedVoteTest(unittest.TestCase):
    def test_shares_heaviest_first(self):
        shares = mailsort.vote_shares([(0.8, "A"), (0.8, "A"), (0.8, "B"), (0.4, "C")], k=5)
        self.assertEqual([label for label, _ in shares], ["A", "B", "C"])
        self.assertAlmostEqual(shares[0][1], 1.6 / (2.8 + 1))     # one empty seat counts as a full vote

    def test_ranked_vote_is_the_first_share(self):
        neighbors = [(0.9, "B"), (0.7, "A"), (0.6, "A")]
        ranking, confidence = mailsort.ranked_vote(neighbors)
        self.assertEqual((ranking[0], confidence), mailsort.vote_shares(neighbors)[0])

    def test_nobody_votes(self):
        self.assertEqual(mailsort.vote_shares([]), [])
        self.assertEqual(mailsort.ranked_vote([(0.3, "A")], min_similarity=0.5), ([], 0.0))

    def test_on_equal_similarity_the_first_given_is_the_nearest(self):
        self.assertEqual(mailsort.ranked_vote([(0.9, "A"), (0.9, "B")], k=1)[0], ["A"])
        self.assertEqual(mailsort.ranked_vote([(0.9, "B"), (0.9, "A")], k=1)[0], ["B"])

    def test_sender_domain(self):
        self.assertEqual(mailsort.sender_domain("Alice@Exemple.FR"), "exemple.fr")
        self.assertEqual(mailsort.sender_domain("alice@gmail.com"), "")
        self.assertEqual(mailsort.sender_domain("pas une adresse"), "")

    def test_the_evals_use_the_shared_values(self):
        self.assertIs(config.WEBMAILS, mailsort.WEBMAILS)
        self.assertEqual((config.K_NEIGHBORS, config.TOP_N), (mailsort.K_NEIGHBORS, mailsort.TOP_N))
        self.assertIs(method.mailsort, mailsort)


if __name__ == "__main__":
    unittest.main()
