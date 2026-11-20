import unittest

from app.evaluation.cascade import Settings, candidate_settings, choose_cascade, run_cascade
from app.report.type import Split

from .helpers import NONE, answer, mail

TYPES = {"Client": "contact", "Factures": "topic"}


def rule(pred):
    return {"pred": pred, "source": "address" if pred else None}


def split(cases):
    """cases: [(expected folder, rule answer, history answer, history confidence)]"""
    return Split(mails=[mail(c[0]) for c in cases], rules=[rule(c[1]) for c in cases],
                 res={"history": [answer(c[2], c[3]) for c in cases]})


class RunCascadeTest(unittest.TestCase):
    def setUp(self):
        self.split = split([
            ("Client", "Client", "Client", 0.95),      # rule right, history agrees
            ("Factures", "Client", "Factures", 0.95),  # rule wrong (known sender, other topic), history right
            ("Factures", "Factures", "Client", 0.40),  # rule right into a topic folder, history disagrees weakly
            (NONE, "Client", "Client", 0.30),          # nobody should file it
            ("Client", None, "Client", 0.60),          # no rule, history unsure
        ])

    def outcome(self, variant, history=0.9, agree=0.0):
        return run_cascade(self.split, variant, Settings(history, agree), TYPES)

    def test_always_the_rule_wins_even_when_wrong(self):
        o = self.outcome("always")
        self.assertEqual((o.filed, o.correct, o.none_filed), (4, 2, 1))
        self.assertEqual((o.by_stage["rules"], o.correct_by_stage["rules"]), (4, 2))

    def test_agree_a_rule_needs_the_history_on_its_side(self):
        o = self.outcome("agree")
        self.assertEqual((o.by_stage["rules"], o.correct_by_stage["rules"]), (2, 1))  # mails 1 and 4
        self.assertEqual(o.by_stage["history"], 1)                                     # mail 2, filed by the history
        self.assertEqual((o.filed, o.correct, o.none_filed), (3, 2, 1))

    def test_agree_with_a_minimum_confidence(self):
        o = self.outcome("agree", agree=0.5)
        self.assertEqual((o.filed, o.correct, o.none_filed), (2, 2, 0))

    def test_contact_no_rule_into_a_topic_folder(self):
        o = self.outcome("contact")
        self.assertEqual(o.by_stage["rules"], 3)      # mails 1, 2 and 4: the rule says Client
        self.assertEqual(o.filed, 3)                  # mail 3 (rule → Factures, a topic) is left to sort
        self.assertEqual(self.outcome("contact", history=0.3).by_stage["history"], 2)

    def test_undeclared_folder_is_a_topic_folder(self):
        o = run_cascade(self.split, "contact", Settings(None), {})
        self.assertEqual(o.filed, 0)

    def test_never_the_history_alone(self):
        o = self.outcome("never")
        self.assertEqual((o.filed, o.correct, o.by_stage["rules"]), (2, 2, 0))

    def test_history_that_never_files(self):
        self.assertEqual(self.outcome("never", history=None).filed, 0)
        self.assertEqual(self.outcome("always", history=None).filed, 4)

    def test_a_stage_after_the_history(self):
        jev = [answer("Client", 0.99)] * 5
        o = run_cascade(self.split, "never", Settings(0.9), TYPES, tail=[("jev", jev, 0.9)])
        self.assertEqual((o.by_stage["history"], o.by_stage["jev"], o.correct_by_stage["jev"]), (2, 3, 1))
        self.assertEqual(run_cascade(self.split, "never", Settings(0.9), TYPES, tail=[("jev", jev, None)]).filed, 2)

    def test_without_history_predictions(self):
        s = Split(mails=self.split.mails, rules=self.split.rules, res={})
        self.assertEqual(run_cascade(s, "always", Settings(None), TYPES).filed, 4)
        self.assertEqual(run_cascade(s, "agree", Settings(None), TYPES).filed, 0)


class ChooseCascadeTest(unittest.TestCase):
    def setUp(self):
        good = [("Client", "Client", "Client", 0.95)] * 30
        topic_trap = [("Factures", "Client", "Factures", 0.70)] * 10    # the rule is wrong, the history is right but unsure
        self.split = split(good + topic_trap)

    def test_always_cannot_reach_the_target(self):
        self.assertEqual(choose_cascade(self.split, "always", 0.95, TYPES), (None, None))

    def test_agree_reaches_it_and_files_everything(self):
        settings, outcome = choose_cascade(self.split, "agree", 0.95, TYPES)
        self.assertEqual((outcome.filed, outcome.correct), (40, 40))
        self.assertEqual(settings.history, 0.7)

    def test_the_strictest_settings_among_equals(self):
        settings, outcome = choose_cascade(split([("Client", "Client", "Client", 0.99)] * 30), "never", 0.95, TYPES)
        self.assertEqual((settings.history, outcome.filed), (0.98, 30))

    def test_too_few_filed_mails(self):
        self.assertEqual(choose_cascade(split([("Client", "Client", "Client", 0.99)] * 5), "always", 0.95, TYPES),
                         (None, None))

    def test_agreement_threshold_never_above_the_history_threshold(self):
        self.assertTrue(all(s.history is None or s.agree <= s.history for s in candidate_settings("agree", True)))
        self.assertEqual([s.history for s in candidate_settings("always", False)], [None])


if __name__ == "__main__":
    unittest.main()
