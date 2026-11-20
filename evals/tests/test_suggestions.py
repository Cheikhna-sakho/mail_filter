"""The ranked suggestions of each method, and the "right folder among the first n" rate."""

import unittest
from unittest import mock

from app.evaluation.metrics import suggestions, top_hits
from app.methods.history.method import ranked_vote, vote
from app.methods.jev.method import top_folders
from app.methods.llm import method as llm

from .helpers import NONE, answer, mail


class TopHitsTest(unittest.TestCase):
    def setUp(self):
        self.mails = [mail("A"), mail("B"), mail("C"), mail(NONE)]
        self.res = [dict(answer("A"), top=["A", "B"]),       # right first
                    dict(answer("A"), top=["A", "C", "B"]),  # right in third position
                    dict(answer(None), top=[]),              # nothing proposed
                    dict(answer("A"), top=["A"])]            # no right suggestion exists

    def test_first_suggestion(self):
        self.assertEqual(top_hits(self.res, self.mails, 1, [0, 1, 2]), (1, 3))

    def test_among_three(self):
        self.assertEqual(top_hits(self.res, self.mails, 3, [0, 1, 2]), (2, 3))

    def test_only_the_first_n_count(self):
        self.assertEqual(top_hits(self.res, self.mails, 2, [1]), (0, 1))

    def test_a_mail_without_suggestion_stays_in_the_denominator(self):
        self.assertEqual(top_hits(self.res, self.mails, 3, [2]), (0, 1))

    def test_a_no_folder_mail_is_never_a_hit(self):
        self.assertEqual(top_hits(self.res, self.mails, 3, [3]), (0, 1))

    def test_a_single_answer_method_proposes_its_answer(self):
        self.assertEqual(suggestions({"pred": "A", "source": "address"}), ["A"])
        self.assertEqual(suggestions({"pred": None, "source": None}), [])


class RankedVoteTest(unittest.TestCase):
    def setUp(self):
        self.mails = [mail("A"), mail("A"), mail("B"), mail("B"), mail("C")]

    def test_heaviest_folder_first(self):
        ranking, _ = ranked_vote([(0.9, 0), (0.9, 1), (0.8, 2), (0.5, 4)], self.mails)
        self.assertEqual(ranking, ["A", "B", "C"])

    def test_first_of_the_ranking_is_the_vote(self):
        candidates = [(0.9, 2), (0.9, 3), (0.8, 0), (0.5, 4)]
        ranking, confidence = ranked_vote(candidates, self.mails)
        self.assertEqual((ranking[0], confidence), vote(candidates, self.mails))

    def test_one_folder_when_all_neighbors_agree(self):
        self.assertEqual(ranked_vote([(0.9, 0), (0.9, 1)], self.mails)[0], ["A"])

    def test_a_tie_is_broken_by_name(self):
        self.assertEqual(ranked_vote([(0.9, 2), (0.9, 0)], self.mails)[0], ["A", "B"])

    def test_nothing_above_the_floor(self):
        self.assertEqual(ranked_vote([(0.5, 0)], self.mails, min_similarity=0.8), ([], 0.0))


class JevTopTest(unittest.TestCase):
    KEYS = {"a": "A", "b": "B", "c": "C", "d": "D"}

    def test_most_probable_first(self):
        self.assertEqual(top_folders("b", {"a": 0.1, "b": 0.6, "c": 0.3, "d": 0.0}, self.KEYS), ["B", "C", "A"])

    def test_the_choice_comes_first_even_when_rounding_ties(self):
        self.assertEqual(top_folders("c", {"a": 0.4, "b": 0.1, "c": 0.4}, self.KEYS)[0], "C")

    def test_no_probabilities(self):
        self.assertEqual(top_folders("a", {}, self.KEYS), ["A"])
        self.assertEqual(top_folders(None, {}, self.KEYS), [])


class LlmSuggestTest(unittest.TestCase):
    def suggest(self, text):
        with mock.patch.object(llm, "llm_call", return_value=(text, 10, 5, 1)):
            return llm.llm_suggest(None, None, mail("A"), ["Factures", "Banque", "Projet été"], {})[0]

    def test_names_are_matched_without_case_or_accents(self):
        self.assertEqual(self.suggest('{"dossiers": ["banque", "PROJET ETE"]}'), ["Banque", "Projet été"])

    def test_unknown_and_repeated_names_are_dropped(self):
        self.assertEqual(self.suggest('{"dossiers": ["Banque", "Inconnu", "Banque", "Factures"]}'),
                         ["Banque", "Factures"])

    def test_at_most_three(self):
        self.assertEqual(len(self.suggest('{"dossiers": ["Banque", "Factures", "Projet été", "Banque 2"]}')), 3)

    def test_unusable_answer(self):
        self.assertEqual(self.suggest("désolé"), [])
        self.assertEqual(self.suggest('{"dossiers": "Banque"}'), [])


if __name__ == "__main__":
    unittest.main()
